import os
from concurrent.futures import ThreadPoolExecutor
from secrets import token_hex

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import db, product
from app.main import COOKIE, app, hash_token

ORIGIN = "https://kirana-test.example"
API = "/api/v1"


def test_business_duplicate_key_normalizes_fiscal_year():
    first = {"supplier": "Sample Grain Supply", "invoiceNumber": "SYN-1042", "invoiceDate": "2026-12-10"}
    same = {"supplier": "sample grain supply", "invoiceNumber": "syn 1042", "invoiceDate": "2027-03-01"}
    assert product.business_key(first) == product.business_key(same)
    assert product.business_key(first) != product.business_key(same | {"invoiceDate": "2027-04-01"})


def test_pack_check_preserves_immutable_source_and_checks_reviewed_label():
    catalog = [{"sku": "a", "label": "Rice 1 kg"}, {"sku": "b", "label": "Lentils 500 g"}]
    product.validate_invoice_lines({"lines": [{"sku": "a", "label": "Rice 1000 g"}]}, ["Rice 1 kg"], catalog, final=True)
    with pytest.raises(product.ProductError, match="invoice_pack_mismatch"):
        product.validate_invoice_lines({"lines": [{"sku": "b", "label": "Lentils 500 g"}]}, ["Rice 1 kg"], catalog, final=False)
    with pytest.raises(product.ProductError, match="invoice_pack_mismatch"):
        product.validate_invoice_lines({"lines": [{"sku": "b", "label": "Rice 1 kg"}]}, ["Lentils 500 g"], catalog, final=True)
    with pytest.raises(product.ProductError, match="invoice_review_required"):
        product.validate_invoice_lines({"lines": [{"sku": None, "label": "Lentils 500 g"}]}, ["Lentils 500 g"], catalog, final=True)
    for ambiguous in ("Rice 2 x 1 kg", "Rice 1 kg + 500 g", "Rice"):
        with pytest.raises(product.ProductError, match="invoice_pack_mismatch"):
            product.validate_invoice_lines({"lines": [{"sku": "a", "label": ambiguous}]}, ["Rice 1 kg"], catalog, final=True)


def test_persisted_snapshot_drives_planner(monkeypatch):
    pytest.importorskip("app.invoice_ai")
    rows = [{"sku": "rice-1kg", "label": "Rice 1 kg", "pack_units": 6, "pack_cost_paise": 6_000,
             "selling_price_paise": 1_500, "supplier_cap": 2, "on_hand": 8}]
    demand = [{"sku": "rice-1kg", "forecastUnits": 20}]
    monkeypatch.setattr(product, "snapshot", lambda _workspace: (rows, demand, [], []))
    assert product.plan("scope", 20_000)["plan"]["lines"][0]["packs"] == 2
    rows[0]["on_hand"] = 16
    assert product.plan("scope", 20_000)["plan"]["lines"][0]["packs"] == 1
    rows[0]["on_hand"] = 20
    assert product.plan("scope", 20_000)["plan"]["lines"] == []


@pytest.fixture
def postgres_clients(monkeypatch):
    authorized_test_url = os.environ.get("KIRANAIQ_TEST_DATABASE_URL")
    if not authorized_test_url:
        pytest.skip("Set KIRANAIQ_TEST_DATABASE_URL to an authorized migrated test database")
    monkeypatch.setenv("DATABASE_URL", authorized_test_url)
    monkeypatch.setenv("FRONTEND_ORIGIN", ORIGIN)
    monkeypatch.setenv("SESSION_SECRET", token_hex(32))
    db.runtime_engine.cache_clear()
    engine = db.runtime_engine()
    workspaces = []
    try:
        with TestClient(app, base_url=ORIGIN) as first, TestClient(app, base_url=ORIGIN) as second:
            headers = []
            for client in (first, second):
                opened = client.post(f"{API}/demo/session", headers={"Origin": ORIGIN})
                assert opened.status_code == 200
                workspaces.append(hash_token(client.cookies.get(COOKIE)))
                headers.append({"Origin": ORIGIN, "X-CSRF-Token": opened.json()["csrfToken"]})
            yield first, second, *headers, engine, workspaces
    finally:
        try:
            with engine.begin() as connection:
                for workspace in workspaces:
                    connection.execute(text("DELETE FROM kirana_feasibility.sessions WHERE token_hash = :workspace"),
                                       {"workspace": workspace})
        finally:
            engine.dispose()
            db.runtime_engine.cache_clear()


def test_postgresql_invoice_sales_isolation_and_ledger(postgres_clients):
    first, second, a, _, engine, workspaces = postgres_clients
    initial = first.get(f"{API}/dashboard").json()
    on_hand = {row["sku"]: row["onHand"] for row in initial["products"]}
    draft = first.post(f"{API}/invoices", json={}, headers=a).json()
    path = f"{API}/invoices/{draft['id']}"
    assert second.get(path).status_code == 404
    lines = [{key: value for key, value in line.items() if key in {"label", "quantity", "unitPricePaise"}} | {"sku": sku}
             for line, sku in zip(draft["lines"], ("rice-1kg", "lentils-500g"), strict=True)]
    edited = first.patch(path, headers=a, json={"expectedVersion": draft["version"], "lines": lines,
                         **{key: draft[key] for key in ("supplier", "invoiceNumber", "invoiceDate", "totalPaise")}}).json()
    confirm_headers = a | {"Idempotency-Key": "confirm-invoice"}
    first_post = first.post(f"{path}/confirm", headers=confirm_headers, json={"expectedVersion": edited["version"]})
    assert first_post.status_code == 200
    assert first.post(f"{path}/confirm", headers=confirm_headers, json={"expectedVersion": edited["version"]}).json() == first_post.json()
    repeat = first.post(f"{path}/confirm", headers=confirm_headers, json={"expectedVersion": edited["version"] + 1})
    assert repeat.status_code == 409 and repeat.json()["detail"] == "idempotency_conflict"
    second_draft = first.post(f"{API}/invoices", headers=a, json={}).json()
    duplicate_path = f"{API}/invoices/{second_draft['id']}"
    edited_duplicate = first.patch(duplicate_path, headers=a, json={"expectedVersion": second_draft["version"], "lines": lines,
                                   **{key: second_draft[key] for key in ("supplier", "invoiceNumber", "invoiceDate", "totalPaise")}}).json()
    duplicate = first.post(f"{duplicate_path}/confirm", headers=a | {"Idempotency-Key": "other-confirm"},
                           json={"expectedVersion": edited_duplicate["version"]})
    assert duplicate.status_code == 409 and duplicate.json()["detail"] == "duplicate_invoice"
    sale_headers = a | {"Idempotency-Key": "sale"}
    sale = first.post(f"{API}/sales", headers=sale_headers, json={"lines": [{"sku": "rice-1kg", "quantity": 2}]})
    assert sale.status_code == 200
    assert first.post(f"{API}/sales", headers=sale_headers, json={"lines": [{"sku": "rice-1kg", "quantity": 2}]}).json() == sale.json()
    updated = {row["sku"]: row["onHand"] for row in first.get(f"{API}/dashboard").json()["products"]}
    assert updated["rice-1kg"] == on_hand["rice-1kg"] and updated["lentils-500g"] == on_hand["lentils-500g"] + 3
    isolated = {row["sku"]: row["onHand"] for row in second.get(f"{API}/dashboard").json()["products"]}
    assert isolated == on_hand
    with engine.connect() as connection:
        quantities = dict(connection.execute(text("""SELECT sku, sum(units) FROM kirana_feasibility.stock_movements
            WHERE workspace = :workspace GROUP BY sku"""), {"workspace": workspaces[0]}).all())
    assert quantities == updated


def test_postgresql_serializes_oversell_and_rolls_back_prior_line(postgres_clients):
    first, _, a, _, _, workspaces = postgres_clients
    on_hand = {row["sku"]: row["onHand"] for row in first.get(f"{API}/dashboard").json()["products"]}
    failed = first.post(f"{API}/sales", headers=a | {"Idempotency-Key": "invalid-sale"}, json={"lines": [
        {"sku": "atta-1kg", "quantity": 1}, {"sku": "rice-1kg", "quantity": on_hand["rice-1kg"] + 1},
    ]})
    assert failed.status_code == 409
    assert first.get(f"{API}/dashboard").json()["movements"] == []

    def buy_all(key):
        try:
            product.post_sale(workspaces[0], [{"sku": "rice-1kg", "quantity": on_hand["rice-1kg"]}], key)
            return "posted"
        except product.ProductError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(buy_all, ("race-a", "race-b"))) == ["insufficient_stock", "posted"]
