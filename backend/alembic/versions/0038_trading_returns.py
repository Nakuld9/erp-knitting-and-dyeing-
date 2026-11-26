"""Trading-fabric purchase & sales returns (Stage 6E closure, additive).

Adds five tables for dedicated trading returns: ``trading_purchase_returns`` +
``trading_purchase_return_lines`` + ``trading_purchase_return_fifo_allocations`` and
``trading_sales_returns`` + ``trading_sales_return_lines``. Purely additive — no
existing table is changed, no backfill. Returns reverse stock through the existing FIFO
engine and post through the existing posting engine (fail-closed on missing mappings).

Revision ID: 0038_trading_returns
Revises: 0037_opening_cutover
Create Date: 2026-11-25
"""
import sqlalchemy as sa
from alembic import op

from app.core.types import Money, Quantity

revision = "0038_trading_returns"
down_revision = "0037_opening_cutover"
branch_labels = None
depends_on = None

_TABLES = ("trading_sales_return_lines", "trading_sales_returns",
           "trading_purchase_return_fifo_allocations", "trading_purchase_return_lines",
           "trading_purchase_returns")


def _has_table(bind, name):
    return sa.inspect(bind).has_table(name)


def _audit():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
    ]


def _header_audit():
    return [
        sa.Column("submitted_by", sa.Uuid(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", sa.Uuid(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reversed_by", sa.Uuid(), nullable=True),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.String(length=255), nullable=True),
    ]


def upgrade() -> None:
    bind = op.get_bind()

    if not _has_table(bind, "trading_purchase_returns"):
        op.create_table(
            "trading_purchase_returns",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("factory_id", sa.Uuid(), nullable=True),
            sa.Column("return_number", sa.String(length=40), nullable=False),
            sa.Column("grn_id", sa.Uuid(), nullable=False),
            sa.Column("supplier_id", sa.Uuid(), nullable=False),
            sa.Column("return_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(length=10), nullable=False, server_default="DRAFT"),
            sa.Column("reason", sa.String(length=255), nullable=True),
            sa.Column("posting_reference", sa.String(length=60), nullable=True),
            sa.Column("voucher_id", sa.Uuid(), nullable=True),
            sa.Column("taxable_value", Money(), nullable=True),
            sa.Column("cgst", Money(), nullable=True),
            sa.Column("sgst", Money(), nullable=True),
            sa.Column("igst", Money(), nullable=True),
            sa.Column("total_value", Money(), nullable=True),
            sa.Column("cost_reversed", Money(), nullable=True),
            *_header_audit(), *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["factory_id"], ["branches.id"]),
            sa.ForeignKeyConstraint(["grn_id"], ["trading_goods_receipt_notes.id"]),
            sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
            sa.UniqueConstraint("company_id", "return_number", name="uq_trading_pret_number"),
        )
        op.create_index("ix_tpret_company", "trading_purchase_returns", ["company_id"])
        op.create_index("ix_tpret_grn", "trading_purchase_returns", ["grn_id"])
        op.create_index("ix_tpret_status", "trading_purchase_returns", ["status"])
        op.create_index("ix_tpret_ref", "trading_purchase_returns", ["posting_reference"])

    if not _has_table(bind, "trading_purchase_return_lines"):
        op.create_table(
            "trading_purchase_return_lines",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("return_id", sa.Uuid(), nullable=False),
            sa.Column("line_no", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("trading_item_id", sa.Uuid(), nullable=False),
            sa.Column("grn_line_id", sa.Uuid(), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(), nullable=False),
            sa.Column("quantity", Quantity(), nullable=True),
            sa.Column("uom_id", sa.Uuid(), nullable=True),
            sa.Column("rate", Money(), nullable=True),
            sa.Column("reason_code", sa.String(length=12), nullable=False, server_default="OTHER"),
            sa.Column("tax_code_id", sa.Uuid(), nullable=True),
            sa.Column("taxable_value", Money(), nullable=True),
            sa.Column("cgst", Money(), nullable=True),
            sa.Column("sgst", Money(), nullable=True),
            sa.Column("igst", Money(), nullable=True),
            sa.Column("total_value", Money(), nullable=True),
            sa.Column("fifo_cost", Money(), nullable=True),
            sa.Column("remarks", sa.String(length=200), nullable=True),
            *_audit(),
            sa.ForeignKeyConstraint(["return_id"], ["trading_purchase_returns.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["trading_item_id"], ["trading_fabric_items.id"]),
            sa.ForeignKeyConstraint(["grn_line_id"], ["trading_goods_receipt_lines.id"]),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"]),
            sa.ForeignKeyConstraint(["uom_id"], ["units_of_measure.id"]),
            sa.ForeignKeyConstraint(["tax_code_id"], ["tax_codes.id"]),
        )
        op.create_index("ix_tpretline_return", "trading_purchase_return_lines", ["return_id"])
        op.create_index("ix_tpretline_grnline", "trading_purchase_return_lines", ["grn_line_id"])

    if not _has_table(bind, "trading_purchase_return_fifo_allocations"):
        op.create_table(
            "trading_purchase_return_fifo_allocations",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("return_id", sa.Uuid(), nullable=False),
            sa.Column("return_line_id", sa.Uuid(), nullable=False),
            sa.Column("stock_layer_id", sa.Uuid(), nullable=False),
            sa.Column("source_lot_id", sa.Uuid(), nullable=True),
            sa.Column("quantity_consumed", Quantity(), nullable=True),
            sa.Column("unit_cost", Money(), nullable=True),
            sa.Column("total_cost", Money(), nullable=True),
            *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["return_id"], ["trading_purchase_returns.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["return_line_id"], ["trading_purchase_return_lines.id"],
                                    ondelete="CASCADE"),
        )
        op.create_index("ix_tpretfifo_return", "trading_purchase_return_fifo_allocations", ["return_id"])

    if not _has_table(bind, "trading_sales_returns"):
        op.create_table(
            "trading_sales_returns",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("factory_id", sa.Uuid(), nullable=True),
            sa.Column("return_number", sa.String(length=40), nullable=False),
            sa.Column("dispatch_id", sa.Uuid(), nullable=False),
            sa.Column("customer_id", sa.Uuid(), nullable=False),
            sa.Column("return_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(length=10), nullable=False, server_default="DRAFT"),
            sa.Column("reason", sa.String(length=255), nullable=True),
            sa.Column("posting_reference", sa.String(length=60), nullable=True),
            sa.Column("voucher_id", sa.Uuid(), nullable=True),
            sa.Column("taxable_value", Money(), nullable=True),
            sa.Column("cgst", Money(), nullable=True),
            sa.Column("sgst", Money(), nullable=True),
            sa.Column("igst", Money(), nullable=True),
            sa.Column("total_value", Money(), nullable=True),
            sa.Column("cogs_reversed", Money(), nullable=True),
            sa.Column("restock_value", Money(), nullable=True),
            *_header_audit(), *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["factory_id"], ["branches.id"]),
            sa.ForeignKeyConstraint(["dispatch_id"], ["trading_dispatches.id"]),
            sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
            sa.UniqueConstraint("company_id", "return_number", name="uq_trading_sret_number"),
        )
        op.create_index("ix_tsret_company", "trading_sales_returns", ["company_id"])
        op.create_index("ix_tsret_dispatch", "trading_sales_returns", ["dispatch_id"])
        op.create_index("ix_tsret_status", "trading_sales_returns", ["status"])
        op.create_index("ix_tsret_ref", "trading_sales_returns", ["posting_reference"])

    if not _has_table(bind, "trading_sales_return_lines"):
        op.create_table(
            "trading_sales_return_lines",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("return_id", sa.Uuid(), nullable=False),
            sa.Column("line_no", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("trading_item_id", sa.Uuid(), nullable=False),
            sa.Column("dispatch_line_id", sa.Uuid(), nullable=False),
            sa.Column("warehouse_id", sa.Uuid(), nullable=False),
            sa.Column("quantity", Quantity(), nullable=True),
            sa.Column("uom_id", sa.Uuid(), nullable=True),
            sa.Column("unit_price", Money(), nullable=True),
            sa.Column("disposition", sa.String(length=10), nullable=False, server_default="RESTOCK"),
            sa.Column("restocked", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("restock_layer_id", sa.Uuid(), nullable=True),
            sa.Column("tax_code_id", sa.Uuid(), nullable=True),
            sa.Column("taxable_value", Money(), nullable=True),
            sa.Column("cgst", Money(), nullable=True),
            sa.Column("sgst", Money(), nullable=True),
            sa.Column("igst", Money(), nullable=True),
            sa.Column("total_value", Money(), nullable=True),
            sa.Column("fifo_unit_cost", Money(), nullable=True),
            sa.Column("cogs_reversed", Money(), nullable=True),
            sa.Column("remarks", sa.String(length=200), nullable=True),
            *_audit(),
            sa.ForeignKeyConstraint(["return_id"], ["trading_sales_returns.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["trading_item_id"], ["trading_fabric_items.id"]),
            sa.ForeignKeyConstraint(["dispatch_line_id"], ["trading_dispatch_lines.id"]),
            sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"]),
            sa.ForeignKeyConstraint(["uom_id"], ["units_of_measure.id"]),
            sa.ForeignKeyConstraint(["tax_code_id"], ["tax_codes.id"]),
        )
        op.create_index("ix_tsretline_return", "trading_sales_return_lines", ["return_id"])
        op.create_index("ix_tsretline_displine", "trading_sales_return_lines", ["dispatch_line_id"])


def downgrade() -> None:
    bind = op.get_bind()
    for tbl in _TABLES:
        if _has_table(bind, tbl):
            op.drop_table(tbl)
