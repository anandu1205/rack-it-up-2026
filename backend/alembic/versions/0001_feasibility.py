"""Feasibility session and transaction probes in a private schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001_feasibility"
down_revision = None
branch_labels = None
depends_on = None
SCHEMA = "kirana_feasibility"


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("marker", sa.String(32), nullable=False, unique=True),
        sa.Column("check_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "expires_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now() + interval '30 minutes'"),
        ),
        sa.CheckConstraint("check_count >= 0", name="ck_probe_nonnegative_check_count"),
        schema=SCHEMA,
    )
    op.create_index("ix_probe_sessions_expires_at", "sessions", ["expires_at"], schema=SCHEMA)
    op.create_table("probe_events", sa.Column("marker", sa.String(32), primary_key=True), schema=SCHEMA)


def downgrade() -> None:
    op.drop_table("probe_events", schema=SCHEMA)
    op.drop_table("sessions", schema=SCHEMA)
