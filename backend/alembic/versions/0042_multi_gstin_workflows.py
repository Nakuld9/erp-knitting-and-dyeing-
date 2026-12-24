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
    sqlite = bind.dialect.name == "sqlite"
    for table, (gstin_col, state_col) in _TABLES.items():
        if sqlite:
            # SQLite cannot DROP COLUMN in place; batch_alter_table rebuilds the table. SQLite did
            # not create a named FK on upgrade, so there is none to drop.
            cols = _cols(bind, table)
            idx = {i["name"] for i in sa.inspect(bind).get_indexes(table)}
            with op.batch_alter_table(table) as batch:
                if f"ix_{table}_gst_registration_id" in idx:
                    batch.drop_index(f"ix_{table}_gst_registration_id")
                if state_col in cols:
                    batch.drop_column(state_col)
                if gstin_col in cols:
                    batch.drop_column(gstin_col)
                if "gst_registration_id" in cols:
                    batch.drop_column("gst_registration_id")
        else:
            # PostgreSQL (and other ALTER-capable dialects): drop directly with IF EXISTS so the
            # downgrade is idempotent. (batch_alter_table defers ops to context exit, which defeats
            # try/except guards — hence the explicit IF EXISTS here.)
            op.execute(f'ALTER TABLE {table} DROP CONSTRAINT IF EXISTS fk_{table}_gst_registration')
            op.execute(f'DROP INDEX IF EXISTS ix_{table}_gst_registration_id')
            op.execute(f'ALTER TABLE {table} DROP COLUMN IF EXISTS {state_col}')
            op.execute(f'ALTER TABLE {table} DROP COLUMN IF EXISTS {gstin_col}')
            op.execute(f'ALTER TABLE {table} DROP COLUMN IF EXISTS gst_registration_id')
