# KiranaIQ

KiranaIQ helps a small kirana retailer review supplier invoices, track stock and plan what to buy on a fixed budget. The public demo uses a synthetic workspace with isolated sessions.

**[Open the public demo](https://kirana-iq.netlify.app)** · [Three-minute walkthrough](docs/demo-walkthrough.md) · [Planner benchmark](backend/benchmarks/README.md)

1. Load the bundled supplier invoice and inspect the saved Gemini extraction.
2. Confirm the suggested product matches and post the reviewed receipt.
3. Record a sale and check the inventory ledger.
4. Generate a purchase plan. Try ₹1,000 and ₹2,000 to see how spend, projected contribution and uncovered demand change.

## How it works

The Next.js frontend runs on Netlify and calls the FastAPI backend on Render through a same-origin proxy. The backend stores movements and approval state in Supabase PostgreSQL through SQLAlchemy. RapidFuzz suggests compatible products, while the user approves each match. Pandas aggregates completed sales days for a simple seven-day demand forecast. OR-Tools CP-SAT chooses supplier packs under the cash budget in integer paise.

The public demo uses a saved response bound to the bundled synthetic PDF. Live Gemini extraction requires server-side operator configuration and still creates a draft for review. Modeled contribution is a synthetic projection. The demo has no measured results from real shops.

## Run and verify

- Use the pinned Python runtime and see [backend setup](backend/README.md) for the PostgreSQL, TLS, migrations, environment and test commands.
- In `frontend/`, use the package manager version pinned in `package.json`. Run `pnpm install --frozen-lockfile`, then `pnpm build`. Set `KIRANAIQ_API_ORIGIN` to the authorized HTTPS backend before building the static Netlify export.
- Serve the export with the configured same-origin API proxy. The pure static files without that proxy cannot create a demo session.
