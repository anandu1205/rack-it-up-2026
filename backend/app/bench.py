"""Measure the fixed synthetic pipeline directly, without HTTP or remote services."""

import argparse
import json
from math import ceil
from statistics import median

from app.planning import SYNTHETIC_BUDGET, representative_plan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=30, choices=range(1, 101), metavar="1..100")
    args = parser.parse_args()
    warmup = representative_plan()
    results = [representative_plan() for _ in range(args.samples)]
    pipeline = sorted(result["pipelineMs"] for result in results)
    solver = sorted(result["solverMs"] for result in results)
    p95_index = ceil(args.samples * 0.95) - 1
    print(json.dumps({
        "scope": "synthetic pipeline only, excludes HTTP, database and network",
        "budgetPaise": SYNTHETIC_BUDGET,
        "catalogSize": warmup["catalogSize"],
        "samples": args.samples,
        "firstPipelineMs": warmup["pipelineMs"],
        "warmPipelineMedianMs": median(pipeline),
        "warmPipelineP95Ms": pipeline[p95_index],
        "warmSolverP95Ms": solver[p95_index],
        "statuses": sorted({result["status"] for result in results}),
        "plan": warmup["plan"],
        "greedyBaseline": warmup["greedyBaseline"],
    }))


if __name__ == "__main__":
    main()
