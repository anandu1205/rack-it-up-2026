"""Connections and PostgreSQL operations used by the feasibility probe."""

import json
import os
from functools import lru_cache
from secrets import token_hex, token_urlsafe

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

SCHEMA = "kirana_feasibility"


def postgres_engine(env_name: str = "DATABASE_URL") -> Engine:
    connection_string = os.environ.get(env_name)
    if not connection_string:
        raise ValueError(f"{env_name} is not configured")
    try:
        url = make_url(connection_string)
    except (TypeError, ValueError, SQLAlchemyError):
        raise ValueError(f"{env_name} is not a valid PostgreSQL URL") from None
    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"} or not url.host:
        raise ValueError(f"{env_name} must be a network PostgreSQL URL")
    tls_root = os.environ.get("DATABASE_CA_FILE") or "system"
    return create_engine(
        url.set(drivername="postgresql+psycopg"),
        connect_args={"sslmode": "verify-full", "sslrootcert": tls_root, "connect_timeout": 4},
        pool_size=2,
        max_overflow=0,
        pool_timeout=4,
        pool_pre_ping=True,
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def runtime_engine() -> Engine:
    return postgres_engine()


def database_state() -> str:
    if not os.environ.get("DATABASE_URL"):
        return "unconfigured"
    try:
        with runtime_engine().connect() as connection:
            tables = ("sessions", "products", "sales_coverage", "invoices", "stock_movements", "operation_keys")
            migrated = all(connection.scalar(text("SELECT to_regclass(:name) IS NOT NULL"),
                                             {"name": f"{SCHEMA}.{table}"}) for table in tables)
            if migrated:
                for table in tables:
                    connection.execute(text(f"SELECT 1 FROM {SCHEMA}.{table} LIMIT 0"))
        return "ready" if migrated else "migration_required"
    except (ValueError, SQLAlchemyError):
        return "unavailable"


class SessionCapacityError(Exception):
    pass


def create_session(token_hash: str) -> dict:
    with runtime_engine().begin() as connection:
        # Serialize anonymous allocation so concurrent clients cannot overrun the probe cap.
        connection.execute(text("SELECT pg_advisory_xact_lock(445857741769)"))
        connection.execute(text("DELETE FROM kirana_feasibility.sessions WHERE expires_at <= now()"))
        count = connection.scalar(text("SELECT count(*) FROM kirana_feasibility.sessions"))
        if count >= 100:
            raise SessionCapacityError
        record = connection.execute(
            text("""INSERT INTO kirana_feasibility.sessions (token_hash, marker)
                    VALUES (:token_hash, :marker) RETURNING marker, check_count"""),
            {"token_hash": token_hash, "marker": token_urlsafe(12)},
        ).mappings().one()
        return dict(record)


def read_session(token_hash: str) -> dict | None:
    with runtime_engine().connect() as connection:
        record = connection.execute(
            text("""SELECT marker, check_count FROM kirana_feasibility.sessions
                    WHERE token_hash = :token_hash AND expires_at > now()"""),
            {"token_hash": token_hash},
        ).mappings().one_or_none()
    return dict(record) if record else None


def mark_session(token_hash: str) -> dict | None:
    with runtime_engine().begin() as connection:
        record = connection.execute(
            text("""UPDATE kirana_feasibility.sessions SET check_count = 1
                    WHERE token_hash = :token_hash AND expires_at > now()
                    RETURNING marker, check_count"""),
            {"token_hash": token_hash},
        ).mappings().one_or_none()
        return dict(record) if record else None


def transaction_probe() -> dict:
    engine = runtime_engine()
    committed, rolled_back = token_hex(16), token_hex(16)
    insert = text("INSERT INTO kirana_feasibility.probe_events (marker) VALUES (:marker)")
    exists = text("SELECT EXISTS (SELECT 1 FROM kirana_feasibility.probe_events WHERE marker = :marker)")
    delete = text("DELETE FROM kirana_feasibility.probe_events WHERE marker = :marker")
    with engine.begin() as connection:
        connection.execute(insert, {"marker": committed})
    try:
        with engine.connect() as connection:
            with connection.begin() as transaction:
                connection.execute(insert, {"marker": rolled_back})
                transaction.rollback()
        with engine.connect() as connection:
            return {
                "database": "postgresql",
                "tlsMode": "verify-full",
                "commitVisible": connection.scalar(exists, {"marker": committed}),
                "rollbackInvisible": not connection.scalar(exists, {"marker": rolled_back}),
            }
    finally:
        with engine.begin() as connection:
            connection.execute(delete, {"marker": committed})


if __name__ == "__main__":
    try:
        result = transaction_probe()
        print(json.dumps(result))
        raise SystemExit(0 if result["commitVisible"] and result["rollbackInvisible"] else 1)
    except (ValueError, SQLAlchemyError) as error:
        print(json.dumps({"ok": False, "errorType": type(error).__name__}))
        raise SystemExit(1) from None
