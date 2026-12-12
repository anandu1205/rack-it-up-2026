# KiranaIQ planner benchmark

The frozen matrix contains eight synthetic four-product profiles and five budgets per profile. It varies on-hand stock, seven-day forecast gaps, pack costs, contribution per covered unit and supplier caps. Every profile and budget is included in the report. The benchmark starts with forecast outputs so it isolates the purchasing decision.

From `backend/`, use the project's installed backend requirements:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -B benchmarks/run.py benchmarks/m6-scenarios.json benchmarks/m6-results.json
```

- [Inputs](m6-scenarios.json) give all supplier offers and budgets. Each row uses the field order in `columns`.
- [Results](m6-results.json) include both orders, statuses, modeled contribution, actual spend, shortfall covered, remaining gap and local timing.
- The oracle enumerates every integral pack vector under the same budget and caps. It maximizes contribution, minimizes spend on ties, and then minimizes pack counts in SKU order. The runner checks both plans against the input constraints and rejects a missing or unproved CP-SAT optimum.
- Win, tie and loss compare contribution first for the same budget. Absolute deltas cover all 40 cases. Relative deltas divide by greedy contribution and omit the 10 cases with a zero denominator. Coverage measures units filled from the forecast shortfall. `totalUncoveredUnits` also counts shortages on items excluded from planning by supply constraints.

CP-SAT won 8 comparisons, tied 32 and lost 0. All 40 matched the exhaustive oracle. The mean contribution gain was 662.5 paise per case and the median was zero. On the 30 positive-baseline cases, the mean relative gain was 4.99% and the median was 0%. Across this matrix, CP-SAT covered 615 units versus greedy's 628 units. The objective values contribution, so covering more units can be a different choice.

| Across all 40 cases | CP-SAT | Greedy |
| --- | ---: | ---: |
| Spend | ₹36,947 | ₹35,681 |
| Modeled contribution | ₹8,831 | ₹8,566 |
| Forecast shortfall covered | 615 units | 628 units |
| Forecast shortfall remaining | 1,355 units | 1,342 units |

Zero and ample budgets tied in all eight profiles. The wins fell in the tight (1), reference (2) and stretch (5) tiers. The separate planner unit suite also checks an equal-cost, equal-contribution SKU tie explicitly.

Execution timings describe the run environment only. These scenarios do not estimate shop profitability or represent a sample of retailers.

## Hosted latency

`hosted.py` checks the deployed revision first and uses the public synthetic session. Keep its network observations separate from the local matrix. The warm run sends one excluded warm-up and 30 sequential ₹1,000 planner requests. It reports median and nearest-rank p95 separately for request round trip and solver execution.

```powershell
python -B benchmarks/hosted.py warm benchmarks/m6-warm-api.json
```

The controlled cold run belongs in a quiet interval. Leave the service untouched for at least 15 minutes. A Render-generated disallow-all response to `/robots.txt` signals a sleeping instance without waking it. The subsequent direct readiness request starts the clock. The script stops on the first ready response from the expected revision or at the 90-second observation limit. Without the sleeping marker, classify the timing as an unconfirmed wake. [Render Free documentation](https://render.com/docs/free#spinning-down-on-idle)

```powershell
python -B benchmarks/hosted.py cold benchmarks/m6-cold-api.json
```
