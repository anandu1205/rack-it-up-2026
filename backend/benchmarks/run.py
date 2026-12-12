"""Compare production planners on a frozen synthetic input matrix."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from app.planning import PlanningSku, greedy_baseline, solve


def evaluate(offers, quantities):
    spend = contribution = covered = 0
    for offer, quantity in zip(offers, quantities, strict=True):
        if not 0 <= quantity <= offer.max_packs:
            raise ValueError(f"Invalid pack count for {offer.sku}")
        served = min(offer.demand_gap, offer.pack_units * quantity)
        covered += served
        spend += offer.pack_cost_paise * quantity
        contribution += offer.margin_paise * served
    return spend, contribution, covered


def exhaustive(offers, budget):
    winner = None
    feasible = 0
    for quantities in product(*(range(offer.max_packs + 1) for offer in offers)):
        spend, contribution, _ = evaluate(offers, quantities)
        if spend <= budget:
            feasible += 1
            rank = (-contribution, spend, quantities)
            if winner is None or rank < winner:
                winner = rank
    return winner, feasible


def validate(plan, offers, budget, total_gap):
    by_sku = {line["sku"]: line for line in plan["lines"]}
    assert len(plan["lines"]) == len(by_sku) == len(offers)
    quantities = tuple(by_sku[offer.sku]["packs"] for offer in offers)
    spend, contribution, covered = evaluate(offers, quantities)
    assert spend == plan["spendPaise"] <= budget
    assert contribution == plan["contributionPaise"]
    assert covered == sum(line["coveredUnits"] for line in plan["lines"])
    assert plan["uncoveredUnits"] == sum(offer.demand_gap for offer in offers) - covered
    return plan | {"coverageUnits": covered, "totalUncoveredUnits": total_gap - covered}, quantities


def scenario(profile, tier, budget):
    offers = []
    total_gap = 0
    for sku, forecast, on_hand, pack, cost, margin, cap in sorted(profile["offers"]):
        gap = max(0, forecast - on_hand)
        total_gap += gap
        maximum = min(cap, (gap + pack - 1) // pack)
        if maximum and margin > 0:
            offers.append(PlanningSku(sku, gap, pack, cost, margin, maximum))
    offers = tuple(offers)

    optimized = solve(offers, budget)
    start = perf_counter()
    greedy = greedy_baseline(offers, budget)
    greedy_ms = round((perf_counter() - start) * 1000, 3)
    started = perf_counter()
    oracle, feasible = exhaustive(offers, budget)
    oracle_ms = round((perf_counter() - started) * 1000, 3)
    greedy, _ = validate(greedy, offers, budget, total_gap)
    if optimized["plan"] is None:
        raise ValueError(f"No CP-SAT plan for {profile['id']}/{tier}: {optimized['status']}")
    plan, quantities = validate(optimized["plan"], offers, budget, total_gap)
    rank = (-plan["contributionPaise"], plan["spendPaise"], quantities)
    assert optimized["status"] == "OPTIMAL" and optimized["primaryOptimal"] and optimized["tieBreakComplete"]
    assert rank == oracle, (profile["id"], tier, rank, oracle)
    delta = plan["contributionPaise"] - greedy["contributionPaise"]
    return {
        "profile": profile["id"],
        "budgetTier": tier,
        "budgetPaise": budget,
        "totalGapUnits": total_gap,
        "solver": optimized | {"plan": plan},
        "greedy": greedy | {"executionMs": greedy_ms},
        "oracle": {"match": True, "feasibleCombinations": feasible, "executionMs": oracle_ms},
        "contributionDeltaPaise": delta,
        "contributionDeltaPercent": round(100 * delta / greedy["contributionPaise"], 6)
        if greedy["contributionPaise"] else None,
    }


def summarize(rows):
    deltas = [row["contributionDeltaPaise"] for row in rows]
    relative = [row["contributionDeltaPercent"] for row in rows if row["contributionDeltaPercent"] is not None]
    metrics = ("spendPaise", "contributionPaise", "coverageUnits", "totalUncoveredUnits")
    plans = {
        "cpSat": [row["solver"]["plan"] for row in rows],
        "greedy": [row["greedy"] for row in rows],
    }
    return {
        "cases": len(rows),
        "wins": sum(x > 0 for x in deltas),
        "ties": deltas.count(0),
        "losses": sum(x < 0 for x in deltas),
        "meanDeltaPaise": mean(deltas),
        "medianDeltaPaise": median(deltas),
        "relativeCases": len(relative),
        "meanDeltaPercent": mean(relative) if relative else None,
        "medianDeltaPercent": median(relative) if relative else None,
        "oracleMatches": sum(row["oracle"]["match"] for row in rows),
        "statuses": dict(Counter(row["solver"]["status"] for row in rows)),
        "localMedianSolverMs": median(row["solver"]["solverMs"] for row in rows),
        "totals": {method: {metric: sum(plan[metric] for plan in results) for metric in metrics}
                   for method, results in plans.items()},
    }


def main():
    dataset = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    rows = [scenario(profile, tier, value)
            for profile in dataset["profiles"]
            for tier, value in zip(dataset["budgetTiers"], profile["budgetPaise"], strict=True)]
    output = {"dataset": dataset["dataset"], "schemaVersion": 1, "summary": summarize(rows), "cases": rows}
    Path(sys.argv[2]).write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output["summary"], indent=2))


if __name__ == "__main__":
    main()
