"""Fixed synthetic probes for Pandas, RapidFuzz, and CP-SAT feasibility."""

from dataclasses import dataclass
from datetime import date, datetime, time as day_time, timedelta
from fractions import Fraction
from math import ceil
from time import monotonic, perf_counter
from zoneinfo import ZoneInfo

import pandas as pd
from ortools.sat.python import cp_model
from rapidfuzz import fuzz, process, utils

IST = ZoneInfo("Asia/Kolkata")
SYNTHETIC_AS_OF = date(2026, 12, 11)
SOLVER_TIME_LIMIT = 3.0
SYNTHETIC_BUDGET = 350_000


@dataclass(frozen=True)
class Offer:
    sku: str
    label: str
    pack_units: int
    pack_cost_paise: int
    selling_price_paise: int
    on_hand: int
    supplier_cap: int


CATALOG = (
    Offer("atta-1kg", "Whole wheat atta 1 kg", 6, 24_000, 5_200, 5, 4),
    Offer("besan-500g", "Besan 500 g", 8, 36_800, 5_900, 3, 4),
    Offer("chai-250g", "Masala chai 250 g", 6, 48_000, 10_400, 5, 3),
    Offer("dal-1kg", "Toor dal 1 kg", 5, 54_000, 13_400, 4, 4),
    Offer("ghee-500ml", "Cow ghee 500 ml", 4, 104_000, 30_500, 2, 2),
    Offer("oil-1l", "Sunflower oil 1 l", 6, 68_400, 13_400, 6, 4),
    Offer("poha-500g", "Thick poha 500 g", 8, 24_000, 3_950, 4, 4),
    Offer("rice-1kg", "Sona masoori rice 1 kg", 6, 37_800, 7_600, 5, 4),
    Offer("salt-1kg", "Iodised salt 1 kg", 10, 20_000, 2_500, 7, 4),
    Offer("sugar-1kg", "White sugar 1 kg", 6, 26_400, 5_400, 5, 4),
)


@dataclass(frozen=True)
class PlanningSku:
    sku: str
    demand_gap: int
    pack_units: int
    pack_cost_paise: int
    margin_paise: int
    max_packs: int


def synthetic_history() -> tuple[pd.DataFrame, pd.DataFrame]:
    sales, coverage = [], []
    for index, offer in enumerate(CATALOG):
        for offset in range(14, 0, -1):
            day = SYNTHETIC_AS_OF - timedelta(days=offset)
            stockout = (index + offset) % 11 == 0
            coverage.append({"sku": offer.sku, "day": day, "stockout": stockout})
            quantity = 0 if stockout or (index + offset) % 6 == 0 else 3 + (index + offset) % 6
            if quantity:
                for units in (1, quantity - 1):
                    stamp = datetime.combine(day, day_time(14), tzinfo=IST)
                    sales.append({"sku": offer.sku, "sold_at": stamp.isoformat(), "units": units})
    return pd.DataFrame(sales), pd.DataFrame(coverage)


def forecast(sales: pd.DataFrame, coverage: pd.DataFrame, as_of: date) -> list[dict]:
    """Aggregate local sales dates, then use only observed, non-stockout completed days."""
    rows = sales.assign(day=pd.to_datetime(sales["sold_at"], utc=True).dt.tz_convert(IST).dt.date)
    totals = rows.groupby(["sku", "day"], as_index=False)["units"].sum()
    observed = coverage.loc[
        coverage["day"].between(as_of - timedelta(days=14), as_of, inclusive="left") & ~coverage["stockout"]
    ].merge(totals, on=["sku", "day"], how="left")
    observed["units"] = observed["units"].fillna(0).astype(int)
    summary = observed.groupby("sku", sort=True)["units"].agg(["sum", "count"])
    result = []
    for sku in sorted(coverage["sku"].unique()):
        units, days = (map(int, summary.loc[sku]) if sku in summary.index else (0, 0))
        # Integer half-up rounding avoids floating-point differences across platforms.
        demand = (2 * 7 * units + days) // (2 * days) if days else None
        result.append({"sku": sku, "forecastUnits": demand, "observedDays": days, "lowConfidence": days < 7})
    return result


def matching_probe() -> dict:
    # Filter pack-compatible products before ranking. A match is a suggestion, not a posting.
    candidates = {offer.sku: offer.label for offer in CATALOG if offer.pack_units == 6}
    match = process.extractOne("sona masuri rice 1 kg", candidates, scorer=fuzz.WRatio, processor=utils.default_process)
    return {"suggestedSku": match[2], "score": round(match[1], 2), "requiresReview": True}


def planning_catalog(forecasts: list[dict]) -> tuple[PlanningSku, ...]:
    demand_by_sku = {row["sku"]: row["forecastUnits"] for row in forecasts}
    eligible = []
    for offer in CATALOG:
        demand = demand_by_sku.get(offer.sku)
        if demand is None:
            continue
        gap = max(demand - offer.on_hand, 0)
        max_packs = min(offer.supplier_cap, ceil(Fraction(gap, offer.pack_units)))
        margin = offer.selling_price_paise - ceil(Fraction(offer.pack_cost_paise, offer.pack_units))
        if max_packs and margin > 0:
            eligible.append(PlanningSku(offer.sku, gap, offer.pack_units, offer.pack_cost_paise, margin, max_packs))
    return tuple(eligible)


def summarize_plan(catalog: tuple[PlanningSku, ...], packs: tuple[int, ...]) -> dict:
    spend = contribution = uncovered = 0
    lines = []
    for item, quantity in zip(catalog, packs, strict=True):
        covered = min(item.demand_gap, item.pack_units * quantity)
        spend += item.pack_cost_paise * quantity
        contribution += item.margin_paise * covered
        uncovered += item.demand_gap - covered
        lines.append({"sku": item.sku, "packs": quantity, "coveredUnits": covered})
    return {"spendPaise": spend, "contributionPaise": contribution, "uncoveredUnits": uncovered, "lines": lines}


def solve(catalog: tuple[PlanningSku, ...], budget_paise: int) -> dict:
    started = perf_counter()
    deadline = monotonic() + SOLVER_TIME_LIMIT
    catalog = tuple(sorted(catalog, key=lambda item: item.sku))
    model = cp_model.CpModel()
    packs = [model.new_int_var(0, item.max_packs, item.sku) for item in catalog]
    covered = [model.new_int_var(0, item.demand_gap, f"covered_{item.sku}") for item in catalog]
    for item, quantity, served in zip(catalog, packs, covered, strict=True):
        model.add_min_equality(served, [item.demand_gap, item.pack_units * quantity])
    spend = sum(item.pack_cost_paise * quantity for item, quantity in zip(catalog, packs, strict=True))
    contribution = sum(item.margin_paise * served for item, served in zip(catalog, covered, strict=True))
    model.add(spend <= budget_paise)
    model.maximize(contribution)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0

    def run() -> cp_model.CpSolverStatus:
        remaining = deadline - monotonic()
        if remaining <= 0:
            return cp_model.UNKNOWN
        solver.parameters.max_time_in_seconds = remaining
        return solver.solve(model)

    status = run()
    primary_status = status
    primary_optimal = status == cp_model.OPTIMAL
    tie_break_complete = False
    tie_status = None
    best = tuple(solver.value(quantity) for quantity in packs) if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None
    if primary_optimal:
        model.add(contribution == solver.value(contribution))
        tie_break_complete = True
        for objective in [spend, *packs]:
            model.minimize(objective)
            tie_status = run()
            if tie_status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                best = tuple(solver.value(quantity) for quantity in packs)
            if tie_status != cp_model.OPTIMAL:
                tie_break_complete = False
                status = cp_model.FEASIBLE if tie_status in (cp_model.FEASIBLE, cp_model.UNKNOWN) else cp_model.MODEL_INVALID
                if status == cp_model.MODEL_INVALID:
                    best = None
                break
            model.add(objective == solver.value(objective))

    return {
        "status": status.name,
        "primaryStatus": primary_status.name,
        "tieBreakStatus": tie_status.name if tie_status is not None else None,
        "primaryOptimal": primary_optimal,
        "tieBreakComplete": tie_break_complete,
        "solverMs": round((perf_counter() - started) * 1000, 3),
        "plan": summarize_plan(catalog, best) if best is not None else None,
    }


def greedy_baseline(catalog: tuple[PlanningSku, ...], budget_paise: int) -> dict:
    packs = [0] * len(catalog)
    remaining = budget_paise
    while True:
        choices = []
        for index, item in enumerate(catalog):
            if packs[index] >= item.max_packs or item.pack_cost_paise > remaining:
                continue
            marginal_units = max(0, min(item.pack_units, item.demand_gap - item.pack_units * packs[index]))
            if marginal_units:
                ratio = Fraction(marginal_units * item.margin_paise, item.pack_cost_paise)
                choices.append((-ratio, item.pack_cost_paise, item.sku, index))
        if not choices:
            return summarize_plan(catalog, tuple(packs))
        _, cost, _, index = min(choices)
        packs[index] += 1
        remaining -= cost


def representative_plan(budget_paise: int = SYNTHETIC_BUDGET) -> dict:
    started = perf_counter()
    sales, coverage = synthetic_history()
    forecasts = forecast(sales, coverage, SYNTHETIC_AS_OF)
    catalog = planning_catalog(forecasts)
    result = solve(catalog, budget_paise)
    return {
        "synthetic": True,
        "catalogSize": len(catalog),
        "budgetPaise": budget_paise,
        **result,
        "forecast": forecasts,
        "matching": matching_probe(),
        "greedyBaseline": greedy_baseline(catalog, budget_paise),
        "pipelineMs": round((perf_counter() - started) * 1000, 3),
    }
