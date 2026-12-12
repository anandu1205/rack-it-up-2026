"""KiranaIQ API for the synthetic MVP."""

import hashlib
import hmac
import os
import re
from datetime import date
from secrets import token_urlsafe
from threading import Lock
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator
from sqlalchemy.exc import SQLAlchemyError

from app import db, product

COOKIE = "kirana_probe_session"
SESSION_TTL_SECONDS = 30 * 60
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
SOLVE_LOCK = Lock()
app = FastAPI(title="KiranaIQ", version="0.2.0", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def prevent_shared_cache(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(_request: Request, _error: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "invalid_input"}, status_code=422)


@app.exception_handler(SQLAlchemyError)
async def database_unavailable(_request: Request, _error: SQLAlchemyError) -> JSONResponse:
    return JSONResponse({"detail": "database_unavailable"}, status_code=503)


@app.exception_handler(db.SessionCapacityError)
async def session_capacity(_request: Request, _error: db.SessionCapacityError) -> JSONResponse:
    return JSONResponse({"detail": "session_capacity"}, status_code=429, headers={"Retry-After": "60"})


@app.exception_handler(product.ProductError)
async def product_error(_request: Request, error: product.ProductError) -> JSONResponse:
    return JSONResponse({"detail": error.code}, status_code=error.status)


def trusted_origin() -> str | None:
    configured = os.environ.get("FRONTEND_ORIGIN", "").strip()
    try:
        origin = urlsplit(configured)
    except ValueError:
        return None
    if not origin.hostname or origin.username or origin.password or origin.path or origin.query or origin.fragment:
        return None
    if origin.scheme == "https" or (origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "::1"}):
        return configured
    return None


def require_origin(request: Request) -> None:
    trusted = trusted_origin()
    if not trusted or request.headers.get("origin") != trusted:
        raise HTTPException(403, "untrusted_origin")


def csrf_for(token: str) -> str:
    secret = os.environ.get("SESSION_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, "session_unconfigured")
    return hmac.new(secret.encode(), f"csrf:{token}".encode(), hashlib.sha256).hexdigest()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def require_database_config() -> None:
    if not os.environ.get("DATABASE_URL"):
        raise HTTPException(503, "database_unconfigured")


def read_session(token: Annotated[str | None, Cookie(alias=COOKIE)] = None) -> tuple[str, dict]:
    if token is None or TOKEN_PATTERN.fullmatch(token) is None:
        raise HTTPException(401, "session_required")
    require_database_config()
    record = db.read_session(hash_token(token))
    if not record:
        raise HTTPException(401, "session_required")
    return token, record


Session = Annotated[tuple[str, dict], Depends(read_session)]


def require_csrf(request: Request, session: Session) -> str:
    require_origin(request)
    token, _record = session
    supplied = request.headers.get("x-csrf-token", "").encode()
    if not hmac.compare_digest(supplied, csrf_for(token).encode()):
        raise HTTPException(403, "csrf_mismatch")
    return hash_token(token)


def session_response(token: str, record: dict) -> dict:
    return {"marker": record["marker"], "checkCount": record["check_count"], "csrfToken": csrf_for(token)}


def revision() -> str | None:
    candidate = os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("APP_REVISION", "")
    return candidate if re.fullmatch(r"[0-9a-f]{40}", candidate) else None


@app.get("/api/v1/health/ready")
def ready(response: Response) -> dict:
    state = db.database_state()
    ready_for_sessions = bool(trusted_origin()) and len(os.environ.get("SESSION_SECRET", "")) >= 32
    is_ready = state == "ready" and ready_for_sessions
    if not is_ready:
        response.status_code = 503
    return {"ready": is_ready, "database": state, "sessionConfigured": ready_for_sessions, "revision": revision()}


@app.post("/api/v1/demo/session")
def create_session(request: Request, response: Response) -> dict:
    require_origin(request)
    require_database_config()
    token = request.cookies.get(COOKIE)
    if token and TOKEN_PATTERN.fullmatch(token):
        current = db.read_session(hash_token(token))
        if current is not None:
            return session_response(token, current)
    token = token_urlsafe(32)
    csrf_for(token)
    record = db.create_session(hash_token(token))
    origin = trusted_origin()
    local_insecure = origin.startswith("http://") and os.getenv("SESSION_COOKIE_SECURE", "true") == "false"
    response.set_cookie(
        COOKIE, token, httponly=True, secure=not local_insecure,
        samesite="lax", max_age=SESSION_TTL_SECONDS, path="/api/v1",
    )
    return session_response(token, record)


@app.get("/api/v1/demo/session")
def current_session(session: Session) -> dict:
    return session_response(*session)


@app.post("/api/v1/demo/check")
def check_session(token_hash: Annotated[str, Depends(require_csrf)]) -> dict:
    record = db.mark_session(token_hash)
    if record is None:
        raise HTTPException(401, "session_required")
    return {"marker": record["marker"], "checkCount": record["check_count"]}


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    budgetPaise: Annotated[int, Field(strict=True, ge=0, le=1_000_000)]


WriteWorkspace = Annotated[str, Depends(require_csrf)]
OperationKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Sku = Annotated[str, StringConstraints(min_length=1, max_length=48, pattern=r"^[a-z0-9-]+$")]
Units = Annotated[int, Field(strict=True, ge=1, le=10_000)]
Paise = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]
Version = Annotated[int, Field(strict=True, ge=1, le=1_000_000)]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InvoiceLine(Command):
    label: Label
    quantity: Units
    unitPricePaise: Paise
    sku: Sku | None


class InvoicePayload(Command):
    supplier: Label
    invoiceNumber: Label
    invoiceDate: date
    totalPaise: Paise
    lines: Annotated[list[InvoiceLine], Field(min_length=1, max_length=10)]

    @field_validator("invoiceDate", mode="before")
    @classmethod
    def iso_date(cls, value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("Expected an ISO date")
        return value


class InvoiceEdit(InvoicePayload):
    expectedVersion: Version


class InvoiceConfirmation(Command):
    expectedVersion: Version


class SaleLine(Command):
    sku: Sku
    quantity: Units


class SaleCommand(Command):
    lines: Annotated[list[SaleLine], Field(min_length=1, max_length=10)]


@app.get("/api/v1/dashboard")
def dashboard(session: Session) -> dict:
    return product.dashboard(hash_token(session[0]))


@app.get("/api/v1/invoice-sample")
def invoice_sample(_session: Session) -> Response:
    from app.ai_probe import synthetic_invoice_pdf

    return Response(synthetic_invoice_pdf(), media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="synthetic-invoice.pdf"'})


@app.post("/api/v1/invoices")
def create_invoice(_command: Command, workspace: WriteWorkspace,
                   authorization: Annotated[str | None, Header()] = None) -> dict:
    from app.ai_probe import synthetic_invoice_pdf
    from app.invoice_ai import InvoiceAIError, extract_sample

    token = None
    if authorization is not None:
        scheme, separator, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not separator or not token:
            raise HTTPException(401, "operator_unauthorized")
    try:
        source, extracted = extract_sample(token)
    except InvoiceAIError as error:
        raise HTTPException(error.status_code, error.code) from None
    try:
        payload = InvoicePayload.model_validate({
            "supplier": extracted["supplier"], "invoiceNumber": extracted["invoice_number"],
            "invoiceDate": extracted["invoice_date"], "totalPaise": extracted["total_paise"],
            "lines": [{"label": line["label"], "quantity": line["quantity"],
                       "unitPricePaise": line["unit_price_paise"], "sku": None} for line in extracted["lines"]],
        }).model_dump(mode="json")
    except (KeyError, TypeError, ValidationError):
        raise HTTPException(502, "invalid_extraction") from None
    return product.create_invoice(workspace, source, payload, hashlib.sha256(synthetic_invoice_pdf()).hexdigest())


@app.get("/api/v1/invoices/{invoice_id}")
def get_invoice(invoice_id: UUID, session: Session) -> dict:
    return product.get_invoice(hash_token(session[0]), invoice_id)


@app.patch("/api/v1/invoices/{invoice_id}")
def edit_invoice(invoice_id: UUID, command: InvoiceEdit, workspace: WriteWorkspace) -> dict:
    return product.edit_invoice(workspace, invoice_id, command.expectedVersion,
                                command.model_dump(mode="json", exclude={"expectedVersion"}))


@app.post("/api/v1/invoices/{invoice_id}/confirm")
def confirm_invoice(invoice_id: UUID, command: InvoiceConfirmation, workspace: WriteWorkspace, key: OperationKey) -> dict:
    return product.confirm_invoice(workspace, invoice_id, command.expectedVersion, key)


@app.post("/api/v1/sales")
def post_sale(command: SaleCommand, workspace: WriteWorkspace, key: OperationKey) -> dict:
    return product.post_sale(workspace, [line.model_dump() for line in command.lines], key)


@app.post("/api/v1/purchase-plans")
def purchase_plan(command: PlanRequest, workspace: WriteWorkspace) -> dict:
    if not SOLVE_LOCK.acquire(blocking=False):
        raise HTTPException(429, "solver_busy", headers={"Retry-After": "3"})
    try:
        return product.plan(workspace, command.budgetPaise)
    finally:
        SOLVE_LOCK.release()
