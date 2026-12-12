"""Add session-scoped MVP persistence."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002_kirana_mvp"
down_revision = "0001_feasibility"
branch_labels = None
depends_on = None
SCHEMA = "kirana_feasibility"


def scope_column() -> sa.Column:
    return sa.Column(
        "workspace", sa.String(64),
        sa.ForeignKey(f"{SCHEMA}.sessions.token_hash", ondelete="CASCADE"), nullable=False,
    )


def product_fk() -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["workspace", "sku"], [f"{SCHEMA}.products.workspace", f"{SCHEMA}.products.sku"], ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "products", scope_column(),
        sa.Column("sku", sa.String(48), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("pack_units", sa.Integer(), nullable=False),
        sa.Column("pack_cost_paise", sa.Integer(), nullable=False),
        sa.Column("selling_price_paise", sa.Integer(), nullable=False),
        sa.Column("supplier_cap", sa.Integer(), nullable=False),
        sa.Column("on_hand", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("workspace", "sku"),
        sa.CheckConstraint("pack_units > 0 AND pack_cost_paise > 0 AND selling_price_paise > 0 AND supplier_cap >= 0 AND on_hand >= 0"),
        schema=SCHEMA,
    )
    op.create_table(
        "sales_coverage", scope_column(),
        sa.Column("sku", sa.String(48), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("stockout", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("workspace", "sku", "day"), product_fk(), schema=SCHEMA,
    )
    op.create_table(
        "invoices", scope_column(),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("source_labels", JSONB(), nullable=False),
        sa.Column("business_key", sa.String(64), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("workspace", "id"),
        sa.CheckConstraint("version >= 1 AND status IN ('draft', 'confirmed')"), schema=SCHEMA,
    )
    for key in ("business_key", "source_fingerprint"):
        op.create_index(f"uq_confirmed_invoice_{key}", "invoices", ["workspace", key], unique=True,
                        postgresql_where=sa.text("status = 'confirmed'"), schema=SCHEMA)
    op.create_table(
        "stock_movements", scope_column(),
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("sku", sa.String(48), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("reference_id", sa.Uuid()),
        product_fk(),
        sa.CheckConstraint("(kind = 'sale' AND units < 0) OR (kind IN ('receipt', 'opening') AND units > 0)"),
        schema=SCHEMA,
    )
    op.create_index("ix_mvp_workspace_movements", "stock_movements", ["workspace", "occurred_at"], schema=SCHEMA)
    op.create_table(
        "operation_keys", scope_column(),
        sa.Column("operation", sa.String(16), nullable=False),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("result", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("workspace", "operation", "key"), schema=SCHEMA,
    )


def downgrade() -> None:
    for name in ("operation_keys", "stock_movements", "invoices", "sales_coverage", "products"):
        op.drop_table(name, schema=SCHEMA)
