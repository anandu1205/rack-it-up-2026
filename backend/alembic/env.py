"""Apply the feasibility migration deliberately using admin credentials."""

import sys
from os import environ

from alembic import context
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import SCHEMA, postgres_engine


def migrate() -> None:
    if context.is_offline_mode():
        raise ValueError("An authorized online migration connection is required")
    env_name = "MIGRATION_DATABASE_URL" if environ.get("MIGRATION_DATABASE_URL") else "DATABASE_URL"
    engine = postgres_engine(env_name)
    try:
        with engine.connect() as connection:
            # The schema must exist before Alembic can create its version table in it.
            connection.execute(text("CREATE SCHEMA IF NOT EXISTS kirana_feasibility"))
            connection.commit()
            context.configure(connection=connection, version_table_schema=SCHEMA)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


try:
    migrate()
except (ValueError, SQLAlchemyError) as error:
    print(f"Feasibility migration failed ({type(error).__name__}). Check admin URL, TLS and grants.", file=sys.stderr)
    raise SystemExit(1) from None
