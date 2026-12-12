from secrets import token_hex

import pytest
from fastapi.testclient import TestClient

from app import db, product
from app.main import COOKIE, SOLVE_LOCK, app
from app.planning import representative_plan

ORIGIN = "https://frontend.test"
SESSION = "/api/v1/demo/session"
CHECK = "/api/v1/demo/check"
PLAN = "/api/v1/purchase-plans"


@pytest.fixture
def session_store(monkeypatch):
    """Exercise real middleware and cookie logic while explicitly replacing PostgreSQL."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused.invalid/test")
    monkeypatch.setenv("FRONTEND_ORIGIN", ORIGIN)
    monkeypatch.setenv("SESSION_SECRET", token_hex(32))
    records = {}

    def create(token_hash):
        record = {"marker": token_hex(8), "check_count": 0}
        records[token_hash] = record
        return record

    def mark(token_hash):
        record = records.get(token_hash)
        if record is not None:
            record["check_count"] = 1
        return record

    monkeypatch.setattr(db, "create_session", create)
    monkeypatch.setattr(db, "read_session", records.get)
    monkeypatch.setattr(db, "mark_session", mark)
    return records


def test_cookie_security_origin_csrf_and_session_isolation(session_store):
    with TestClient(app, base_url=ORIGIN) as first, TestClient(app, base_url=ORIGIN) as second:
        rejected = first.post(SESSION, headers={"origin": "https://foreign.test"})
        assert rejected.status_code == 403 and rejected.json()["detail"] == "untrusted_origin"
        assert not session_store
        opened = first.post(SESSION, headers={"origin": ORIGIN})
        reopened = second.post(SESSION, headers={"origin": ORIGIN})
        assert opened.status_code == reopened.status_code == 200
        cookie = opened.headers["set-cookie"].lower()
        assert all(attribute in cookie for attribute in ["httponly", "secure", "samesite=lax", "path=/api/v1"])
        assert "domain=" not in cookie
        assert opened.headers["cache-control"] == "no-store"
        assert first.cookies.get(COOKIE) and len(session_store) == 2
        a, b = opened.json(), reopened.json()
        assert a["marker"] != b["marker"]
        mismatch = first.post(CHECK, headers={"origin": ORIGIN, "x-csrf-token": b["csrfToken"]})
        assert mismatch.status_code == 403 and mismatch.json()["detail"] == "csrf_mismatch"
        assert first.post(CHECK, headers={"origin": ORIGIN, "x-csrf-token": a["csrfToken"]}).json()["checkCount"] == 1
        assert first.get(SESSION).json()["checkCount"] == 1
        assert second.get(SESSION).json()["checkCount"] == 0
        assert first.post(SESSION, headers={"origin": ORIGIN}).json()["marker"] == a["marker"]


def test_planner_requires_session_valid_budget_and_available_worker(session_store, monkeypatch):
    monkeypatch.setattr(product, "plan", lambda _workspace, budget: representative_plan(budget))
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.post(PLAN, json={"budgetPaise": 350_000}).status_code == 401
        session = client.post(SESSION, headers={"origin": ORIGIN}).json()
        headers = {"origin": ORIGIN, "x-csrf-token": session["csrfToken"]}
        for budget in ("350000", -1, 1_000_001, True):
            invalid = client.post(PLAN, headers=headers, json={"budgetPaise": budget})
            assert invalid.status_code == 422 and invalid.json() == {"detail": "invalid_input"}
        with SOLVE_LOCK:
            busy = client.post(PLAN, headers=headers, json={"budgetPaise": 350_000})
            assert busy.status_code == 429 and busy.json() == {"detail": "solver_busy"}
        planned = client.post(PLAN, headers=headers, json={"budgetPaise": 350_000})
        assert planned.status_code == 200 and planned.json()["status"] == "OPTIMAL"


def test_readiness_reports_missing_database_without_exposing_configuration(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_REVISION", "invalid-value")
    monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    with TestClient(app, base_url=ORIGIN) as client:
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        assert response.json()["database"] == "unconfigured" and response.json()["revision"] is None
        assert response.headers["cache-control"] == "no-store"
