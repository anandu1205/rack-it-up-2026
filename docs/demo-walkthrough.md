# KiranaIQ three-minute walkthrough

**Recording target:** 2:45. Open a fresh demo session at the [public app](https://kirana-iq.netlify.app) and verify the release before recording. Pin the [repository](https://github.com/anandu1205/rack-it-up-2026) as the closing link. Keep a preopened screenshot of the sample invoice and planner as a backup if the free service is waking.

If the side-by-side view has passed its public smoke test by recording time, show both budgets in that view, then open the single ₹2,000 plan for the product-level order and the greedy line.

| Time | Screen | Narration and action |
| --- | --- | --- |
| 0:00–0:20 | Overview | “A kirana owner has a cash limit and dozens of restock choices. KiranaIQ turns the shop's stock and recent sales into a purchase plan that fits that budget. This is a synthetic store.” Point to stock, recent sales and the reorder watchlist. |
| 0:20–0:55 | Supplier invoices | Open the synthetic PDF, then load the saved Gemini extraction. Point to Rice 1 kg ×2, Lentils 500 g ×3 and ₹275. Show that catalog matches are suggestions, select them explicitly, save the review, check the human approval box and post. |
| 0:55–1:25 | Inventory | Show the +2 rice and +3 lentils ledger entries and 55 total units. Reload once and reopen Inventory. Record two lentils sold. Show the −2 movement and the updated overview totals of 53 in stock and 262 sold. |
| 1:25–2:15 | Purchase planner | Run ₹1,000 and then ₹2,000. Point out spend, remaining budget, modeled contribution and uncovered forecast. At ₹2,000 say, “The optimized order projects ₹22 more contribution for ₹40 more spend, while leaving 16 more forecast units uncovered. This is the trade-off the retailer can see before ordering.” |
| 2:15–2:45 | Technical proof and close | “We tested 40 fixed synthetic cases. CP-SAT matched exhaustive enumeration in all 40, won eight contribution comparisons and tied 32. Greedy covered more total units in this set. KiranaIQ exposes those trade-offs so the owner can choose a budget.” Close on the live app and repository links. |

## Evidence to capture

- Overview with the synthetic badge and the post-sale totals.
- Invoice review with the saved Gemini label and an unresolved match. Never capture operator credentials or inputs.
- The ₹2,000 planner with spend, remaining budget, contribution, uncovered units and solver status. If two-budget comparison is absent on the published revision, capture each plan separately.
- The public commit with the OxCode co-author trailer for the sponsor track.

Public judges use the saved extraction of the bundled invoice. Live Gemini is operator-authorized separately. The contribution values are projections using synthetic forecasts and margins. They are neither realized retailer gains nor measured cash savings.
