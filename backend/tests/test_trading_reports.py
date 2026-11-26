"""Stage 6E — operational trading-fabric reports & registers.

Verifies the twelve registers reconcile to their underlying trading-native source
data (stock layers, PO/GRN, SO/dispatch, purchase/sales returns), that cancelled /
reversed documents remain distinguishable by status, that filters narrow results,
that Excel/PDF exports are produced, and that NO roll-level field ever appears
(trading fabric is aggregate).
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.services import inventory, trading
from app.services import trading_purchase as tp
from app.services import trading_sales as ts
from app.services import trading_dispatch as td
from app.services import trading_returns as tr
from app.services import trading_reports as rep
from app.models.inventory import ItemType

# reuse the returns-suite fixtures (same package)
from tests.test_trading_returns import (
    _trade_wh, _item, _approved_grn, _approved_dispatch, _bal,
    _configure_grn_accounts, _configure_delivery_accounts,
    _configure_pret_accounts, _configure_sret_accounts, OD,
)

D = Decimal
_ROLL_WORDS = ("roll", "lot", "genealogy", "batch", "packing")


def _all_report_keys():
    return sorted(rep.REPORTS)


def test_every_report_builds_and_exports(db, demo):
    cid = demo["company_id"]
    for key in _all_report_keys():
        r = rep.build(db, cid, key)
        assert set(r) == {"title", "columns", "rows"}
        assert rep.to_excel(r)[:2] == b"PK"
        assert rep.to_pdf(r)[:4] == b"%PDF"
    assert len(_all_report_keys()) >= 12


def test_no_roll_level_fields_in_any_report(db, demo):
    """Aggregate invariant: not a single register exposes a roll/lot/genealogy column."""
    cid = demo["company_id"]
    for key in _all_report_keys():
        r = rep.build(db, cid, key)
        for col in r["columns"]:
            assert not any(w in col.lower() for w in _ROLL_WORDS), f"{key}:{col}"


def test_stock_and_fifo_reconcile_to_inventory(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid)
    it = _item(db, cid, "TF-RPT1"); wh = _trade_wh(db, cid, "WH-RPT1")
    _approved_grn(db, cid, sup, it, wh, number="GRN-RPT1", qty="100", rate="120", tax_id=tax)
    _approved_dispatch(db, cid, cust, it, wh, so_no="SO-RPT1", dsp_no="DSP-RPT1", qty="60")
    db.commit()
    on_hand = _bal(db, cid, it.id)                       # 40 remaining
    assert on_hand == D("40.000000")

    stock = rep.build(db, cid, "stock")
    row = next(r for r in stock["rows"] if r["item"] == it.code)
    assert D(row["qty_on_hand"]) == on_hand
    assert D(row["stock_value"]) == D("4800.00")        # 40 @ 120

    fifo = rep.build(db, cid, "fifo_valuation")
    frows = [r for r in fifo["rows"] if r["item"] == it.code]
    assert sum(D(r["value_remaining"]) for r in frows) == D("4800.00")


def test_registers_list_documents_with_status(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid)
    _configure_pret_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-RPT2"); wh = _trade_wh(db, cid, "WH-RPT2")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-RPT2", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-RPT2", dsp_no="DSP-RPT2",
                           qty="60", so_qty="100")
    db.commit()   # 40 left on hand for the purchase return to consume

    # a purchase return (approved) and a sales return (approved then reversed)
    pr = tr.create_purchase_return(db, cid, return_number="PR-RPT", grn_id=g.id, return_date=OD,
                                   lines=[{"grn_line_id": g.lines[0].id, "quantity": "20"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, pr.id, submitted_by=pr.created_by)
    tr.approve_purchase_return(db, cid, pr.id, approved_by=uuid.uuid4()); db.commit()

    sr = tr.create_sales_return(db, cid, return_number="SR-RPT", dispatch_id=d.id, return_date=OD,
                                lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "30",
                                        "unit_price": "300", "disposition": "RESTOCK", "tax_code_id": tax}],
                                created_by=uuid.uuid4())
    tr.submit_sales_return(db, cid, sr.id, submitted_by=sr.created_by)
    tr.approve_sales_return(db, cid, sr.id, approved_by=uuid.uuid4())
    tr.reverse_sales_return(db, cid, sr.id, reason="inspection failed", reversed_by=uuid.uuid4())
    db.commit()

    grn_reg = rep.build(db, cid, "grn")
    assert any(r["grn_number"] == g.number and r["status"] == "APPROVED" for r in grn_reg["rows"])
    disp_reg = rep.build(db, cid, "dispatch")
    assert any(r["dispatch_number"] == d.dispatch_number for r in disp_reg["rows"])

    pret_reg = rep.build(db, cid, "purchase_return")
    prow = next(r for r in pret_reg["rows"] if r["return_number"] == "PR-RPT")
    assert prow["status"] == "APPROVED" and D(prow["cost_reversed"]) == D("2000.00")   # 20 @ 100

    sret_reg = rep.build(db, cid, "sales_return")
    srow = next(r for r in sret_reg["rows"] if r["return_number"] == "SR-RPT")
    assert srow["status"] == "REVERSED"      # reversed documents stay distinguishable


def test_report_filters_narrow_results(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-RPT3"); wh = _trade_wh(db, cid, "WH-RPT3")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-RPT3", qty="100", rate="100", tax_id=tax)
    db.commit()
    # one approved + one draft purchase return
    pr1 = tr.create_purchase_return(db, cid, return_number="PR-F1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "10"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, pr1.id, submitted_by=pr1.created_by)
    tr.approve_purchase_return(db, cid, pr1.id, approved_by=uuid.uuid4())
    tr.create_purchase_return(db, cid, return_number="PR-F2", grn_id=g.id, return_date=OD,
                              lines=[{"grn_line_id": g.lines[0].id, "quantity": "5"}], created_by=uuid.uuid4())
    db.commit()

    all_rows = rep.build(db, cid, "purchase_return")["rows"]
    assert {"PR-F1", "PR-F2"} <= {r["return_number"] for r in all_rows}
    approved = rep.build(db, cid, "purchase_return", status="APPROVED")["rows"]
    assert {r["return_number"] for r in approved} == {"PR-F1"}
    # supplier filter keeps our return; a random supplier yields none
    assert rep.build(db, cid, "purchase_return", supplier_id=sup)["rows"]
    assert rep.build(db, cid, "purchase_return", supplier_id=uuid.uuid4())["rows"] == []
    # date filter excluding the return date yields none
    future = OD + timedelta(days=5)
    assert rep.build(db, cid, "purchase_return", date_from=future)["rows"] == []


def test_outstanding_purchase_and_sales(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]
    it = _item(db, cid, "TF-RPT4"); wh = _trade_wh(db, cid, "WH-RPT4")
    # a PO with nothing received -> fully outstanding
    po = tp.create_trading_po(db, cid, supplier_id=sup, number="PO-RPT4", order_date=OD,
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_ordered": "100", "rate": "100"}])
    tp.approve_trading_po(db, cid, po.id); db.commit()
    op = rep.build(db, cid, "outstanding_purchase")["rows"]
    orow = next(r for r in op if r["item"] == it.code)
    assert D(orow["ordered"]) == D("100") and D(orow["outstanding"]) == D("100")

    # an approved SO, no dispatch -> fully outstanding on the sales side
    so = ts.create_trading_so(db, cid, customer_id=cust, order_number="SO-RPT4", order_date=OD,
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_ordered": "80", "rate": "300"}])
    ts.approve_trading_so(db, cid, so.id); db.commit()
    os_rows = rep.build(db, cid, "outstanding_sales")["rows"]
    srow = next(r for r in os_rows if r["item"] == it.code)
    assert D(srow["ordered"]) == D("80") and D(srow["outstanding"]) == D("80")


def test_stock_movement_register_shows_return_events(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-RPT5"); wh = _trade_wh(db, cid, "WH-RPT5")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-RPT5", qty="50", rate="100", tax_id=tax)
    db.commit()
    pr = tr.create_purchase_return(db, cid, return_number="PR-MV", grn_id=g.id, return_date=OD,
                                   lines=[{"grn_line_id": g.lines[0].id, "quantity": "50"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, pr.id, submitted_by=pr.created_by)
    tr.approve_purchase_return(db, cid, pr.id, approved_by=uuid.uuid4()); db.commit()
    moves = rep.build(db, cid, "stock_movement")["rows"]
    events = {m["event"] for m in moves if m["item"] == it.code}
    assert "GRN" in events and "PURCHASE_RETURN" in events
    # directions are opposite (receipt vs issue)
    dirs = {m["event"]: m["direction"] for m in moves if m["item"] == it.code}
    assert dirs["GRN"] != dirs["PURCHASE_RETURN"]


def test_company_scoping_excludes_other_companies(db, demo):
    cid = demo["company_id"]
    other = uuid.uuid4()
    # a fresh company id sees nothing in any register (no cross-company bleed)
    for key in _all_report_keys():
        assert rep.build(db, other, key)["rows"] == []
