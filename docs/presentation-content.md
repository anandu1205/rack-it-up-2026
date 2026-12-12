# KiranaIQ official template content

The organizer's [PowerPoint template](https://rackitup.karmaenterprises.tech/RackItUp-2026-PPT-Template.pptx) contains seven submission slides and an eighth instructions slide. Use the original header, logos and slide headings. Remove the instructions slide before submission. The text below is ready to place in the matching slots. The final populated deck is a submission deliverable.

## 1. Team details

- Project and team name — KiranaIQ
- Team leader and sole member — enter the participant's registered name
- Theme — Local Business & Commerce
- Sponsor track — Best Build with OxCode

## 2. Problem statement & existing solutions

- Kirana owners buy in supplier packs, often with a fixed amount of cash and incomplete daily sales records.
- Inventory ledgers and spreadsheets can show stock counts, while the owner still has to decide which packs fit the budget.
- Example from our synthetic store. After receiving five units and selling two, the owner can ask how ₹1,000 versus ₹2,000 changes the proposed order.

## 3. Your solution

- Review a supplier invoice and confirm pack-compatible catalog matches.
- Post stock once, record sales and retain a movement history.
- Forecast seven-day shortfalls from recent sales.
- Choose packs within a rupee budget and show contribution, spend and remaining shortages.

## 4. Live demo

- Load sample extraction → check matches and post stock → record a sale → compare budgets.
- Use two screenshots. Show the reviewed invoice and the ₹2,000 purchase plan.
- [Live app](https://kirana-iq.netlify.app) · [Code repository](https://github.com/anandu1205/rack-it-up-2026) · Add the demo video link after recording.

## 5. Tech stack & partner tools

Use the following nodes in the template diagram. Next.js on Netlify uses a same-origin API proxy to FastAPI on Render. FastAPI uses SQLAlchemy and Alembic with Supabase PostgreSQL. Gemini produces the structured synthetic invoice draft. RapidFuzz suggests catalog matches, and the human confirms before any stock write. Pandas prepares sales history for a moving-average forecast. OR-Tools CP-SAT uses shortfalls, prices, stock, pack sizes, supplier caps and budget to plan the order.

```mermaid
flowchart LR
  Browser[Next.js on Netlify] -->|Same-origin API proxy| API[FastAPI on Render]
  API -->|SQLAlchemy transactions| DB[(Supabase PostgreSQL)]
  API -->|Operator-only sample| AI[Gemini invoice draft]
  AI --> Match[RapidFuzz and human approval]
  Match -->|Confirmed receipt| DB
  DB --> Sales[Pandas sales forecast]
  Sales --> Solver[OR-Tools CP-SAT purchase plan]
  Solver --> Browser
```

- OxCode staged, reviewed and pushed the release. Show the verified [release commit and co-author trailer](https://github.com/anandu1205/rack-it-up-2026/commit/1720419a617db2747a0bed21ece7cfb0ff7945ca).
- The judge path uses a saved Gemini extraction tied to the bundled synthetic PDF. Live extraction requires operator authorization.

## 6. Feasibility, impact & conclusion

- Public browser test retained 55 units after a reload and showed 53 after the test sale. A fresh session retained its independent starting stock.
- Forty synthetic cases checked against exhaustive enumeration. CP-SAT won eight contribution comparisons, tied 32 and lost zero. Greedy covered more units in aggregate on this matrix.
- Designed to help small retailers compare restocking choices under a cash limit. Store field trials and realized business impact remain unmeasured.
- Next step after the hackathon. Validate forecast quality and purchase choices with consenting retailers using representative sales and supplier data.

## 7. Thank you

- KiranaIQ · [Open the live demo](https://kirana-iq.netlify.app) · Add the contact address approved by the participant.
