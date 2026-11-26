"""Trading-fabric purchase & sales return services (Stage 6E closure).

Dedicated return documents (distinct from cancellation). Each return has a maker-checker
lifecycle (DRAFT -> SUBMITTED -> APPROVED -> REVERSED) and, at approval, atomically
reverses stock through the EXISTING FIFO engine and posts ONE balanced debit/credit-note
voucher through the EXISTING posting engine — **fail-closed** when the company's
TRADING_*_RETURN GL mappings are not configured (the CA-approval gate). Over-returning is
blocked (cannot exceed the un-returned original quantity). Trading fabric stays aggregate:
no FabricRoll/YarnLot/Roll-ID/lot/genealogy is created.

Valuation is drift-free: the inventory GL effect always equals the FIFO cost moved, so the
inventory sub-ledger stays equal to the GL (consistent with the existing trading GRN/
dispatch invariant). The debit/credit-note taxable base is that same FIFO cost (purchase
return) or the original sale price (sales return credit note), and GST is computed from the
line's tax code at the counterparty's intra/inter-state status.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.types import MONEY_SCALE, QTY_SCALE, quantize
from app.models.core import Company
from app.models.masters import Customer, Supplier, TaxCode
from app.models.trading import (
    TradingDispatch, TradingDispatchLine, TradingDispatchStatus, TradingGRN, TradingGRNLine,
    TradingGRNStatus,
)
from app.models.trading_returns import (
    PurchaseReturnReason, SalesReturnDisposition, TradingPurchaseReturn,
    TradingPurchaseReturnFifoAllocation, TradingPurchaseReturnLine, TradingReturnStatus,
    TradingSalesReturn, TradingSalesReturnLine,
)
from app.models.inventory import ItemType
from app.services import inventory
from app.services.accounting import posting_engine as pe
from app.services.accounting.posting_engine import AccountNotPostableError, _get_postable_account
from app.services.accounting.posting_rules import resolve_account
from app.services.audit import record_audit
from app.services.tax import compute_gst, resolve_intra_state

MZERO = quantize(0, MONEY_SCALE)
QZERO = quantize(0, QTY_SCALE)
_OK_GRN = (TradingGRNStatus.APPROVED.value,)
# Required GL slots per return event (company must configure PostingRule rows; a missing
# or non-postable account fails closed -> HTTP 409, preserving the return document).
_PRET_SLOTS = ("payable", "inventory", "input_cgst", "input_sgst", "input_igst")
_SRET_SLOTS = ("receivable", "sales_return", "output_cgst", "output_sgst", "output_igst",
               "cogs", "inventory")


class TradingReturnError(ValueError):
    """An invalid trading-return request."""


class TradingReturnStateError(TradingReturnError):
    """Wrong state for the requested return action."""


class TradingReturnOverReturn(TradingReturnError):
    """The return quantity exceeds the eligible un-returned quantity."""


class TradingReturnPostingBlocked(TradingReturnError):
    """The company's return GL mappings are not configured (CA gate)."""


# ------------------------------- helpers ------------------------------------

def _money(v):
    return quantize(Decimal(str(v or 0)), MONEY_SCALE)


def _qty(v):
    return quantize(Decimal(str(v or 0)), QTY_SCALE)


def _now():
    return datetime.now(timezone.utc)


def _lock_row(db, model, obj_id):
    bind = db.get_bind()
    stmt = select(model).where(model.id == obj_id)
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.execute(stmt).scalars().first()


def _validate_mappings(db, company_id, event, slots) -> dict:
    resolved = {}
    for slot in slots:
        try:
            code = resolve_account(db, company_id, event, slot)
        except KeyError:
            raise TradingReturnPostingBlocked(
                f"{event} '{slot}' account mapping is not configured for this company")
        try:
            _get_postable_account(db, company_id, code)
        except AccountNotPostableError as exc:
            raise TradingReturnPostingBlocked(f"{event} '{slot}' account {code}: {exc}")
        resolved[slot] = code
    return resolved


def _intra(db, company_id, party) -> bool:
    company = db.get(Company, company_id)
    return resolve_intra_state(company.state_code if company else None,
                               party.state_code if party else None, context="trading return")


def _gst(tax_code, taxable, intra):
    g = compute_gst(tax_code, taxable, intra_state=intra)
    return _money(g["cgst"]), _money(g["sgst"]), _money(g["igst"])


# =============================== PURCHASE RETURN ============================

def _grn(db, company_id, grn_id) -> TradingGRN:
    g = db.get(TradingGRN, grn_id)
    if g is None or g.company_id != company_id:
        raise TradingReturnError("GRN not found in the active company")
    return g


def _eligible_purchase(db, grn_line_id, exclude_return_id=None) -> Decimal:
    gl = db.get(TradingGRNLine, grn_line_id)
    received = _qty(gl.qty_received) if gl else QZERO
    stmt = select(func.coalesce(func.sum(TradingPurchaseReturnLine.quantity), 0)).join(
        TradingPurchaseReturn, TradingPurchaseReturn.id == TradingPurchaseReturnLine.return_id).where(
        TradingPurchaseReturnLine.grn_line_id == grn_line_id,
        TradingPurchaseReturn.status == TradingReturnStatus.APPROVED.value)
    if exclude_return_id:
        stmt = stmt.where(TradingPurchaseReturn.id != exclude_return_id)
    returned = _qty(db.execute(stmt).scalar())
    return quantize(received - returned, QTY_SCALE)


def create_purchase_return(db: Session, company_id, *, return_number, grn_id, return_date,
                           lines, reason=None, factory_id=None, created_by=None) -> TradingPurchaseReturn:
    if not (return_number or "").strip():
        raise TradingReturnError("return_number is required")
    grn = _grn(db, company_id, grn_id)
    if grn.status not in _OK_GRN:
        raise TradingReturnStateError(f"purchase return requires an APPROVED GRN (is {grn.status})")
    if not lines:
        raise TradingReturnError("at least one return line is required")
    ret = TradingPurchaseReturn(
        company_id=company_id, factory_id=factory_id, return_number=return_number.strip(),
        grn_id=grn.id, supplier_id=grn.supplier_id, return_date=return_date,
        status=TradingReturnStatus.DRAFT.value, reason=reason, created_by=created_by, updated_by=created_by)
    db.add(ret)
    db.flush()
    tot_tax = tot_c = tot_s = tot_i = tot_val = MZERO
    intra = _intra(db, company_id, db.get(Supplier, grn.supplier_id))
    for n, ln in enumerate(lines, start=1):
        gl = db.get(TradingGRNLine, ln["grn_line_id"])
        if gl is None or gl.grn_id != grn.id:
            raise TradingReturnError("a return line does not belong to the referenced GRN")
        q = _qty(ln["quantity"])
        if q <= QZERO:
            raise TradingReturnError("return quantity must be positive")
        eligible = _eligible_purchase(db, gl.id)
        if q > eligible:
            raise TradingReturnOverReturn(
                f"return {q} exceeds eligible {eligible} for GRN line {gl.line_no}")
        rate = _money(gl.rate)
        taxable = quantize(q * rate, MONEY_SCALE)
        tc = db.get(TaxCode, gl.tax_code_id) if gl.tax_code_id else None
        c, s, i = _gst(tc, taxable, intra)
        total = quantize(taxable + c + s + i, MONEY_SCALE)
        reason_code = (ln.get("reason_code") or PurchaseReturnReason.OTHER.value)
        db.add(TradingPurchaseReturnLine(
            return_id=ret.id, line_no=n, trading_item_id=gl.trading_item_id, grn_line_id=gl.id,
            warehouse_id=gl.warehouse_id, quantity=q, uom_id=gl.uom_id, rate=rate,
            reason_code=reason_code, tax_code_id=gl.tax_code_id, taxable_value=taxable,
            cgst=c, sgst=s, igst=i, total_value=total, remarks=ln.get("remarks"),
            created_by=created_by, updated_by=created_by))
        tot_tax = quantize(tot_tax + taxable, MONEY_SCALE); tot_c = quantize(tot_c + c, MONEY_SCALE)
        tot_s = quantize(tot_s + s, MONEY_SCALE); tot_i = quantize(tot_i + i, MONEY_SCALE)
        tot_val = quantize(tot_val + total, MONEY_SCALE)
    ret.taxable_value, ret.cgst, ret.sgst, ret.igst, ret.total_value = tot_tax, tot_c, tot_s, tot_i, tot_val
    db.flush()
    record_audit(db, action="TRADING_PRET_CREATED", entity="trading_purchase_return",
                 entity_id=str(ret.id), actor_id=created_by,
                 detail={"company_id": str(company_id), "return_number": ret.return_number})
    return ret


def submit_purchase_return(db, company_id, return_id, *, submitted_by=None):
    ret = _get_pret(db, company_id, return_id)
    if ret.status != TradingReturnStatus.DRAFT.value:
        raise TradingReturnStateError(f"only a DRAFT return can be submitted (is {ret.status})")
    ret.status = TradingReturnStatus.SUBMITTED.value
    ret.submitted_by, ret.submitted_at = submitted_by, _now()
    db.flush()
    return ret


def approve_purchase_return(db, company_id, return_id, *, approved_by=None):
    ret = _get_pret(db, company_id, return_id)
    ref = ret.posting_reference or f"TPRET:{ret.return_number}"
    existing = pe.find_existing(db, company_id, ref)
    if ret.status == TradingReturnStatus.APPROVED.value:
        return ret   # idempotent
    if ret.status != TradingReturnStatus.SUBMITTED.value:
        raise TradingReturnStateError(f"only a SUBMITTED return can be approved (is {ret.status})")
    if ret.submitted_by is not None and approved_by is not None and approved_by == ret.submitted_by:
        raise TradingReturnStateError("maker-checker: approver must differ from the submitter")
    if existing is not None:
        raise TradingReturnStateError("a voucher already exists for this return; reconciliation required")
    accts = _validate_mappings(db, company_id, "TRADING_PURCHASE_RETURN", _PRET_SLOTS)  # fail-closed
    _lock_row(db, TradingPurchaseReturn, ret.id)

    total_fifo = tot_c = tot_s = tot_i = MZERO
    intra = _intra(db, company_id, db.get(Supplier, ret.supplier_id))
    for line in ret.lines:
        # re-check eligibility under lock
        if _qty(line.quantity) > _eligible_purchase(db, line.grn_line_id, exclude_return_id=ret.id):
            raise TradingReturnOverReturn(f"return line {line.line_no} now exceeds eligible quantity")
        res = inventory.consume(
            db, company_id=company_id, item_type=ItemType.TRADING_FABRIC, item_id=line.trading_item_id,
            qty=line.quantity, warehouse_id=line.warehouse_id, method="FIFO",
            event_type="PURCHASE_RETURN", source_module="trading_returns", source_id=str(ret.id),
            posting_reference=ref)
        line.fifo_cost = _money(res["total_cost"])
        tc = db.get(TaxCode, line.tax_code_id) if line.tax_code_id else None
        c, s, i = _gst(tc, line.fifo_cost, intra)   # GST on FIFO cost (drift-free, balanced)
        total_fifo = quantize(total_fifo + line.fifo_cost, MONEY_SCALE)
        tot_c = quantize(tot_c + c, MONEY_SCALE); tot_s = quantize(tot_s + s, MONEY_SCALE)
        tot_i = quantize(tot_i + i, MONEY_SCALE)
        for mv in res["movements"]:
            db.add(TradingPurchaseReturnFifoAllocation(
                company_id=company_id, return_id=ret.id, return_line_id=line.id,
                stock_layer_id=uuid.UUID(mv["layer_id"]),
                source_lot_id=uuid.UUID(mv["lot_id"]) if mv["lot_id"] else None,
                quantity_consumed=mv["qty"], unit_cost=mv["unit_cost"], total_cost=mv["total_cost"],
                created_by=approved_by))
    gst_total = quantize(tot_c + tot_s + tot_i, MONEY_SCALE)
    lines = [pe.PostingLine(accts["payable"], debit=quantize(total_fifo + gst_total, MONEY_SCALE),
                            narration="Supplier debit note (purchase return)"),
             pe.PostingLine(accts["inventory"], credit=total_fifo, narration="Trading inventory out")]
    for slot, amt in (("input_cgst", tot_c), ("input_sgst", tot_s), ("input_igst", tot_i)):
        if amt > MZERO:
            lines.append(pe.PostingLine(accts[slot], credit=amt, narration=f"Reverse {slot}"))
    voucher = pe.post_voucher(db, pe.PostingRequest(
        company_id=company_id, voucher_type_code="DN", voucher_date=ret.return_date,
        posting_reference=ref, narration=f"Trading purchase return {ret.return_number}",
        source_module="trading_returns", source_id=str(ret.id), created_by=approved_by,
        lines=lines))
    ret.status = TradingReturnStatus.APPROVED.value
    ret.approved_by, ret.approved_at = approved_by, _now()
    ret.posting_reference, ret.voucher_id = ref, voucher.id
    ret.cost_reversed = total_fifo
    ret.cgst, ret.sgst, ret.igst = tot_c, tot_s, tot_i
    db.flush()
    record_audit(db, action="TRADING_PRET_APPROVED", entity="trading_purchase_return",
                 entity_id=str(ret.id), actor_id=approved_by,
                 detail={"company_id": str(company_id), "voucher": voucher.number,
                         "cost_reversed": str(total_fifo)})
    return ret


def cancel_purchase_return(db, company_id, return_id, *, reason=None, cancelled_by=None):
    ret = _get_pret(db, company_id, return_id)
    if ret.status not in (TradingReturnStatus.DRAFT.value, TradingReturnStatus.SUBMITTED.value):
        raise TradingReturnStateError(f"only a DRAFT/SUBMITTED return can be cancelled (is {ret.status})")
    ret.status = TradingReturnStatus.CANCELLED.value
    ret.cancelled_by, ret.cancelled_at, ret.cancel_reason = cancelled_by, _now(), reason
    db.flush()
    return ret


def reverse_purchase_return(db, company_id, return_id, *, reason, reversed_by=None):
    ret = _get_pret(db, company_id, return_id)
    if ret.status != TradingReturnStatus.APPROVED.value:
        raise TradingReturnStateError(f"only an APPROVED return can be reversed (is {ret.status})")
    if not (reason or "").strip():
        raise TradingReturnError("a reason is required to reverse a return")
    if ret.voucher_id:
        pe.reverse_voucher(db, ret.voucher_id, reason=reason, created_by=reversed_by,
                           reversal_date=ret.return_date)
    # add the stock back at the exact FIFO cost that was removed (no duplicate layer logic)
    for line in ret.lines:
        if _money(line.fifo_cost) > MZERO:
            inventory.receive(
                db, company_id=company_id, item_type=ItemType.TRADING_FABRIC,
                item_id=line.trading_item_id, qty=line.quantity, unit_cost=0,
                value=line.fifo_cost, warehouse_id=line.warehouse_id, event_type="PURCHASE_RETURN_REVERSAL",
                source_module="trading_returns", source_id=str(ret.id),
                posting_reference=f"TPRETREV:{ret.return_number}")
    ret.status = TradingReturnStatus.REVERSED.value
    ret.reversed_by, ret.reversed_at, ret.cancel_reason = reversed_by, _now(), reason
    db.flush()
    record_audit(db, action="TRADING_PRET_REVERSED", entity="trading_purchase_return",
                 entity_id=str(ret.id), actor_id=reversed_by,
                 detail={"company_id": str(company_id), "reason": reason})
    return ret


def _get_pret(db, company_id, return_id) -> TradingPurchaseReturn:
    r = db.get(TradingPurchaseReturn, return_id)
    if r is None or r.company_id != company_id:
        raise TradingReturnError("purchase return not found")
    return r


# ================================ SALES RETURN =============================

def _dispatch(db, company_id, dispatch_id) -> TradingDispatch:
    d = db.get(TradingDispatch, dispatch_id)
    if d is None or d.company_id != company_id:
        raise TradingReturnError("dispatch not found in the active company")
    return d


def _eligible_sales(db, dispatch_line_id, exclude_return_id=None) -> Decimal:
    dl = db.get(TradingDispatchLine, dispatch_line_id)
    dispatched = _qty(dl.quantity) if dl else QZERO
    stmt = select(func.coalesce(func.sum(TradingSalesReturnLine.quantity), 0)).join(
        TradingSalesReturn, TradingSalesReturn.id == TradingSalesReturnLine.return_id).where(
        TradingSalesReturnLine.dispatch_line_id == dispatch_line_id,
        TradingSalesReturn.status == TradingReturnStatus.APPROVED.value)
    if exclude_return_id:
        stmt = stmt.where(TradingSalesReturn.id != exclude_return_id)
    returned = _qty(db.execute(stmt).scalar())
    return quantize(dispatched - returned, QTY_SCALE)


def create_sales_return(db: Session, company_id, *, return_number, dispatch_id, return_date,
                        lines, reason=None, factory_id=None, created_by=None) -> TradingSalesReturn:
    if not (return_number or "").strip():
        raise TradingReturnError("return_number is required")
    d = _dispatch(db, company_id, dispatch_id)
    if d.status != TradingDispatchStatus.APPROVED.value:
        raise TradingReturnStateError(f"sales return requires an APPROVED dispatch (is {d.status})")
    if not lines:
        raise TradingReturnError("at least one return line is required")
    ret = TradingSalesReturn(
        company_id=company_id, factory_id=factory_id, return_number=return_number.strip(),
        dispatch_id=d.id, customer_id=d.customer_id, return_date=return_date,
        status=TradingReturnStatus.DRAFT.value, reason=reason, created_by=created_by, updated_by=created_by)
    db.add(ret)
    db.flush()
    intra = _intra(db, company_id, db.get(Customer, d.customer_id))
    tot_tax = tot_c = tot_s = tot_i = tot_val = MZERO
    for n, ln in enumerate(lines, start=1):
        dl = db.get(TradingDispatchLine, ln["dispatch_line_id"])
        if dl is None or dl.dispatch_id != d.id:
            raise TradingReturnError("a return line does not belong to the referenced dispatch")
        q = _qty(ln["quantity"])
        if q <= QZERO:
            raise TradingReturnError("return quantity must be positive")
        eligible = _eligible_sales(db, dl.id)
        if q > eligible:
            raise TradingReturnOverReturn(
                f"return {q} exceeds eligible {eligible} for dispatch line {dl.line_no}")
        disposition = (ln.get("disposition") or SalesReturnDisposition.RESTOCK.value)
        unit_price = _money(ln.get("unit_price", 0))
        taxable = quantize(q * unit_price, MONEY_SCALE)
        tc_id = ln.get("tax_code_id")
        tc = db.get(TaxCode, tc_id) if tc_id else None
        c, s, i = _gst(tc, taxable, intra)
        total = quantize(taxable + c + s + i, MONEY_SCALE)
        # defensible original dispatch unit cost = this dispatch line's weighted FIFO cost
        disp_qty = _qty(dl.quantity)
        fifo_unit = quantize(_money(dl.cogs_value) / disp_qty, MONEY_SCALE) if disp_qty > QZERO else MZERO
        db.add(TradingSalesReturnLine(
            return_id=ret.id, line_no=n, trading_item_id=dl.trading_item_id, dispatch_line_id=dl.id,
            warehouse_id=dl.warehouse_id, quantity=q, uom_id=dl.uom_id, unit_price=unit_price,
            disposition=disposition, tax_code_id=tc_id, taxable_value=taxable, cgst=c, sgst=s, igst=i,
            total_value=total, fifo_unit_cost=fifo_unit, created_by=created_by, updated_by=created_by))
        tot_tax = quantize(tot_tax + taxable, MONEY_SCALE); tot_c = quantize(tot_c + c, MONEY_SCALE)
        tot_s = quantize(tot_s + s, MONEY_SCALE); tot_i = quantize(tot_i + i, MONEY_SCALE)
        tot_val = quantize(tot_val + total, MONEY_SCALE)
    ret.taxable_value, ret.cgst, ret.sgst, ret.igst, ret.total_value = tot_tax, tot_c, tot_s, tot_i, tot_val
    db.flush()
    record_audit(db, action="TRADING_SRET_CREATED", entity="trading_sales_return",
                 entity_id=str(ret.id), actor_id=created_by,
                 detail={"company_id": str(company_id), "return_number": ret.return_number})
    return ret


def submit_sales_return(db, company_id, return_id, *, submitted_by=None):
    ret = _get_sret(db, company_id, return_id)
    if ret.status != TradingReturnStatus.DRAFT.value:
        raise TradingReturnStateError(f"only a DRAFT return can be submitted (is {ret.status})")
    ret.status = TradingReturnStatus.SUBMITTED.value
    ret.submitted_by, ret.submitted_at = submitted_by, _now()
    db.flush()
    return ret


def approve_sales_return(db, company_id, return_id, *, approved_by=None):
    ret = _get_sret(db, company_id, return_id)
    ref = ret.posting_reference or f"TSRET:{ret.return_number}"
    existing = pe.find_existing(db, company_id, ref)
    if ret.status == TradingReturnStatus.APPROVED.value:
        return ret
    if ret.status != TradingReturnStatus.SUBMITTED.value:
        raise TradingReturnStateError(f"only a SUBMITTED return can be approved (is {ret.status})")
    if ret.submitted_by is not None and approved_by is not None and approved_by == ret.submitted_by:
        raise TradingReturnStateError("maker-checker: approver must differ from the submitter")
    if existing is not None:
        raise TradingReturnStateError("a voucher already exists for this return; reconciliation required")
    accts = _validate_mappings(db, company_id, "TRADING_SALES_RETURN", _SRET_SLOTS)  # fail-closed
    _lock_row(db, TradingSalesReturn, ret.id)

    restock_total = MZERO
    for line in ret.lines:
        if _qty(line.quantity) > _eligible_sales(db, line.dispatch_line_id, exclude_return_id=ret.id):
            raise TradingReturnOverReturn(f"return line {line.line_no} now exceeds eligible quantity")
        if line.disposition == SalesReturnDisposition.RESTOCK.value:
            value = quantize(_qty(line.quantity) * _money(line.fifo_unit_cost), MONEY_SCALE)
            layer = inventory.receive(
                db, company_id=company_id, item_type=ItemType.TRADING_FABRIC,
                item_id=line.trading_item_id, qty=line.quantity, unit_cost=0, value=value,
                warehouse_id=line.warehouse_id, event_type="SALES_RETURN",
                source_module="trading_returns", source_id=str(ret.id), posting_reference=ref)
            line.restocked = True
            line.restock_layer_id = layer.id
            line.cogs_reversed = value
            restock_total = quantize(restock_total + value, MONEY_SCALE)
        # DAMAGED/REJECTED: no restock, no COGS reversal (cost stays expensed).

    # Credit note: reverse revenue + output GST against receivable; reverse COGS for restock.
    taxable, c, s, i = _money(ret.taxable_value), _money(ret.cgst), _money(ret.sgst), _money(ret.igst)
    gst_total = quantize(c + s + i, MONEY_SCALE)
    lines = [pe.PostingLine(accts["sales_return"], debit=taxable, narration="Trading sales return"),
             pe.PostingLine(accts["receivable"], credit=quantize(taxable + gst_total, MONEY_SCALE),
                            narration="Customer credit note")]
    for slot, amt in (("output_cgst", c), ("output_sgst", s), ("output_igst", i)):
        if amt > MZERO:
            lines.append(pe.PostingLine(accts[slot], debit=amt, narration=f"Reverse {slot}"))
    if restock_total > MZERO:
        lines.append(pe.PostingLine(accts["inventory"], debit=restock_total, narration="Restock inventory"))
        lines.append(pe.PostingLine(accts["cogs"], credit=restock_total, narration="Reverse COGS"))
    voucher = pe.post_voucher(db, pe.PostingRequest(
        company_id=company_id, voucher_type_code="CN", voucher_date=ret.return_date,
        posting_reference=ref, narration=f"Trading sales return {ret.return_number}",
        source_module="trading_returns", source_id=str(ret.id), created_by=approved_by, lines=lines))
    ret.status = TradingReturnStatus.APPROVED.value
    ret.approved_by, ret.approved_at = approved_by, _now()
    ret.posting_reference, ret.voucher_id = ref, voucher.id
    ret.cogs_reversed = restock_total
    ret.restock_value = restock_total
    db.flush()
    record_audit(db, action="TRADING_SRET_APPROVED", entity="trading_sales_return",
                 entity_id=str(ret.id), actor_id=approved_by,
                 detail={"company_id": str(company_id), "voucher": voucher.number,
                         "restock_value": str(restock_total)})
    return ret


def cancel_sales_return(db, company_id, return_id, *, reason=None, cancelled_by=None):
    ret = _get_sret(db, company_id, return_id)
    if ret.status not in (TradingReturnStatus.DRAFT.value, TradingReturnStatus.SUBMITTED.value):
        raise TradingReturnStateError(f"only a DRAFT/SUBMITTED return can be cancelled (is {ret.status})")
    ret.status = TradingReturnStatus.CANCELLED.value
    ret.cancelled_by, ret.cancelled_at, ret.cancel_reason = cancelled_by, _now(), reason
    db.flush()
    return ret


def reverse_sales_return(db, company_id, return_id, *, reason, reversed_by=None):
    ret = _get_sret(db, company_id, return_id)
    if ret.status != TradingReturnStatus.APPROVED.value:
        raise TradingReturnStateError(f"only an APPROVED return can be reversed (is {ret.status})")
    if not (reason or "").strip():
        raise TradingReturnError("a reason is required to reverse a return")
    if ret.voucher_id:
        pe.reverse_voucher(db, ret.voucher_id, reason=reason, created_by=reversed_by,
                           reversal_date=ret.return_date)
    # remove the restocked quantity again (consume the restocked value) so stock is not duplicated
    for line in ret.lines:
        if line.restocked and _money(line.cogs_reversed) > MZERO:
            inventory.consume(
                db, company_id=company_id, item_type=ItemType.TRADING_FABRIC,
                item_id=line.trading_item_id, qty=line.quantity, warehouse_id=line.warehouse_id,
                method="FIFO", event_type="SALES_RETURN_REVERSAL", source_module="trading_returns",
                source_id=str(ret.id), posting_reference=f"TSRETREV:{ret.return_number}")
    ret.status = TradingReturnStatus.REVERSED.value
    ret.reversed_by, ret.reversed_at, ret.cancel_reason = reversed_by, _now(), reason
    db.flush()
    record_audit(db, action="TRADING_SRET_REVERSED", entity="trading_sales_return",
                 entity_id=str(ret.id), actor_id=reversed_by,
                 detail={"company_id": str(company_id), "reason": reason})
    return ret


def _get_sret(db, company_id, return_id) -> TradingSalesReturn:
    r = db.get(TradingSalesReturn, return_id)
    if r is None or r.company_id != company_id:
        raise TradingReturnError("sales return not found")
    return r


# ------------------------------- list helpers -------------------------------

def list_purchase_returns(db, company_id, *, status=None, grn_id=None, limit=100, offset=0):
    stmt = select(TradingPurchaseReturn).where(TradingPurchaseReturn.company_id == company_id)
    if status:
        stmt = stmt.where(TradingPurchaseReturn.status == status)
    if grn_id:
        stmt = stmt.where(TradingPurchaseReturn.grn_id == grn_id)
    return db.execute(stmt.order_by(TradingPurchaseReturn.return_date.desc())
                      .limit(max(1, min(limit, 500))).offset(max(0, offset))).scalars().all()


def list_sales_returns(db, company_id, *, status=None, dispatch_id=None, limit=100, offset=0):
    stmt = select(TradingSalesReturn).where(TradingSalesReturn.company_id == company_id)
    if status:
        stmt = stmt.where(TradingSalesReturn.status == status)
    if dispatch_id:
        stmt = stmt.where(TradingSalesReturn.dispatch_id == dispatch_id)
    return db.execute(stmt.order_by(TradingSalesReturn.return_date.desc())
                      .limit(max(1, min(limit, 500))).offset(max(0, offset))).scalars().all()
