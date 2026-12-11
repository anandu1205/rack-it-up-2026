# KiranaIQ feasibility backend

The backend supports a fixed synthetic catalog and a database-scoped session check. It has no real invoice intake or stock-write endpoint.

## Run from `backend/`

Use the CPython version in `.python-version` for Render. For verification, install the test dependencies with `python -m pip install --only-binary=:all: -r requirements-dev.txt`. The runtime only needs `requirements.txt`.

- Verify local contracts and algorithms with `python -m pytest -q`. The API tests substitute PostgreSQL in memory, so their results do not establish deployed persistence or isolation.
- Run the fixed 10-SKU pipeline with `python -m app.bench --samples 30`. Its timings exclude network, HTTP, and database time.
- Provision an authorized Supabase project and set `DATABASE_URL` to its PostgreSQL runtime connection URL in the execution environment. Use the session-mode pooler where IPv4 is required. Set `MIGRATION_DATABASE_URL` for a separate migration role if available. The driver enforces `verify-full`; if the database requires a dedicated CA, set `DATABASE_CA_FILE` to an approved certificate stored outside the repository.
- Apply the single migration explicitly with `python -m alembic upgrade head` from an authorized console. The migration creates the private `kirana_feasibility` schema and tables. If the runtime uses a separate database role, grant it schema access and only the table privileges needed for the probes. Keep the schema out of the Supabase Data API. Check transaction behavior with `python -m app.db` using the runtime role. The probe inserts a unique temporary test marker, verifies commit and rollback visibility, and removes the committed marker.
- Set `FRONTEND_ORIGIN` to the exact public frontend origin with no trailing slash. Provide `SESSION_SECRET` as a secret of at least 32 characters. For a local HTTP proxy to a localhost origin only, set `SESSION_COOKIE_SECURE=false`. The application's default remains a secure host-only cookie.
- For the Render service with `backend/` as root, start with `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. The host's health check can use `/api/v1/health/ready`; callers receive 503 until the migrated database and session configuration are ready. Credentials and migration commands are separate from the application startup.

The representative planner request is `POST /api/v1/purchase-plans` with `{"budgetPaise":350000}`, a demo session cookie, and the `X-CSRF-Token` returned by the session endpoint. Measure warm HTTP requests and cold wake separately from the local pipeline benchmark.
