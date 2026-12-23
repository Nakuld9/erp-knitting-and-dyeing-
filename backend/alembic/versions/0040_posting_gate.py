"""Company accounting posting gate (CFO control A-1, additive).

Adds ``accounting_posting_gates`` (one row per company; absence/``enabled=False`` = posting
disabled, the fail-closed default). Purely additive and reversible: no existing table, row,
mapping or balance is changed, and no company is enabled by this migration.

Revision ID: 0040_posting_gate
Revises: 0039_audit_tenant_attribution
Create Date: 2026-12-23
"""
import sqlalchemy as sa
from alembic import op

revision = "0040_posting_gate"
down_revision = "0039_audit_tenant_attribution"
branch_labels = None
depends_on = None


def _has_table(bind, name):
    return sa.inspect(bind).has_table(name)


def upgrade() -> None:
    bind = op.get_bind()
    if _has_table(bind, "accounting_posting_gates"):
        return
    op.create_table(
        "accounting_posting_gates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("enabled_by", sa.Uuid(), nullable=True),
        sa.Column("enabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disabled_by", sa.Uuid(), nullable=True),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.UniqueConstraint("company_id", name="uq_posting_gate_company"),
    )
    op.create_index("ix_accounting_posting_gates_company_id", "accounting_posting_gates", ["company_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if not _has_table(bind, "accounting_posting_gates"):
        return
    idx = {i["name"] for i in sa.inspect(bind).get_indexes("accounting_posting_gates")}
    if "ix_accounting_posting_gates_company_id" in idx:
        op.drop_index("ix_accounting_posting_gates_company_id", table_name="accounting_posting_gates")
    op.drop_table("accounting_posting_gates")
