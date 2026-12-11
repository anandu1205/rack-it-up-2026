from datetime import date, timedelta
from itertools import product

import pandas as pd
import pytest
from ortools.sat.python import cp_model

from app.planning import PlanningSku, forecast, matching_probe, representative_plan, solve


def brute_force(catalog, budget):
    candidates = []
    for packs in product(*(range(item.max_packs + 1) for item in catalog)):
        spend = sum(quantity * item.pack_cost_paise for quantity, item in zip(packs, catalog, strict=True))
        if spend <= budget:
            contribution = sum(
                min(item.demand_gap, quantity * item.pack_units) * item.margin_paise
                for quantity, item in zip(packs, catalog, strict=True)
            )
            candidates.append((-contribution, spend, packs))
    return min(candidates)


@pytest.mark.parametrize("budget", [0, 5, 6, 9, 12, 29, 100])
def test_cp_sat_matches_an_independent_exhaustive_oracle(budget):
    catalog = (
        PlanningSku("a", 5, 3, 6, 2, 2),
        PlanningSku("b", 5, 3, 6, 2, 2),
        PlanningSku("c", 9, 4, 9, 3, 1),
    )
    expected, spend, packs = brute_force(catalog, budget)
    actual = solve(catalog[::-1], budget)
    assert actual["status"] == "OPTIMAL"
    assert actual["primaryOptimal"] and actual["tieBreakComplete"]
    assert actual["plan"]["contributionPaise"] == -expected
    assert actual["plan"]["spendPaise"] == spend
    assert tuple(line["packs"] for line in actual["plan"]["lines"]) == packs


class StubSolver:
    def __init__(self, statuses):
        self.statuses = iter(statuses)
        self.parameters = type("Parameters", (), {})()
        self.value_calls = 0

    def solve(self, _model):
        self.raw_status = next(self.statuses)
        return self.raw_status

    def value(self, _expression):
        assert self.raw_status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        self.value_calls += 1
        return 1


@pytest.mark.parametrize("raw_status", [cp_model.UNKNOWN, cp_model.INFEASIBLE, cp_model.MODEL_INVALID])
def test_unsolved_primary_status_has_no_incumbent(monkeypatch, raw_status):
    stub = StubSolver([raw_status])
    monkeypatch.setattr(cp_model, "CpSolver", lambda: stub)
    actual = solve((PlanningSku("a", 2, 2, 4, 3, 1),), 20)
    assert actual["primaryStatus"] == actual["status"] == raw_status.name
    assert actual["plan"] is None and stub.value_calls == 0


@pytest.mark.parametrize("statuses", [[cp_model.FEASIBLE], [cp_model.OPTIMAL, cp_model.UNKNOWN]])
def test_feasible_status_preserves_last_valid_incumbent(monkeypatch, statuses):
    stub = StubSolver(statuses)
    monkeypatch.setattr(cp_model, "CpSolver", lambda: stub)
    actual = solve((PlanningSku("a", 2, 2, 4, 3, 1),), 20)
    assert actual["primaryStatus"] == statuses[0].name
    assert actual["tieBreakStatus"] == ("UNKNOWN" if len(statuses) == 2 else None)
    assert actual["status"] == "FEASIBLE" and not actual["tieBreakComplete"]
    assert actual["plan"]["lines"][0]["packs"] == 1


def test_pandas_uses_local_days_and_includes_observed_zeros():
    as_of = date(2026, 12, 11)
    sales = pd.DataFrame([
        {"sku": "a", "sold_at": "2026-12-07T19:01:00Z", "units": 2},
        {"sku": "a", "sold_at": "2026-12-08T08:00:00Z", "units": 4},
        {"sku": "a", "sold_at": "2026-12-10T23:00:00Z", "units": 80},
        {"sku": "a", "sold_at": "2026-12-10T10:00:00Z", "units": 40},
    ])
    coverage = pd.DataFrame([
        {"sku": "a", "day": as_of - timedelta(days=3), "stockout": False},
        {"sku": "a", "day": as_of - timedelta(days=2), "stockout": False},
        {"sku": "a", "day": as_of - timedelta(days=1), "stockout": True},
        {"sku": "a", "day": as_of, "stockout": False},
        {"sku": "b", "day": as_of, "stockout": False},
    ])
    assert forecast(sales, coverage, as_of) == [
        {"sku": "a", "forecastUnits": 21, "observedDays": 2, "lowConfidence": True},
        {"sku": "b", "forecastUnits": None, "observedDays": 0, "lowConfidence": True},
    ]


def test_representative_solver_and_candidate_ranking():
    result = representative_plan()
    assert result["synthetic"] and result["catalogSize"] == 10
    assert result["status"] == "OPTIMAL"
    assert result["plan"]["spendPaise"] <= result["budgetPaise"]
    assert result["plan"]["contributionPaise"] >= result["greedyBaseline"]["contributionPaise"]
    match = matching_probe()
    assert match["suggestedSku"] == "rice-1kg" and match["requiresReview"]
