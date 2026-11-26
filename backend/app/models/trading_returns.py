"""Trading-fabric purchase & sales returns (Stage 6E closure, additive).

Dedicated return documents for trading fabric — distinct from cancellation. A return
is a first-class, auditable document with maker-checker approval that reverses stock
via the EXISTING FIFO engine and posts a balanced debit/credit-note voucher through the
EXISTING posting engine (fail-closed when the company's TRADING_*_RETURN GL mappings are
not configured). Trading fabric stays aggregate: no FabricRoll, YarnLot, ERP Roll ID,
lot/batch/genealogy or packing-list is ever created here.

Purchase return: goods go back to the supplier -> FIFO stock is consumed and a debit
note reduces payable + reverses input GST.
Sales return: customer returns goods -> each line's disposition decides restock
(stock received back at its defensible original dispatch cost, COGS reversed) vs
damaged/rejected (no restock); a credit note reverses receivable + output GST.
"""
from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.types import Money, Quantity
from app.models.base import AuditMixin, Base


class TradingReturnStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"      # stock reversed + debit/credit note posted (atomic)
    CANCELLED = "CANCELLED"    # only a DRAFT/SUBMITTED return may be cancelled
    REVERSED = "REVERSED"      # an APPROVED return undone via controlled reversal


class PurchaseReturnReason(str, enum.Enum):
    DAMAGED = "DAMAGED"
    REJECTED = "REJECTED"
    WRONG_ITEM = "WRONG_ITEM"
    EXCESS = "EXCESS"
    OTHER = "OTHER"


class SalesReturnDisposition(str, enum.Enum):
    RESTOCK = "RESTOCK"        # inspected OK -> back into available stock, COGS reversed
    DAMAGED = "DAMAGED"        # not restocked
    REJECTED = "REJECTED"      # not restocked


# ----------------------------- purchase return ------------------------------

class TradingPurchaseReturn(AuditMixin, Base):
    __tablename__ = "trading_purchase_returns"
    __table_args__ = (
        UniqueConstraint("company_id", "return_number", name="uq_trading_pret_number"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    factory_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("branches.id"), nullable=True, index=True)
    return_number: Mapped[str] = mapped_column(String(40), index=True)
    grn_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_goods_receipt_notes.id"), index=True)
    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("suppliers.id"), index=True)
    return_date: Mapped[date] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(10), default=TradingReturnStatus.DRAFT.value, index=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    posting_reference: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    voucher_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    taxable_value: Mapped[object] = mapped_column(Money, default=0)
    cgst: Mapped[object] = mapped_column(Money, default=0)
    sgst: Mapped[object] = mapped_column(Money, default=0)
    igst: Mapped[object] = mapped_column(Money, default=0)
    total_value: Mapped[object] = mapped_column(Money, default=0)
    cost_reversed: Mapped[object] = mapped_column(Money, default=0)   # FIFO cost removed
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lines: Mapped[list["TradingPurchaseReturnLine"]] = relationship(
        back_populates="ret", cascade="all, delete-orphan")


class TradingPurchaseReturnLine(AuditMixin, Base):
    __tablename__ = "trading_purchase_return_lines"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    return_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_purchase_returns.id", ondelete="CASCADE"), index=True)
    line_no: Mapped[int] = mapped_column(Integer, default=1)
    trading_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trading_fabric_items.id"), index=True)
    grn_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_goods_receipt_lines.id"), index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"), index=True)
    quantity: Mapped[object] = mapped_column(Quantity, default=0)
    uom_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units_of_measure.id"), nullable=True)
    rate: Mapped[object] = mapped_column(Money, default=0)
    reason_code: Mapped[str] = mapped_column(String(12), default=PurchaseReturnReason.OTHER.value)
    tax_code_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tax_codes.id"), nullable=True)
    taxable_value: Mapped[object] = mapped_column(Money, default=0)
    cgst: Mapped[object] = mapped_column(Money, default=0)
    sgst: Mapped[object] = mapped_column(Money, default=0)
    igst: Mapped[object] = mapped_column(Money, default=0)
    total_value: Mapped[object] = mapped_column(Money, default=0)
    fifo_cost: Mapped[object] = mapped_column(Money, default=0)   # FIFO cost removed (set at approval)
    remarks: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ret: Mapped[TradingPurchaseReturn] = relationship(back_populates="lines")


class TradingPurchaseReturnFifoAllocation(AuditMixin, Base):
    """Per-layer FIFO consumption evidence for an APPROVED purchase return (written
    once, never mutated): return -> line -> stock layer -> qty -> unit cost."""

    __tablename__ = "trading_purchase_return_fifo_allocations"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    return_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_purchase_returns.id", ondelete="CASCADE"), index=True)
    return_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_purchase_return_lines.id", ondelete="CASCADE"), index=True)
    stock_layer_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    source_lot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    quantity_consumed: Mapped[object] = mapped_column(Quantity, default=0)
    unit_cost: Mapped[object] = mapped_column(Money, default=0)
    total_cost: Mapped[object] = mapped_column(Money, default=0)


# ------------------------------- sales return -------------------------------

class TradingSalesReturn(AuditMixin, Base):
    __tablename__ = "trading_sales_returns"
    __table_args__ = (
        UniqueConstraint("company_id", "return_number", name="uq_trading_sret_number"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    factory_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("branches.id"), nullable=True, index=True)
    return_number: Mapped[str] = mapped_column(String(40), index=True)
    dispatch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trading_dispatches.id"), index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id"), index=True)
    return_date: Mapped[date] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(10), default=TradingReturnStatus.DRAFT.value, index=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    posting_reference: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    voucher_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    taxable_value: Mapped[object] = mapped_column(Money, default=0)
    cgst: Mapped[object] = mapped_column(Money, default=0)
    sgst: Mapped[object] = mapped_column(Money, default=0)
    igst: Mapped[object] = mapped_column(Money, default=0)
    total_value: Mapped[object] = mapped_column(Money, default=0)
    cogs_reversed: Mapped[object] = mapped_column(Money, default=0)
    restock_value: Mapped[object] = mapped_column(Money, default=0)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lines: Mapped[list["TradingSalesReturnLine"]] = relationship(
        back_populates="ret", cascade="all, delete-orphan")


class TradingSalesReturnLine(AuditMixin, Base):
    __tablename__ = "trading_sales_return_lines"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    return_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_sales_returns.id", ondelete="CASCADE"), index=True)
    line_no: Mapped[int] = mapped_column(Integer, default=1)
    trading_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("trading_fabric_items.id"), index=True)
    dispatch_line_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("trading_dispatch_lines.id"), index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("warehouses.id"), index=True)
    quantity: Mapped[object] = mapped_column(Quantity, default=0)
    uom_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("units_of_measure.id"), nullable=True)
    unit_price: Mapped[object] = mapped_column(Money, default=0)
    disposition: Mapped[str] = mapped_column(String(10), default=SalesReturnDisposition.RESTOCK.value)
    restocked: Mapped[bool] = mapped_column(default=False)
    restock_layer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    tax_code_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tax_codes.id"), nullable=True)
    taxable_value: Mapped[object] = mapped_column(Money, default=0)
    cgst: Mapped[object] = mapped_column(Money, default=0)
    sgst: Mapped[object] = mapped_column(Money, default=0)
    igst: Mapped[object] = mapped_column(Money, default=0)
    total_value: Mapped[object] = mapped_column(Money, default=0)
    fifo_unit_cost: Mapped[object] = mapped_column(Money, default=0)  # defensible original dispatch cost
    cogs_reversed: Mapped[object] = mapped_column(Money, default=0)
    remarks: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ret: Mapped[TradingSalesReturn] = relationship(back_populates="lines")
