"""Stage 14 multi-GSTIN workflow completion (additive): GSTIN selection + immutable snapshots on
purchase GRN, trading GRN, credit notes and debit notes.

Adds, all nullable (legacy rows unaffected; fall back to company.state_code):
  * goods_receipt_notes : gst_registration_id (FK), recipient_gstin, recipient_state_code
  * trading_grns        : gst_registration_id (FK), recipient_gstin, recipient_state_code
  * credit_notes        : gst_registration_id (FK), seller_gstin, seller_state_code
  * debit_notes         : gst_registration_id (FK), recipient_gstin, recipient_state_code

Trading sales and direct yarn sales reuse the Stage-10 sales_invoices snapshot columns, so they need
no new columns. Purely additive and reversible; no existing column, mapping, balance or posting
changed; no GST rate/policy touched.

Revision ID: 0042_multi_gstin_workflows
Revises: 0041_multi_gstin
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0042_multi_gstin_workflows"
down_revision = "0041_multi_gstin"
branch_labels = None
depends_on = None

# table -> (own-party gstin column, state column)
_TABLES = {
    "goods_receipt_notes": ("recipient_gstin", "recipient_state_code"),
    "trading_goods_receipt_notes": ("recipient_gstin", "recipient_state_code"),
    "credit_notes": ("seller_gstin", "seller_state_code"),
    "debit_notes": ("recipient_gstin", "recipient_state_code"),
}


def _cols(bind, table):
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    for table, (gstin_col, state_col) in _TABLES.items():
        cols = _cols(bind, table)
        if "gst_registration_id" not in cols:
            op.add_column(table, sa.Column("gst_registration_id", sa.Uuid(), nullable=True))
            op.create_index(f"ix_{table}_gst_registration_id", table, ["gst_registration_id"])
            if bind.dialect.name != "sqlite":
                op.create_foreign_key(f"fk_{table}_gst_registration", table,
                                      "gst_registrations", ["gst_registration_id"], ["id"])
        if gstin_col not in cols:
            op.add_column(table, sa.Column(gstin_col, sa.String(length=15), nullable=True))
        if state_col not in cols:
            op.add_column(table, sa.Column(state_col, sa.String(length=2), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    for table, (gstin_col, state_col) in _TABLES.items():
        cols = _cols(bind, table)
        idx = {i["name"] for i in sa.inspect(bind).get_indexes(table)}
        with op.batch_alter_table(table) as batch:
            if f"ix_{table}_gst_registration_id" in idx:
                batch.drop_index(f"ix_{table}_gst_registration_id")
            if bind.dialect.name != "sqlite":
                try:
                    batch.drop_constraint(f"fk_{table}_gst_registration", type_="foreignkey")
                except Exception:
                    pass
            if state_col in cols:
                batch.drop_column(state_col)
            if gstin_col in cols:
                batch.drop_column(gstin_col)
            if "gst_registration_id" in cols:
                batch.drop_column("gst_registration_id")
