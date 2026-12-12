# KiranaIQ backend

The backend supports a fixed synthetic catalog, editable supplier invoice drafts, transactional inventory and sales, forecasting, and purchase planning. It accepts the bundled synthetic invoice.

## Run from `backend/`

Use the CPython version in `.python-version` for Render. For verification, install the test dependencies with `python -m pip install --only-binary=:all: -r requirements-dev.txt`. The runtime only needs `requirements.txt`.

- Verify local contracts and algorithms with `python -m pytest -q`. Set `KIRANAIQ_TEST_DATABASE_URL` to an authorized disposable migrated PostgreSQL database, with its matching CA, to enable the database integration tests. The test fixture writes and cleans up its own synthetic workspaces.
- Run the fixed 10-SKU pipeline with `python -m app.bench --samples 30`. Its timings exclude network, HTTP, and database time.
- Provision an authorized Supabase project and set `DATABASE_URL` to its PostgreSQL runtime connection URL in the execution environment. Use the session-mode pooler where IPv4 is required. Set `MIGRATION_DATABASE_URL` for a separate migration role if available. The driver enforces `verify-full`; if the database requires a dedicated CA, set `DATABASE_CA_FILE` to an approved certificate stored outside the repository.
- Apply migrations explicitly with `python -m alembic upgrade head` from an authorized console. They create the private `kirana_feasibility` schema and session and inventory tables. If the runtime uses a separate role, grant it schema usage and the table and identity sequence permissions required by runtime operations. Keep the schema out of the Supabase Data API. `python -m app.db` exercises the legacy transaction probe with a temporary marker.
- Set `FRONTEND_ORIGIN` to the exact public frontend origin with no trailing slash. Provide `SESSION_SECRET` as a secret of at least 32 characters. For a local HTTP proxy to a localhost origin only, set `SESSION_COOKIE_SECURE=false`. The application's default remains a secure host-only cookie.
- For the Render service with `backend/` as root, start with `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. The host's health check can use `/api/v1/health/ready`; callers receive 503 until the migrated database and session configuration are ready. Credentials and migration commands are separate from the application startup.

The representative planner request is `POST /api/v1/purchase-plans` with `{"budgetPaise":350000}`, a demo session cookie, and the `X-CSRF-Token` returned by the session endpoint. Measure warm HTTP requests and cold wake separately from the local pipeline benchmark.

For live extraction of the bundled sample, configure `GEMINI_API_KEY`, `GEMINI_MODEL`, and `INVOICE_OPERATOR_TOKEN` in the authorized backend environment. The public saved extraction uses no provider call. See the [reproducible planner benchmark](benchmarks/README.md) for the scenario matrix.
