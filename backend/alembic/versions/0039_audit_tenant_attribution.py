"""Add first-class company/factory attribution to the audit log (Stage 7C, additive).

Adds nullable ``company_id`` and ``factory_id`` columns plus indexes to ``audit_logs``.
Purely additive and reversible: existing rows are untouched (kept NULL — historical
attribution is never inferred; it remains available inside the ``detail`` JSON). No FK
is added, matching the audit log's control-plane, append-only design.

Revision ID: 0039_audit_tenant_attribution
Revises: 0038_trading_returns
Create Date: 2026-11-26
"""
import sqlalchemy as sa
from alembic import op

revision = "0039_audit_tenant_attribution"
down_revision = "0038_trading_returns"
branch_labels = None
depends_on = None


def _cols(bind, table):
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def _indexes(bind, table):
    return {i["name"] for i in sa.inspect(bind).get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("audit_logs"):
        return
    cols = _cols(bind, "audit_logs")
    if "company_id" not in cols:
        op.add_column("audit_logs", sa.Column("company_id", sa.Uuid(), nullable=True))
    if "factory_id" not in cols:
        op.add_column("audit_logs", sa.Column("factory_id", sa.Uuid(), nullable=True))
    idx = _indexes(bind, "audit_logs")
    if "ix_audit_logs_company_id" not in idx:
        op.create_index("ix_audit_logs_company_id", "audit_logs", ["company_id"])
    if "ix_audit_logs_factory_id" not in idx:
        op.create_index("ix_audit_logs_factory_id", "audit_logs", ["factory_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("audit_logs"):
        return
    idx = _indexes(bind, "audit_logs")
    if "ix_audit_logs_factory_id" in idx:
        op.drop_index("ix_audit_logs_factory_id", table_name="audit_logs")
    if "ix_audit_logs_company_id" in idx:
        op.drop_index("ix_audit_logs_company_id", table_name="audit_logs")
    cols = _cols(bind, "audit_logs")
    if "factory_id" in cols:
        op.drop_column("audit_logs", "factory_id")
    if "company_id" in cols:
        op.drop_column("audit_logs", "company_id")
