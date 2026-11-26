"""Operational trading-fabric reports & registers (Stage 6E closure).

Twelve read-only registers built directly from the trading-native tables (SKU master,
PO, GRN, purchase returns, SO, dispatch, FIFO allocations, sales returns) plus the
aggregate trading stock layers/transactions. Trading fabric is aggregate: **no roll-
level fields** appear. Each returns a ``{title, columns, rows}`` structure rendered to
JSON / Excel / PDF via the shared exporters; cancelled/reversed documents are shown with
their status so they are distinguishable from valid ones. Reports reconcile to the
underlying transactions and never sum incompatible UOMs (quantities are per item+UOM).

Filters (all optional, company scoping is always enforced): ``factory_id``,
``warehouse_id``, ``date_from``/``date_to``, ``item_id``, ``supplier_id``,
``customer_id``, ``status``. Unknown/irrelevant filters for a given report are ignored.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.types import MONEY_SCALE, quantize
from app.models.inventory import InventoryTransaction, ItemType, StockLayer
from app.models.masters import Warehouse
from app.models.trading import (
    TradingDispatch, TradingFabricItem, TradingGRN,
    TradingPurchaseOrder, TradingPurchaseOrderLine, TradingSalesOrder, TradingSalesOrderLine,
)
from app.models.trading_returns import (
    TradingPurchaseReturn, TradingSalesReturn,
)
# Reuse the already-tested generic exporters.
from app.services.gst_portal.reports import to_excel, to_pdf  # noqa: F401

_TF = ItemType.TRADING_FABRIC.value


def _rep(title, columns, rows):
    return {"title": title, "columns": columns, "rows": rows}


def _items(db, cid):
    return {i.id: i for i in db.execute(select(TradingFabricItem).where(
        TradingFabricItem.company_id == cid)).scalars().all()}


def _factory_warehouses(db, cid, factory_id):
    """Warehouse ids whose branch == factory_id (for inventory-layer factory scoping)."""
    return {w.id for w in db.execute(select(Warehouse).where(
        Warehouse.company_id == cid, Warehouse.branch_id == factory_id)).scalars().all()}


def _item_code(items, iid):
    it = items.get(iid)
    return (it.code if it else None)


def _drange(conds, col, f):
    if f.get("date_from"):
        conds.append(col >= f["date_from"])
    if f.get("date_to"):
        conds.append(col <= f["date_to"])


# 1. Trading Fabric stock register (aggregate on-hand by item+warehouse)
def stock_register(db, cid, **f):
    items = _items(db, cid)
    conds = [StockLayer.company_id == cid, StockLayer.item_type == _TF,
             StockLayer.qty_remaining > 0]
    if f.get("item_id"):
        conds.append(StockLayer.item_id == f["item_id"])
    if f.get("warehouse_id"):
        conds.append(StockLayer.warehouse_id == f["warehouse_id"])
    if f.get("factory_id"):
        conds.append(StockLayer.warehouse_id.in_(_factory_warehouses(db, cid, f["factory_id"])))
    agg: dict = {}
    for l in db.execute(select(StockLayer).where(*conds)).scalars().all():
        key = (l.item_id, l.warehouse_id)
        a = agg.setdefault(key, {"qty": 0, "value": quantize(0, MONEY_SCALE)})
        a["qty"] += float(l.qty_remaining or 0)
        a["value"] = quantize(a["value"] + quantize(l.value_remaining or 0, MONEY_SCALE), MONEY_SCALE)
    rows = [{"item": _item_code(items, iid), "warehouse_id": str(wid) if wid else None,
             "qty_on_hand": str(v["qty"]), "stock_value": str(v["value"])}
            for (iid, wid), v in agg.items()]
    return _rep("Trading Fabric Stock Register", ["item", "warehouse_id", "qty_on_hand",
                "stock_value"], rows)


# 2. Purchase register (POs)
def purchase_register(db, cid, **f):
    conds = [TradingPurchaseOrder.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingPurchaseOrder.factory_id == f["factory_id"])
    if f.get("supplier_id"):
        conds.append(TradingPurchaseOrder.supplier_id == f["supplier_id"])
    if f.get("status"):
        conds.append(TradingPurchaseOrder.status == f["status"])
    _drange(conds, TradingPurchaseOrder.order_date, f)
    rows = []
    for po in db.execute(select(TradingPurchaseOrder).where(*conds)).scalars().all():
        rows.append({"po_number": po.number, "supplier_id": str(po.supplier_id),
                     "date": po.order_date.isoformat() if po.order_date else None, "status": po.status})
    return _rep("Trading Purchase Register", ["po_number", "supplier_id", "date", "status"], rows)


# 3. GRN register
def grn_register(db, cid, **f):
    conds = [TradingGRN.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingGRN.factory_id == f["factory_id"])
    if f.get("supplier_id"):
        conds.append(TradingGRN.supplier_id == f["supplier_id"])
    if f.get("status"):
        conds.append(TradingGRN.status == f["status"])
    _drange(conds, TradingGRN.grn_date, f)
    rows = []
    for g in db.execute(select(TradingGRN).where(*conds)).scalars().all():
        rows.append({"grn_number": g.number, "supplier_id": str(g.supplier_id),
                     "date": g.grn_date.isoformat() if g.grn_date else None, "status": g.status})
    return _rep("Trading GRN Register", ["grn_number", "supplier_id", "date", "status"], rows)


# 4. Purchase return register
def purchase_return_register(db, cid, **f):
    conds = [TradingPurchaseReturn.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingPurchaseReturn.factory_id == f["factory_id"])
    if f.get("supplier_id"):
        conds.append(TradingPurchaseReturn.supplier_id == f["supplier_id"])
    if f.get("status"):
        conds.append(TradingPurchaseReturn.status == f["status"])
    _drange(conds, TradingPurchaseReturn.return_date, f)
    rows = []
    for r in db.execute(select(TradingPurchaseReturn).where(*conds)).scalars().all():
        rows.append({"return_number": r.return_number, "grn_id": str(r.grn_id),
                     "supplier_id": str(r.supplier_id),
                     "date": r.return_date.isoformat() if r.return_date else None,
                     "status": r.status, "taxable": str(r.taxable_value),
                     "cost_reversed": str(r.cost_reversed), "total": str(r.total_value)})
    return _rep("Trading Purchase Return Register",
                ["return_number", "grn_id", "supplier_id", "date", "status", "taxable",
                 "cost_reversed", "total"], rows)


# 5. Sales order register
def sales_order_register(db, cid, **f):
    conds = [TradingSalesOrder.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingSalesOrder.factory_id == f["factory_id"])
    if f.get("customer_id"):
        conds.append(TradingSalesOrder.customer_id == f["customer_id"])
    if f.get("status"):
        conds.append(TradingSalesOrder.status == f["status"])
    _drange(conds, TradingSalesOrder.order_date, f)
    rows = []
    for so in db.execute(select(TradingSalesOrder).where(*conds)).scalars().all():
        rows.append({"so_number": so.order_number, "customer_id": str(so.customer_id),
                     "date": so.order_date.isoformat() if so.order_date else None, "status": so.status})
    return _rep("Trading Sales Order Register", ["so_number", "customer_id", "date", "status"], rows)


# 6. Dispatch register
def dispatch_register(db, cid, **f):
    conds = [TradingDispatch.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingDispatch.factory_id == f["factory_id"])
    if f.get("customer_id"):
        conds.append(TradingDispatch.customer_id == f["customer_id"])
    if f.get("status"):
        conds.append(TradingDispatch.status == f["status"])
    _drange(conds, TradingDispatch.dispatch_date, f)
    rows = []
    for d in db.execute(select(TradingDispatch).where(*conds)).scalars().all():
        rows.append({"dispatch_number": d.dispatch_number, "customer_id": str(d.customer_id),
                     "date": d.dispatch_date.isoformat() if d.dispatch_date else None,
                     "status": d.status, "cogs": str(d.cogs_value) if d.cogs_value is not None else None})
    return _rep("Trading Dispatch Register", ["dispatch_number", "customer_id", "date", "status",
                "cogs"], rows)


# 7. Sales invoice register (trading dispatch -> invoice billed quantities)
def sales_invoice_register(db, cid, **f):
    from app.models.trading import TradingDispatchInvoiceAllocation, TradingAllocationStatus
    conds = [TradingDispatchInvoiceAllocation.company_id == cid,
             TradingDispatchInvoiceAllocation.status == TradingAllocationStatus.ACTIVE.value]
    rows = []
    for a in db.execute(select(TradingDispatchInvoiceAllocation).where(*conds)).scalars().all():
        rows.append({"invoice_id": str(a.invoice_id), "dispatch_id": str(a.dispatch_id),
                     "dispatch_line_id": str(a.dispatch_line_id),
                     "qty_billed": str(a.quantity_allocated)})
    return _rep("Trading Sales Invoice Register (billed quantities)",
                ["invoice_id", "dispatch_id", "dispatch_line_id", "qty_billed"], rows)


# 8. Sales return register
def sales_return_register(db, cid, **f):
    conds = [TradingSalesReturn.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingSalesReturn.factory_id == f["factory_id"])
    if f.get("customer_id"):
        conds.append(TradingSalesReturn.customer_id == f["customer_id"])
    if f.get("status"):
        conds.append(TradingSalesReturn.status == f["status"])
    _drange(conds, TradingSalesReturn.return_date, f)
    rows = []
    for r in db.execute(select(TradingSalesReturn).where(*conds)).scalars().all():
        rows.append({"return_number": r.return_number, "dispatch_id": str(r.dispatch_id),
                     "customer_id": str(r.customer_id),
                     "date": r.return_date.isoformat() if r.return_date else None,
                     "status": r.status, "taxable": str(r.taxable_value),
                     "restock_value": str(r.restock_value), "total": str(r.total_value)})
    return _rep("Trading Sales Return Register",
                ["return_number", "dispatch_id", "customer_id", "date", "status", "taxable",
                 "restock_value", "total"], rows)


# 9. Stock movement register (trading inventory transactions)
def stock_movement_register(db, cid, **f):
    items = _items(db, cid)
    conds = [InventoryTransaction.company_id == cid, InventoryTransaction.item_type == _TF]
    if f.get("item_id"):
        conds.append(InventoryTransaction.item_id == f["item_id"])
    if f.get("warehouse_id"):
        conds.append(InventoryTransaction.warehouse_id == f["warehouse_id"])
    if f.get("factory_id"):
        conds.append(InventoryTransaction.warehouse_id.in_(_factory_warehouses(db, cid, f["factory_id"])))
    _drange(conds, InventoryTransaction.moved_at, f)
    rows = []
    for t in db.execute(select(InventoryTransaction).where(*conds)
            .order_by(InventoryTransaction.created_at)).scalars().all():
        rows.append({"item": _item_code(items, t.item_id), "direction": t.direction,
                     "event": t.event_type, "qty": str(t.qty), "unit_cost": str(t.unit_cost),
                     "total_cost": str(t.total_cost), "warehouse_id": str(t.warehouse_id) if t.warehouse_id else None,
                     "source": f"{t.source_module}:{t.source_id}"})
    return _rep("Trading Stock Movement Register",
                ["item", "direction", "event", "qty", "unit_cost", "total_cost", "warehouse_id",
                 "source"], rows)


# 10. FIFO stock valuation report (per remaining layer)
def fifo_valuation(db, cid, **f):
    items = _items(db, cid)
    conds = [StockLayer.company_id == cid, StockLayer.item_type == _TF,
             StockLayer.qty_remaining > 0]
    if f.get("item_id"):
        conds.append(StockLayer.item_id == f["item_id"])
    if f.get("warehouse_id"):
        conds.append(StockLayer.warehouse_id == f["warehouse_id"])
    if f.get("factory_id"):
        conds.append(StockLayer.warehouse_id.in_(_factory_warehouses(db, cid, f["factory_id"])))
    rows = []
    for l in db.execute(select(StockLayer).where(*conds)
            .order_by(StockLayer.received_at)).scalars().all():
        rows.append({"item": _item_code(items, l.item_id), "warehouse_id": str(l.warehouse_id) if l.warehouse_id else None,
                     "received_at": l.received_at.isoformat() if l.received_at else None,
                     "qty_remaining": str(l.qty_remaining), "unit_cost": str(l.unit_cost),
                     "value_remaining": str(l.value_remaining)})
    return _rep("Trading FIFO Stock Valuation", ["item", "warehouse_id", "received_at",
                "qty_remaining", "unit_cost", "value_remaining"], rows)


# 11. Outstanding purchase/receipt quantities (PO ordered vs received)
def outstanding_purchase(db, cid, **f):
    items = _items(db, cid)
    conds = [TradingPurchaseOrder.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingPurchaseOrder.factory_id == f["factory_id"])
    if f.get("supplier_id"):
        conds.append(TradingPurchaseOrder.supplier_id == f["supplier_id"])
    if f.get("item_id"):
        conds.append(TradingPurchaseOrderLine.trading_item_id == f["item_id"])
    rows = []
    for pl in db.execute(select(TradingPurchaseOrderLine).join(
            TradingPurchaseOrder, TradingPurchaseOrder.id == TradingPurchaseOrderLine.order_id).where(
            *conds)).scalars().all():
        ordered = float(pl.qty_ordered or 0)
        received = float(pl.qty_received or 0)
        cancelled = float(getattr(pl, "qty_cancelled", 0) or 0)
        outstanding = ordered - received - cancelled
        if outstanding > 0:
            rows.append({"po_line": str(pl.id), "item": _item_code(items, pl.trading_item_id),
                         "ordered": str(ordered), "received": str(received),
                         "cancelled": str(cancelled), "outstanding": str(outstanding)})
    return _rep("Trading Outstanding Purchase (PO vs Received)",
                ["po_line", "item", "ordered", "received", "cancelled", "outstanding"], rows)


# 12. Outstanding sales/dispatch quantities (SO ordered vs dispatched)
def outstanding_sales(db, cid, **f):
    items = _items(db, cid)
    conds = [TradingSalesOrder.company_id == cid]
    if f.get("factory_id"):
        conds.append(TradingSalesOrder.factory_id == f["factory_id"])
    if f.get("customer_id"):
        conds.append(TradingSalesOrder.customer_id == f["customer_id"])
    if f.get("item_id"):
        conds.append(TradingSalesOrderLine.trading_item_id == f["item_id"])
    rows = []
    for sl in db.execute(select(TradingSalesOrderLine).join(
            TradingSalesOrder, TradingSalesOrder.id == TradingSalesOrderLine.order_id).where(
            *conds)).scalars().all():
        ordered = float(sl.qty_ordered or 0)
        dispatched = float(getattr(sl, "qty_dispatched", 0) or 0)
        cancelled = float(getattr(sl, "qty_cancelled", 0) or 0)
        outstanding = ordered - dispatched - cancelled
        if outstanding > 0:
            rows.append({"so_line": str(sl.id), "item": _item_code(items, sl.trading_item_id),
                         "ordered": str(ordered), "dispatched": str(dispatched),
                         "cancelled": str(cancelled), "outstanding": str(outstanding)})
    return _rep("Trading Outstanding Sales (SO vs Dispatched)",
                ["so_line", "item", "ordered", "dispatched", "cancelled", "outstanding"], rows)


REPORTS = {
    "stock": stock_register, "purchase": purchase_register, "grn": grn_register,
    "purchase_return": purchase_return_register, "sales_order": sales_order_register,
    "dispatch": dispatch_register, "sales_invoice": sales_invoice_register,
    "sales_return": sales_return_register, "stock_movement": stock_movement_register,
    "fifo_valuation": fifo_valuation, "outstanding_purchase": outstanding_purchase,
    "outstanding_sales": outstanding_sales,
}


class TradingReportError(ValueError):
    pass


def build(db: Session, company_id: uuid.UUID, report_key: str, **filters) -> dict:
    fn = REPORTS.get(report_key)
    if fn is None:
        raise TradingReportError(f"unknown report '{report_key}'; available: {sorted(REPORTS)}")
    # Drop None-valued filters so report functions see only active ones.
    active = {k: v for k, v in filters.items() if v is not None}
    return fn(db, company_id, **active)
