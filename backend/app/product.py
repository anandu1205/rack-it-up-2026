"""Persistent synthetic inventory, receipts, sales, and planning snapshots."""

import hashlib
import json
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta
from time import perf_counter
from uuid import UUID, uuid4

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app import db
from app.invoice_ai import parse_pack, suggest_matches
from app.planning import CATALOG, IST, SYNTHETIC_AS_OF, Offer, PlanningSku, forecast, greedy_baseline, solve, synthetic_history

SCHEMA = db.SCHEMA
PRODUCTS = CATALOG + (Offer("lentils-500g", "Lentils 500 g", 8, 36_000, 6_000, 4, 4),)


class ProductError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


def now_day() -> date:
    return datetime.now(IST).date()


def lock_workspace(connection: Connection, workspace: str) -> None:
    active = connection.scalar(text(f"""SELECT token_hash FROM {SCHEMA}.sessions
        WHERE token_hash = :workspace AND expires_at > clock_timestamp() FOR UPDATE"""), {"workspace": workspace})
    if not active:
        raise ProductError(401, "session_required")


def seed_workspace(connection: Connection, workspace: str, today: date) -> None:
    existing = connection.scalar(text(f"SELECT 1 FROM {SCHEMA}.products WHERE workspace = :workspace LIMIT 1"),
                                 {"workspace": workspace})
    if existing:
        return
    connection.execute(text(f"""INSERT INTO {SCHEMA}.products
        (workspace, sku, label, pack_units, pack_cost_paise, selling_price_paise, supplier_cap, on_hand)
        VALUES (:workspace, :sku, :label, :pack_units, :pack_cost_paise, :selling_price_paise, :supplier_cap, :on_hand)"""),
        [{"workspace": workspace, **vars(offer)} for offer in PRODUCTS])
    sales, coverage = synthetic_history()
    shift = today - SYNTHETIC_AS_OF
    coverage_records = [{"workspace": workspace, "sku": row.sku, "day": row.day + shift, "stockout": row.stockout}
                        for row in coverage.itertuples(index=False)]
    coverage_records.extend({"workspace": workspace, "sku": "lentils-500g", "day": today - timedelta(days=offset),
                             "stockout": False} for offset in range(1, 15))
    connection.execute(text(f"""INSERT INTO {SCHEMA}.sales_coverage (workspace, sku, day, stockout)
        VALUES (:workspace, :sku, :day, :stockout)"""), coverage_records)
    sales_units = sales.groupby("sku")["units"].sum().to_dict()
    opened_at = datetime.combine(today - timedelta(days=14), datetime.min.time(), tzinfo=IST)
    connection.execute(text(f"""INSERT INTO {SCHEMA}.stock_movements (workspace, sku, kind, units, occurred_at)
        VALUES (:workspace, :sku, 'opening', :units, :occurred_at)"""),
        [{"workspace": workspace, "sku": offer.sku, "units": offer.on_hand + int(sales_units.get(offer.sku, 0)),
          "occurred_at": opened_at} for offer in PRODUCTS])
    connection.execute(text(f"""INSERT INTO {SCHEMA}.stock_movements (workspace, sku, kind, units, occurred_at)
        VALUES (:workspace, :sku, 'sale', :units, :occurred_at)"""),
        [{"workspace": workspace, "sku": row.sku, "units": -row.units,
          "occurred_at": datetime.fromisoformat(row.sold_at) + shift} for row in sales.itertuples(index=False)])


def product_rows(connection: Connection, workspace: str) -> list[dict]:
    return [dict(row) for row in connection.execute(text(f"""SELECT sku, label, pack_units, pack_cost_paise,
        selling_price_paise, supplier_cap, on_hand FROM {SCHEMA}.products
        WHERE workspace = :workspace ORDER BY sku"""), {"workspace": workspace}).mappings()]


def snapshot(workspace: str) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    today = now_day()
    scope = {"workspace": workspace, "first": today - timedelta(days=14)}
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        seed_workspace(connection, workspace, today)
        rows = product_rows(connection, workspace)
        coverage = [dict(row) for row in connection.execute(text(f"""SELECT sku, day, stockout
            FROM {SCHEMA}.sales_coverage WHERE workspace = :workspace AND day >= :first"""), scope).mappings()]
        sales = [dict(row) for row in connection.execute(text(f"""SELECT sku, occurred_at AS sold_at, -units AS units
            FROM {SCHEMA}.stock_movements WHERE workspace = :workspace AND kind = 'sale'
            AND occurred_at >= (cast(:first AS date)::timestamp AT TIME ZONE 'Asia/Kolkata')"""), scope).mappings()]
        movements = [dict(row) for row in connection.execute(text(f"""SELECT sku, kind, units, occurred_at AS "occurredAt"
            FROM {SCHEMA}.stock_movements WHERE workspace = :workspace AND reference_id IS NOT NULL
            ORDER BY id DESC LIMIT 12"""), scope).mappings()]
    forecasts = forecast(pd.DataFrame(sales, columns=["sku", "sold_at", "units"]),
                         pd.DataFrame(coverage, columns=["sku", "day", "stockout"]), today)
    return rows, forecasts, sales, movements


def public_product(row: dict) -> dict:
    return {"sku": row["sku"], "label": row["label"], "packUnits": row["pack_units"], "onHand": row["on_hand"]}


def dashboard(workspace: str) -> dict:
    products, forecasts, sales, movements = snapshot(workspace)
    demand = {row["sku"]: row for row in forecasts}
    totals = Counter()
    for row in sales:
        day = row["sold_at"].astimezone(IST).date().isoformat()
        totals[day] += row["units"]
    today = now_day()
    return {
        "synthetic": True,
        "products": [public_product(row) | demand.get(row["sku"], {"forecastUnits": None, "observedDays": 0,
                                                                  "lowConfidence": True}) for row in products],
        "salesSeries": [{"day": day, "units": totals[day]} for day in
                        ((today - timedelta(days=offset)).isoformat() for offset in range(14, -1, -1))],
        "movements": movements,
    }


def plan(workspace: str, budget: int) -> dict:
    started = perf_counter()
    products, forecasts, _, _ = snapshot(workspace)
    demand = {row["sku"]: row["forecastUnits"] for row in forecasts}
    eligible = []
    for row in products:
        expected = demand.get(row["sku"])
        if expected is None:
            continue
        gap = max(expected - row["on_hand"], 0)
        units, cost = row["pack_units"], row["pack_cost_paise"]
        maximum = min(row["supplier_cap"], (gap + units - 1) // units)
        margin = row["selling_price_paise"] - (cost + units - 1) // units
        if maximum > 0 and margin > 0:
            eligible.append(PlanningSku(row["sku"], gap, units, cost, margin, maximum))
    catalog = tuple(eligible)
    result = solve(catalog, budget)
    suggestions = suggest_matches("sona masuri rice 1 kg", [public_product(row) for row in products])
    matching = {"suggestedSku": suggestions[0]["sku"], "score": suggestions[0]["score"],
                "requiresReview": True} if suggestions else None
    return {"synthetic": True, "catalogSize": len(catalog), "budgetPaise": budget, **result,
            "forecast": forecasts, "matching": matching, "greedyBaseline": greedy_baseline(catalog, budget),
            "pipelineMs": round((perf_counter() - started) * 1000, 3)}


def normalized(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKC", value).casefold() if ch.isalnum())


def fingerprint(record: dict) -> str:
    content = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(content.encode()).hexdigest()


def business_key(payload: dict) -> str:
    stamp = date.fromisoformat(payload["invoiceDate"])
    fiscal_year = stamp.year if stamp.month >= 4 else stamp.year - 1
    supplier, number = normalized(payload["supplier"]), normalized(payload["invoiceNumber"])
    if not supplier or not number:
        raise ProductError(422, "invoice_identity_required")
    return fingerprint({"supplier": supplier, "number": number, "fiscalYear": fiscal_year})


def validate_invoice_lines(payload: dict, source_labels: list[str], products: list[dict], *, final: bool) -> None:
    if len(payload["lines"]) != len(source_labels):
        raise ProductError(422, "invoice_line_count_mismatch")
    catalog = {row["sku"]: row for row in products}
    for line, original_label in zip(payload["lines"], source_labels, strict=True):
        if line["sku"] is None and not final:
            continue
        if line["sku"] not in catalog:
            raise ProductError(422, "invoice_review_required" if final else "invalid_product")
        selected = parse_pack(catalog[line["sku"]]["label"])
        source = parse_pack(original_label)
        reviewed = parse_pack(line["label"])
        if not all((selected, source, reviewed)) or not (selected[1:] == source[1:] == reviewed[1:]):
            raise ProductError(422, "invoice_pack_mismatch")


def invoice_row(connection: Connection, workspace: str, invoice_id: UUID) -> dict:
    record = connection.execute(text(f"""SELECT id, version, status, source, source_fingerprint, source_labels,
        business_key, payload
        FROM {SCHEMA}.invoices WHERE workspace = :workspace AND id = :id"""),
        {"workspace": workspace, "id": invoice_id}).mappings().one_or_none()
    if not record:
        raise ProductError(404, "invoice_not_found")
    return dict(record)


def invoice_response(record: dict, products: list[dict]) -> dict:
    from app.invoice_ai import suggest_matches

    payload = record["payload"]
    candidates = [public_product(row) for row in products]
    lines = [line | {"candidates": suggest_matches(line["label"], candidates),
                     "reviewRequired": line["sku"] is None} for line in payload["lines"]]
    return {"id": str(record["id"]), "version": record["version"], "status": record["status"],
            "source": record["source"], **payload, "lines": lines}


def create_invoice(workspace: str, source: str, payload: dict, source_hash: str) -> dict:
    invoice_id = uuid4()
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        seed_workspace(connection, workspace, now_day())
        result = connection.execute(text(f"""SELECT count(*) FROM {SCHEMA}.invoices WHERE workspace = :workspace"""),
                                    {"workspace": workspace}).scalar_one()
        if result >= 24:
            raise ProductError(429, "invoice_capacity")
        connection.execute(text(f"""INSERT INTO {SCHEMA}.invoices
            (workspace, id, source, source_fingerprint, source_labels, business_key, payload)
            VALUES (:workspace, :id, :source, :source_hash, cast(:labels AS jsonb), :key, cast(:payload AS jsonb))"""),
            {"workspace": workspace, "id": invoice_id, "source": source, "source_hash": source_hash,
             "labels": json.dumps([line["label"] for line in payload["lines"]]),
             "key": business_key(payload), "payload": json.dumps(payload)})
        record = invoice_row(connection, workspace, invoice_id)
        catalog = product_rows(connection, workspace)
    return invoice_response(record, catalog)


def get_invoice(workspace: str, invoice_id: UUID) -> dict:
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        record = invoice_row(connection, workspace, invoice_id)
        catalog = product_rows(connection, workspace)
    return invoice_response(record, catalog)


def require_draft(record: dict, expected_version: int) -> None:
    if record["status"] != "draft" or record["version"] != expected_version:
        raise ProductError(409, "invoice_version_conflict")


def edit_invoice(workspace: str, invoice_id: UUID, expected_version: int, payload: dict) -> dict:
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        record = invoice_row(connection, workspace, invoice_id)
        require_draft(record, expected_version)
        catalog = product_rows(connection, workspace)
        validate_invoice_lines(payload, record["source_labels"], catalog, final=False)
        connection.execute(text(f"""UPDATE {SCHEMA}.invoices SET version = version + 1,
            payload = cast(:payload AS jsonb), business_key = :key WHERE workspace = :workspace AND id = :id"""),
            {"workspace": workspace, "id": invoice_id, "key": business_key(payload), "payload": json.dumps(payload)})
        record = invoice_row(connection, workspace, invoice_id)
    return invoice_response(record, catalog)


def existing_operation(connection: Connection, scope: dict) -> dict | None:
    found = connection.execute(text(f"""SELECT request_hash, result FROM {SCHEMA}.operation_keys
        WHERE workspace = :workspace AND operation = :operation AND key = :key"""), scope).mappings().one_or_none()
    if found is not None and found["request_hash"] != scope["request_hash"]:
        raise ProductError(409, "idempotency_conflict")
    return found["result"] if found is not None else None


def save_operation(connection: Connection, scope: dict, result: dict) -> None:
    connection.execute(text(f"""INSERT INTO {SCHEMA}.operation_keys (workspace, operation, key, request_hash, result)
        VALUES (:workspace, :operation, :key, :request_hash, cast(:result AS jsonb))"""),
        scope | {"result": json.dumps(result)})


def stock_change(connection: Connection, workspace: str, reference: UUID, kind: str, quantities: Counter) -> None:
    scope = {"workspace": workspace, "reference": reference, "kind": kind}
    for sku, delta in sorted(quantities.items()):
        values = scope | {"sku": sku, "delta": delta}
        updated = connection.scalar(text(f"""UPDATE {SCHEMA}.products SET on_hand = on_hand + :delta
            WHERE workspace = :workspace AND sku = :sku AND on_hand + :delta >= 0 RETURNING on_hand"""), values)
        if updated is None:
            raise ProductError(409, "insufficient_stock")
        connection.execute(text(f"""INSERT INTO {SCHEMA}.stock_movements (workspace, sku, kind, units, reference_id)
            VALUES (:workspace, :sku, :kind, :delta, :reference)"""), values)


def confirm_invoice(workspace: str, invoice_id: UUID, expected_version: int, key: str) -> dict:
    scope = {"workspace": workspace, "operation": "confirm_invoice", "key": key,
             "request_hash": fingerprint({"id": str(invoice_id), "version": expected_version})}
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        replay = existing_operation(connection, scope)
        if replay is not None:
            return replay
        record = invoice_row(connection, workspace, invoice_id)
        require_draft(record, expected_version)
        payload = record["payload"]
        validate_invoice_lines(payload, record["source_labels"], product_rows(connection, workspace), final=True)
        if sum(line["quantity"] * line["unitPricePaise"] for line in payload["lines"]) != payload["totalPaise"]:
            raise ProductError(422, "invoice_total_mismatch")
        values = {"workspace": workspace, "id": invoice_id, "business_key": record["business_key"],
                  "source_fingerprint": record["source_fingerprint"]}
        duplicate = connection.scalar(text(f"""SELECT 1 FROM {SCHEMA}.invoices
            WHERE workspace = :workspace AND id <> :id AND status = 'confirmed'
            AND (business_key = :business_key OR source_fingerprint = :source_fingerprint) LIMIT 1"""), values)
        if duplicate:
            raise ProductError(409, "duplicate_invoice")
        units = Counter()
        for line in payload["lines"]:
            units[line["sku"]] += line["quantity"]
        stock_change(connection, workspace, invoice_id, "receipt", units)
        connection.execute(text(f"""UPDATE {SCHEMA}.invoices SET status = 'confirmed', version = version + 1
            WHERE workspace = :workspace AND id = :id"""), values)
        result = {"id": str(invoice_id), "status": "confirmed"}
        save_operation(connection, scope, result)
    return result


def post_sale(workspace: str, lines: list[dict], key: str) -> dict:
    scope = {"workspace": workspace, "operation": "sale", "key": key, "request_hash": fingerprint({"lines": lines})}
    with db.runtime_engine().begin() as connection:
        lock_workspace(connection, workspace)
        replay = existing_operation(connection, scope)
        if replay is not None:
            return replay
        today = now_day()
        seed_workspace(connection, workspace, today)
        allowed = {row["sku"] for row in product_rows(connection, workspace)}
        deltas = Counter()
        for line in lines:
            if line["sku"] not in allowed:
                raise ProductError(422, "invalid_product")
            deltas[line["sku"]] -= line["quantity"]
        sale_id = uuid4()
        stock_change(connection, workspace, sale_id, "sale", deltas)
        connection.execute(text(f"""INSERT INTO {SCHEMA}.sales_coverage (workspace, sku, day, stockout)
            SELECT workspace, sku, :day, on_hand = 0 FROM {SCHEMA}.products WHERE workspace = :workspace
            ON CONFLICT (workspace, sku, day) DO UPDATE
            SET stockout = sales_coverage.stockout OR excluded.stockout"""), {"workspace": workspace, "day": today})
        result = {"id": str(sale_id)}
        save_operation(connection, scope, result)
    return result
