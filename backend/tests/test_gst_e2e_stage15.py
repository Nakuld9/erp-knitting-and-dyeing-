"""Stage 15 Part B — end-to-end GST workflow tests: trading sales and direct yarn sales full chain
(create → select GSTIN → post → immutable snapshot), recipient-GSTIN-wise purchase register, and
registration validation (inactive / expired / wrong-company / wrong-state) on these paths.

Tax fixtures are DEVELOPMENT ASSUMPTIONS (illustrative states/rates), not approved statutory policy.
Posting uses the suite-wide gate auto-enable (test scaffolding only); no real company enabled.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.models.accounting import AccountType, ChartOfAccount, PostingRule
from app.models.commercial import DocStatus, GoodsReceiptNote, GRNLine, SalesInvoice
from app.models.core import Company
from app.models.hybrid import WarehouseCategory
from app.models.inventory import ItemType
from app.models.masters import Customer, TaxCode, Warehouse
from app.models.tenancy import GSTRegistration
from app.services import trading as trading
from app.services import trading_dispatch as td, trading_invoice as ti, trading_sales as ts
from app.services import yarn_sales_order as ysvc, yarn_sales_dispatch as ydsp, yarn_sales_invoice as yinv
from app.services import gst_registration as gstreg
from app.services.accounting import gst as gstrep
from app.services.procurement import post_chemical_grn
from app.services.inventory import service as inventory

OD = date(2026, 6, 15)


def _reg(db, cid, gstin, state, *, active=True, eff_from=None, eff_to=None):
    g = GSTRegistration(company_id=cid, gstin=gstin, state_code=state, is_active=active,
                        effective_from=eff_from, effective_to=eff_to)
    db.add(g); db.flush()
    return g


def _cust(db, cid, state="27", code="C-S15"):
    c = Customer(company_id=cid, code=code, name="S15 Cust", state_code=state,
                 gstin=f"{state}AAAAA0000A1Z5")
    db.add(c); db.flush()
    return c


def _tax(db, cid):
    t = TaxCode(company_id=cid, code="GST18", name="GST18", cgst_rate=9, sgst_rate=9, igst_rate=18)
    db.add(t); db.flush()
    return t


# =============================== trading sales ==============================

def _trade_wh(db, cid, code):
    w = Warehouse(company_id=cid, code=code, name=code, kind="STORE", category=WarehouseCategory.TRADING.value)
    db.add(w); db.flush()
    return w


def _acct(db, cid, code, name, typ):
    if db.execute(select(ChartOfAccount).where(ChartOfAccount.company_id == cid,
                  ChartOfAccount.code == code)).scalar_one_or_none() is None:
        db.add(ChartOfAccount(company_id=cid, code=code, name=name, account_type=typ,
                              is_group=False, allow_posting=True, is_active=True))


def _rule(db, cid, event, slot, code):
    if db.execute(select(PostingRule).where(PostingRule.company_id == cid,
                  PostingRule.event_type == event, PostingRule.role == slot)).scalar_one_or_none() is None:
        db.add(PostingRule(company_id=cid, event_type=event, role=slot, account_code=code))


def _configure_trading(db, cid):
    # SYNTHETIC TEST mappings (illustrative, not CA-approved): trading delivery + trading sales.
    _acct(db, cid, "5155", "Trading COGS", AccountType.EXPENSE.value)
    _acct(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value)
    _acct(db, cid, "4011", "Trading Sales", AccountType.INCOME.value)
    for slot, code in {"cogs": "5155", "inventory": "1105"}.items():
        _rule(db, cid, "TRADING_DELIVERY", slot, code)
    for slot, code in {"receivable": "1040", "sales": "4011", "output_cgst": "2041",
                       "output_sgst": "2042", "output_igst": "2043"}.items():
        _rule(db, cid, "TRADING_SALES", slot, code)
    db.flush()


def _configure_yarn(db, cid):
    _acct(db, cid, "5160", "Yarn Sales COGS", AccountType.EXPENSE.value)
    _acct(db, cid, "4012", "Yarn Sales", AccountType.INCOME.value)
    for slot, code in {"cogs": "5160", "inventory": "1060"}.items():
        _rule(db, cid, "YARN_DELIVERY", slot, code)
    for slot, code in {"receivable": "1040", "sales": "4012", "output_cgst": "2041",
                       "output_sgst": "2042", "output_igst": "2043"}.items():
        _rule(db, cid, "YARN_SALES", slot, code)
    db.flush()


def _trading_dispatch(db, cid, cust_id, item, wh, tax_id):
    inventory.receive(db, company_id=cid, item_type=ItemType.TRADING_FABRIC, item_id=item.id,
                      qty="100", unit_cost="100", warehouse_id=wh.id, event_type="GRN")
    so = ts.create_trading_so(db, cid, customer_id=cust_id, order_number="S15-SO", order_date=OD,
                              lines=[{"trading_item_id": item.id, "warehouse_id": wh.id,
                                      "qty_ordered": "100", "rate": "300", "tax_code_id": tax_id}])
    ts.approve_trading_so(db, cid, so.id)
    d = td.create_trading_dispatch(db, cid, customer_id=cust_id, sales_order_id=so.id,
                                   dispatch_number="S15-DSP", dispatch_date=OD,
                                   lines=[{"trading_item_id": item.id, "sales_order_line_id": so.lines[0].id,
                                           "warehouse_id": wh.id, "quantity": "60"}])
    td.submit_trading_dispatch(db, cid, d.id); td.approve_trading_dispatch(db, cid, d.id)
    db.flush()
    return d


def _post_trading_invoice(db, cid, cust_id, d, item, tax_id, reg, number):
    inv = ti.create_trading_invoice(
        db, cid, customer_id=cust_id, number=number, invoice_date=OD,
        gst_registration_id=reg.id if reg else None,
        lines=[{"dispatch_line_id": d.lines[0].id, "trading_item_id": item.id,
                "quantity": "60", "rate": "300", "discount": "0", "tax_code_id": tax_id}])
    ti.post_trading_invoice(db, cid, inv.id)
    return db.get(SalesInvoice, inv.id)


def test_trading_sales_select_gstin_post_snapshot(db, demo):
    cid = demo["company_id"]; _configure_trading(db, cid)
    cust = _cust(db, cid, "27"); tax = _tax(db, cid)
    it = trading.create_trading_item(db, cid, code="TF-S15", name="TF-S15"); db.flush()
    wh = _trade_wh(db, cid, "WH-S15")
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    d = _trading_dispatch(db, cid, cust.id, it, wh, tax.id)
    inv = _post_trading_invoice(db, cid, cust.id, d, it, tax.id, reg, "TI-S15")
    assert inv.status == DocStatus.POSTED
    assert inv.seller_gstin == "27AAAAA0000A1Z5" and inv.seller_state_code == "27"
    # deactivate the registration -> snapshot immutable
    gstreg.set_active(db, reg.id, active=False, actor_id=uuid.uuid4()); db.refresh(inv)
    assert inv.seller_gstin == "27AAAAA0000A1Z5"


def test_trading_sales_rejects_inactive_registration(db, demo):
    cid = demo["company_id"]; _configure_trading(db, cid)
    dead = _reg(db, cid, "27AAAAA0000A1Z5", "27", active=False)
    with pytest.raises(gstreg.GstRegistrationError):
        ti.create_trading_invoice(db, cid, customer_id=demo["customer_id"], number="TI-DEAD",
                                  invoice_date=OD, gst_registration_id=dead.id,
                                  lines=[{"dispatch_line_id": uuid.uuid4()}])


# ================================ yarn sales ===============================

def _yarn_wh(db, cid, code):
    w = Warehouse(company_id=cid, code=code, name=code, kind="STORE")
    db.add(w); db.flush()
    return w


def test_yarn_sales_select_gstin_post_snapshot(db, demo):
    cid = demo["company_id"]; _configure_yarn(db, cid)
    cust = _cust(db, cid, "27"); tax = _tax(db, cid)
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    wh = _yarn_wh(db, cid, "YWH-S15")
    # receive yarn stock to dispatch
    inventory.receive(db, company_id=cid, item_type=ItemType.YARN, item_id=demo["yarn_id"],
                      qty="100", unit_cost="200", warehouse_id=wh.id, event_type="GRN")
    so = ysvc.create_yarn_so(db, cid, customer_id=cust.id, order_number="YSO-S15", order_date=OD,
                             lines=[{"yarn_id": demo["yarn_id"], "warehouse_id": wh.id,
                                     "qty_ordered": "60", "rate": "250", "tax_code_id": tax.id}])
    ysvc.approve_yarn_so(db, cid, so.id)
    d = ydsp.create_yarn_dispatch(db, cid, customer_id=cust.id, sales_order_id=so.id,
                                  dispatch_number="YDSP-S15", dispatch_date=OD,
                                  lines=[{"yarn_id": demo["yarn_id"], "sales_order_line_id": so.lines[0].id,
                                          "warehouse_id": wh.id, "quantity": "60"}])
    ydsp.submit_yarn_dispatch(db, cid, d.id); ydsp.approve_yarn_dispatch(db, cid, d.id); db.flush()
    inv = yinv.create_yarn_invoice(db, cid, customer_id=cust.id, number="YI-S15", invoice_date=OD,
                                   gst_registration_id=reg.id,
                                   lines=[{"dispatch_line_id": d.lines[0].id, "yarn_id": demo["yarn_id"],
                                           "quantity": "60", "rate": "250", "tax_code_id": tax.id}])
    yinv.post_yarn_invoice(db, cid, inv.id)
    got = db.get(SalesInvoice, inv.id)
    assert got.status == DocStatus.POSTED and got.seller_gstin == "27AAAAA0000A1Z5"


def test_yarn_sales_rejects_wrong_company_registration(db, demo):
    cid = demo["company_id"]
    other = Company(code="YWC", name="Y Wrong Co", state_code="29", currency="INR"); db.add(other); db.flush()
    foreign = _reg(db, other.id, "29AAAAA0000A1Z5", "29")
    with pytest.raises(gstreg.GstRegistrationError):
        yinv.create_yarn_invoice(db, cid, customer_id=demo["customer_id"], number="YI-XC",
                                 invoice_date=OD, gst_registration_id=foreign.id,
                                 lines=[{"dispatch_line_id": uuid.uuid4()}])


def test_expired_registration_rejected(db, demo):
    cid = demo["company_id"]
    expired = _reg(db, cid, "27AAAAA0000A1Z5", "27", eff_from=date(2025, 1, 1), eff_to=date(2025, 12, 31))
    with pytest.raises(gstreg.GstRegistrationError):     # effective window ended before OD (2026)
        ti.create_trading_invoice(db, cid, customer_id=demo["customer_id"], number="TI-EXP",
                                  invoice_date=OD, gst_registration_id=expired.id,
                                  lines=[{"dispatch_line_id": uuid.uuid4()}])


# ===================== recipient-GSTIN-wise purchase register ===============

def _grn(db, demo, reg, number):
    g = GoodsReceiptNote(company_id=demo["company_id"], supplier_id=demo["supplier_id"],
                         number=number, grn_date=OD, gst_registration_id=reg.id if reg else None)
    g.lines.append(GRNLine(line_no=1, chemical_id=demo["chemicals"]["RB-01"],
                           chemical_lot_id=demo["lots"]["RB-01"], warehouse_id=demo["warehouses"]["chem"],
                           qty=D(50), unit_cost=D(1200), tax_code_id=demo["tax_id"]))
    db.add(g); db.flush()
    return g


def test_purchase_register_recipient_gstin_wise(db, demo):
    cid = demo["company_id"]
    reg27 = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    reg24 = _reg(db, cid, "24AAAAA0000A1Z5", "24")
    post_chemical_grn(db, _grn(db, demo, reg27, "GRN-R27"))
    post_chemical_grn(db, _grn(db, demo, reg24, "GRN-R24"))
    only27 = gstrep.purchase_register(db, cid, OD, OD, gst_registration_id=reg27.id)
    docs = [r["document"] for r in only27["rows"]]
    assert docs == ["GRN-R27"]                           # scoped to one recipient GSTIN
    assert only27["rows"][0]["recipient_gstin"] == "27AAAAA0000A1Z5"
    full = gstrep.purchase_register(db, cid, OD, OD)     # consolidated has both
    assert {"GRN-R27", "GRN-R24"}.issubset({r["document"] for r in full["rows"]})
