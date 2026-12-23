"""Stage 10 multi-GSTIN (additive): registration effective dates + sales-invoice GSTIN selection.

Adds:
  * gst_registrations.effective_from, effective_to (nullable Date) — effective-date window.
  * sales_invoices.gst_registration_id (nullable FK), seller_gstin, seller_state_code (snapshot).

Purely additive and reversible: no existing column, row, mapping, balance or posting changed; no
company enabled; no GST rate/policy touched. The one-active-GSTIN restriction was an API rule, not a
schema constraint, so lifting it needs no migration.

Revision ID: 0041_multi_gstin
Revises: 0040_posting_gate
Create Date: 2026-12-23
"""
import sqlalchemy as sa
from alembic import op

revision = "0041_multi_gstin"
down_revision = "0040_posting_gate"
branch_labels = None
depends_on = None


def _cols(bind, table):
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    comp = _cols(bind, "companies")
    if "allow_multiple_gstin" not in comp:
        op.add_column("companies", sa.Column("allow_multiple_gstin", sa.Boolean(),
                      nullable=False, server_default=sa.false()))
    greg = _cols(bind, "gst_registrations")
    if "effective_from" not in greg:
        op.add_column("gst_registrations", sa.Column("effective_from", sa.Date(), nullable=True))
    if "effective_to" not in greg:
        op.add_column("gst_registrations", sa.Column("effective_to", sa.Date(), nullable=True))

    si = _cols(bind, "sales_invoices")
    if "gst_registration_id" not in si:
        op.add_column("sales_invoices",
                      sa.Column("gst_registration_id", sa.Uuid(), nullable=True))
        op.create_index("ix_sales_invoices_gst_registration_id", "sales_invoices",
                        ["gst_registration_id"])
        # Named FK only where the dialect supports ALTER (skipped on SQLite).
        if bind.dialect.name != "sqlite":
            op.create_foreign_key("fk_sales_invoices_gst_registration", "sales_invoices",
                                  "gst_registrations", ["gst_registration_id"], ["id"])
    if "seller_gstin" not in si:
        op.add_column("sales_invoices", sa.Column("seller_gstin", sa.String(length=15), nullable=True))
    if "seller_state_code" not in si:
        op.add_column("sales_invoices", sa.Column("seller_state_code", sa.String(length=2), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    si = _cols(bind, "sales_invoices")
    idx = {i["name"] for i in sa.inspect(bind).get_indexes("sales_invoices")}
    # Use batch_alter_table so SQLite rebuilds the table cleanly (it cannot DROP
    # COLUMN in place, and a dropped indexed/FK column otherwise breaks the rebuild).
    with op.batch_alter_table("sales_invoices") as batch:
        if "ix_sales_invoices_gst_registration_id" in idx:
            batch.drop_index("ix_sales_invoices_gst_registration_id")
        if bind.dialect.name != "sqlite":
            try:
                batch.drop_constraint("fk_sales_invoices_gst_registration", type_="foreignkey")
            except Exception:
                pass
        if "seller_state_code" in si:
            batch.drop_column("seller_state_code")
        if "seller_gstin" in si:
            batch.drop_column("seller_gstin")
        if "gst_registration_id" in si:
            batch.drop_column("gst_registration_id")

    greg = _cols(bind, "gst_registrations")
    with op.batch_alter_table("gst_registrations") as batch:
        if "effective_to" in greg:
            batch.drop_column("effective_to")
        if "effective_from" in greg:
            batch.drop_column("effective_from")

    comp = _cols(bind, "companies")
    if "allow_multiple_gstin" in comp:
        with op.batch_alter_table("companies") as batch:
            batch.drop_column("allow_multiple_gstin")
