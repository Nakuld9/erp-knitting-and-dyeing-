"""Stage 16 — dedicated gate-OFF integration tests for workflows that were architecturally gated
(route through the central posting engine) but lacked their own gate-OFF test: trading purchase,
trading dispatch/COGS, direct yarn dispatch, chemical GRN, credit/debit notes, stock-count, stores,
fixed assets. Each drives the REAL service entry point and asserts PostingDisabledError + no committed
side effect (no voucher, no journal lines, no stock movement, no balance change) after rollback.

Module marker opts out of the suite-wide gate auto-enable so the genuine gate runs. Isolated test
companies + in-memory/PG DB only; no real company enabled; the gate is never weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import AccountType, ChartOfAccount, JournalLine, PostingRule, Voucher
from app.models.commercial import CreditNote, CreditNoteLine, DebitNote, DebitNoteLine, GoodsReceiptNote, GRNLine
from app.models.core import Company
from app.models.hybrid import WarehouseCategory
from app.models.inventory import InventoryTransaction, ItemType, StockLayer
from app.models.masters import Customer, TaxCode, Warehouse
from app.seed.demo import seed_manufacturing_demo
from app.services import assets, credit_debit_notes as cdn, stock_count, stores, trading
from app.services import trading_dispatch as td, trading_purchase as tp, trading_sales as ts
from app.services import yarn_sales_order as yso, yarn_sales_dispatch as yd
from app.services.accounting import posting_gate as gate
from app.services.accounting.trial_balance import trial_balance
from app.services.inventory import service as inventory
from app.services.procurement import post_chemical_grn

pytestmark = pytest.mark.real_posting_gate
VD = date(2026, 6, 15)
ACTOR = uuid.uuid4()


def _snapshot(db, cid) -> dict:
    vc = db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar()
    jl = db.execute(select(func.count()).select_from(JournalLine).where(
        JournalLine.voucher_id.in_(select(Voucher.id).where(Voucher.company_id == cid)))).scalar()
    sl = db.execute(select(func.count()).select_from(StockLayer).where(StockLayer.company_id == cid)).scalar()
    it = db.execute(select(func.count()).select_from(InventoryTransaction).where(
        InventoryTransaction.company_id == cid)).scalar()
    tb = trial_balance(db, cid)
    return {"v": vc, "jl": jl, "sl": sl, "it": it, "tb": str(tb["totals"]), "bal": tb["is_balanced"]}


def _cust(db, cid, state="27"):
    c = Customer(company_id=cid, code="C16", name="S16 Cust", state_code=state, gstin=f"{state}AAAAA0000A1Z5")
    db.add(c); db.flush(); return c


def _tax(db, cid):
    t = TaxCode(company_id=cid, code="GST18", name="GST18", cgst_rate=9, sgst_rate=9, igst_rate=18)
    db.add(t); db.flush(); return t


def _acct(db, cid, code, name, typ):
    if db.execute(select(ChartOfAccount).where(ChartOfAccount.company_id == cid,
                  ChartOfAccount.code == code)).scalar_one_or_none() is None:
        db.add(ChartOfAccount(company_id=cid, code=code, name=name, account_type=typ,
                              is_group=False, allow_posting=True, is_active=True))


def _rule(db, cid, event, slot, code):
    if db.execute(select(PostingRule).where(PostingRule.company_id == cid,
                  PostingRule.event_type == event, PostingRule.role == slot)).scalar_one_or_none() is None:
        db.add(PostingRule(company_id=cid, event_type=event, role=slot, account_code=code))


# ============================ no-enable (non-posting setup) ==================

def test_fixed_asset_capitalize_blocked(db, company):
    cid = company.id
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        assets.capitalize_asset(db, company_id=cid, code="FA-16", name="Machine",
                                asset_account_code="1520", acquisition_date=VD, cost=D(100000),
                                useful_life_months=60, credit_account_code="1020")
    db.rollback()
    assert _snapshot(db, cid) == base


def test_stores_receive_blocked(db, company):
    cid = company.id
    item = stores.create_item(db, company_id=cid, code="NDL16", name="Needle", category="NEEDLE", uom="PCS")
    db.flush()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        stores.receive(db, company_id=cid, store_item_id=item.id, qty="100", unit_cost="25",
                       warehouse_id=None)
    db.rollback()
    assert _snapshot(db, cid) == base


def test_credit_note_posting_blocked(db, company):
    cid = company.id
    cust = _cust(db, cid); tax = _tax(db, cid)
    note = CreditNote(company_id=cid, customer_id=cust.id, number="CN16", note_date=VD)
    note.lines.append(CreditNoteLine(line_no=1, qty=D(1), rate=D(5000), tax_code_id=tax.id))
    db.add(note); db.flush()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        cdn.post_sales_credit_note(db, note)
    db.rollback()
    assert _snapshot(db, cid) == base


def _trading_setup(db, cid, cust):
    _acct(db, cid, "5155", "Trading COGS", AccountType.EXPENSE.value)
    _acct(db, cid, "1105", "Trading Inv", AccountType.ASSET.value)
    _acct(db, cid, "4011", "Trading Sales", AccountType.INCOME.value)
    for s, c in {"cogs": "5155", "inventory": "1105"}.items():
        _rule(db, cid, "TRADING_DELIVERY", s, c)
    for s, c in {"receivable": "1040", "sales": "4011", "output_cgst": "2041",
                 "output_sgst": "2042", "output_igst": "2043"}.items():
        _rule(db, cid, "TRADING_SALES", s, c)
    for s, c in {"inventory": "1105", "input_cgst": "1121", "input_sgst": "1122",
                 "input_igst": "1123", "payable": "2010"}.items():
        _rule(db, cid, "TRADING_GRN", s, c)
    it = trading.create_trading_item(db, cid, code="TF16", name="TF16"); db.flush()
    wh = Warehouse(company_id=cid, code="WH16", name="WH16", kind="STORE",
                   category=WarehouseCategory.TRADING.value)
    db.add(wh); db.flush()
    inventory.receive(db, company_id=cid, item_type=ItemType.TRADING_FABRIC, item_id=it.id,
                      qty="100", unit_cost="100", warehouse_id=wh.id, event_type="GRN")
    return it, wh


def test_trading_purchase_grn_approval_blocked(db, company):
    cid = company.id
    cust = _cust(db, cid)
    _, wh = _trading_setup(db, cid, cust)
    from app.models.masters import Supplier
    sup = Supplier(company_id=cid, code="SUP16", name="Supplier16", state_code="27")
    db.add(sup); db.flush()
    it2 = trading.create_trading_item(db, cid, code="TF16B", name="TF16B"); db.flush()
    grn = tp.create_trading_grn(db, cid, supplier_id=sup.id, number="TGRN16", grn_date=VD,
                                supplier_invoice_no="SINV16", factory_id=None,
                                lines=[{"trading_item_id": it2.id, "warehouse_id": wh.id,
                                        "qty_received": "50", "unit_cost": "120", "tax_code_id": None}])
    tp.submit_trading_grn(db, cid, grn.id)
    db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        tp.approve_trading_grn(db, cid, grn.id)
    db.rollback()
    assert _snapshot(db, cid) == base


def test_trading_dispatch_cogs_approval_blocked(db, company):
    cid = company.id
    cust = _cust(db, cid)
    it, wh = _trading_setup(db, cid, cust)
    so = ts.create_trading_so(db, cid, customer_id=cust.id, order_number="TSO16", order_date=VD,
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_ordered": "100", "rate": "300", "tax_code_id": None}])
    ts.approve_trading_so(db, cid, so.id)
    d = td.create_trading_dispatch(db, cid, customer_id=cust.id, sales_order_id=so.id,
                                   dispatch_number="TDSP16", dispatch_date=VD,
                                   lines=[{"trading_item_id": it.id, "sales_order_line_id": so.lines[0].id,
                                           "warehouse_id": wh.id, "quantity": "60"}])
    td.submit_trading_dispatch(db, cid, d.id)
    db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # COGS posting on approval refused
        td.approve_trading_dispatch(db, cid, d.id)
    db.rollback()
    assert _snapshot(db, cid) == base


# ============================ enable→seed→disable (demo stock) ===============

def test_chemical_grn_posting_blocked(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="seed"); h = seed_manufacturing_demo(db, cid); db.commit()
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="arm off"); db.commit()
    base = _snapshot(db, cid)
    grn = GoodsReceiptNote(company_id=cid, supplier_id=h["supplier_id"], number="CGRN16", grn_date=VD)
    grn.lines.append(GRNLine(line_no=1, chemical_id=h["chemicals"]["RB-01"], chemical_lot_id=h["lots"]["RB-01"],
                             warehouse_id=h["warehouses"]["chem"], qty=D(50), unit_cost=D(1200),
                             tax_code_id=h["tax_id"]))
    db.add(grn); db.flush()
    with pytest.raises(gate.PostingDisabledError):
        post_chemical_grn(db, grn)
    db.rollback()
    assert _snapshot(db, cid) == base


def test_debit_note_posting_blocked(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="seed")
    h = seed_manufacturing_demo(db, cid)
    g = GoodsReceiptNote(company_id=cid, supplier_id=h["supplier_id"], number="CGRN16B", grn_date=VD)
    g.lines.append(GRNLine(line_no=1, chemical_id=h["chemicals"]["RB-01"], chemical_lot_id=h["lots"]["RB-01"],
                           warehouse_id=h["warehouses"]["chem"], qty=D(50), unit_cost=D(1200), tax_code_id=h["tax_id"]))
    db.add(g); db.flush(); post_chemical_grn(db, g); db.commit()      # stock exists (posted under approval)
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="arm off"); db.commit()
    base = _snapshot(db, cid)
    note = DebitNote(company_id=cid, supplier_id=h["supplier_id"], number="DN16", note_date=VD)
    note.lines.append(DebitNoteLine(line_no=1, chemical_id=h["chemicals"]["RB-01"], chemical_lot_id=h["lots"]["RB-01"],
                                    warehouse_id=h["warehouses"]["chem"], qty=D(10), tax_code_id=h["tax_id"]))
    db.add(note); db.flush()
    with pytest.raises(gate.PostingDisabledError):
        cdn.post_purchase_debit_note(db, note)
    db.rollback()
    assert _snapshot(db, cid) == base


def test_stock_count_adjustment_blocked(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="seed"); h = seed_manufacturing_demo(db, cid); db.commit()
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="arm off"); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # counted < book -> shrinkage posting refused
        stock_count.post_stock_count(db, company_id=cid, item_type=ItemType.YARN, item_id=h["yarn_id"],
                                     warehouse_id=None, counted_qty=D(10), count_date=VD)
    db.rollback()
    assert _snapshot(db, cid) == base


# ============================ yarn dispatch =================================

def test_yarn_dispatch_cogs_approval_blocked(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="seed"); h = seed_manufacturing_demo(db, cid)
    _acct(db, cid, "5160", "Yarn COGS", AccountType.EXPENSE.value)
    for s, c in {"cogs": "5160", "inventory": "1060"}.items():
        _rule(db, cid, "YARN_DELIVERY", s, c)
    cust = _cust(db, cid); wh = Warehouse(company_id=cid, code="YWH16", name="YWH16", kind="STORE")
    db.add(wh); db.flush()
    inventory.receive(db, company_id=cid, item_type=ItemType.YARN, item_id=h["yarn_id"],
                      qty="100", unit_cost="200", warehouse_id=wh.id, event_type="GRN")
    so = yso.create_yarn_so(db, cid, customer_id=cust.id, order_number="YSO16", order_date=VD,
                            lines=[{"yarn_id": h["yarn_id"], "warehouse_id": wh.id, "qty_ordered": "60", "rate": "250"}])
    yso.approve_yarn_so(db, cid, so.id)
    d = yd.create_yarn_dispatch(db, cid, customer_id=cust.id, sales_order_id=so.id,
                                dispatch_number="YDSP16", dispatch_date=VD,
                                lines=[{"yarn_id": h["yarn_id"], "sales_order_line_id": so.lines[0].id,
                                        "warehouse_id": wh.id, "quantity": "60"}])
    yd.submit_yarn_dispatch(db, cid, d.id)
    db.commit()
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="arm off"); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        yd.approve_yarn_dispatch(db, cid, d.id)
    db.rollback()
    assert _snapshot(db, cid) == base


# ============================ isolation ====================================

def test_isolation_company_b_unaffected(db, company):
    cid = company.id
    b = Company(code="S16B", name="S16 Co B", state_code="29", currency="INR"); db.add(b); db.flush()
    cust = _cust(db, cid); tax = _tax(db, cid)
    base_b = _snapshot(db, b.id)
    note = CreditNote(company_id=cid, customer_id=cust.id, number="CN16I", note_date=VD)
    note.lines.append(CreditNoteLine(line_no=1, qty=D(1), rate=D(1000), tax_code_id=tax.id))
    db.add(note); db.flush()
    with pytest.raises(gate.PostingDisabledError):
        cdn.post_sales_credit_note(db, note)
    db.rollback()
    assert _snapshot(db, b.id) == base_b                     # company B wholly unaffected
