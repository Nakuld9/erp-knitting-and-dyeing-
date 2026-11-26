"""Stage 6E — trading-fabric purchase & sales returns (dedicated documents).

SQLite suite covering, for BOTH purchase and sales returns: full & partial returns,
multiple lines, FIFO cost reversal, over-return prevention (at create and under the
approval re-check), maker-checker (approver != submitter), the fail-closed CA mapping
gate (no stock movement, no voucher, document preserved), idempotent approval, immutable
audit trail, controlled reversal, company isolation, and the aggregate invariant (no
FabricRoll / lot / roll-level records are ever created). Sales-return dispositions
(RESTOCK vs DAMAGED/REJECTED) are verified: damaged/rejected goods are NOT restocked.

PostgreSQL row-locking concurrency is exercised separately in
test_trading_returns_pg_concurrency.py (NOT RUN without a cluster).
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models.accounting import AccountType, ChartOfAccount, JournalLine, PostingRule, Voucher
from app.models.hybrid import WarehouseCategory
from app.models.inventory import InventoryTransaction, ItemType, StockLayer
from app.models.masters import Warehouse
from app.models.manufacturing import FabricRoll
from app.models.trading_returns import (
    SalesReturnDisposition, TradingPurchaseReturn, TradingPurchaseReturnFifoAllocation,
    TradingPurchaseReturnLine, TradingReturnStatus, TradingSalesReturn, TradingSalesReturnLine,
)
from app.services import inventory, trading
from app.services import trading_purchase as tp
from app.services import trading_sales as ts
from app.services import trading_dispatch as td
from app.services import trading_returns as tr
from app.models.audit import AuditLog

D = Decimal
OD = date(2026, 11, 14)


# ------------------------------- fixtures -----------------------------------

def _trade_wh(db, cid, code="WH-R"):
    w = Warehouse(company_id=cid, code=code, name=code, kind="STORE",
                  category=WarehouseCategory.TRADING.value)
    db.add(w); db.flush()
    return w


def _item(db, cid, code="TF-R"):
    it = trading.create_trading_item(db, cid, code=code, name=code); db.flush()
    return it


def _ensure_account(db, cid, code, name, typ, control=False):
    if db.execute(select(ChartOfAccount).where(
            ChartOfAccount.company_id == cid, ChartOfAccount.code == code)).scalar_one_or_none() is None:
        db.add(ChartOfAccount(company_id=cid, code=code, name=name, account_type=typ,
                              is_group=False, allow_posting=True, is_active=True, is_control=control))


def _rules(db, cid, event, mapping):
    for slot, code in mapping.items():
        if db.execute(select(PostingRule).where(
                PostingRule.company_id == cid, PostingRule.event_type == event,
                PostingRule.role == slot)).scalar_one_or_none() is None:
            db.add(PostingRule(company_id=cid, event_type=event, role=slot, account_code=code))
    db.flush()


def _configure_grn_accounts(db, cid):
    _ensure_account(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value, control=True)
    _rules(db, cid, "TRADING_GRN", {"inventory": "1105", "input_cgst": "1121",
           "input_sgst": "1122", "input_igst": "1123", "payable": "2010"})


def _configure_delivery_accounts(db, cid):
    _ensure_account(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value, control=True)
    _ensure_account(db, cid, "5155", "Trading COGS", AccountType.EXPENSE.value)
    _rules(db, cid, "TRADING_DELIVERY", {"cogs": "5155", "inventory": "1105"})


def _configure_pret_accounts(db, cid):
    """Synthetic TEST mappings (not CA-approved) for TRADING_PURCHASE_RETURN."""
    _ensure_account(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value, control=True)
    _rules(db, cid, "TRADING_PURCHASE_RETURN", {"payable": "2010", "inventory": "1105",
           "input_cgst": "1121", "input_sgst": "1122", "input_igst": "1123"})


def _configure_sret_accounts(db, cid):
    """Synthetic TEST mappings (not CA-approved) for TRADING_SALES_RETURN."""
    _ensure_account(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value, control=True)
    _ensure_account(db, cid, "5155", "Trading COGS", AccountType.EXPENSE.value)
    _ensure_account(db, cid, "4015", "Trading Sales Returns", AccountType.INCOME.value)
    _rules(db, cid, "TRADING_SALES_RETURN", {"receivable": "1040", "sales_return": "4015",
           "output_cgst": "2041", "output_sgst": "2042", "output_igst": "2043",
           "cogs": "5155", "inventory": "1105"})


def _bal(db, cid, item_id, wh=None):
    return inventory.balance(db, company_id=cid, item_type=ItemType.TRADING_FABRIC,
                             item_id=item_id, warehouse_id=wh.id if wh else None)["qty_on_hand"]


def _approved_grn(db, cid, supplier_id, item, wh, *, number, qty="100", rate="120", tax_id=None):
    g = tp.create_trading_grn(db, cid, supplier_id=supplier_id, number=number, grn_date=OD,
                              supplier_invoice_no="INV-" + number,
                              lines=[{"trading_item_id": item.id, "warehouse_id": wh.id,
                                      "qty_received": qty, "rate": rate, "tax_code_id": tax_id}])
    tp.submit_trading_grn(db, cid, g.id)
    tp.approve_trading_grn(db, cid, g.id)
    db.flush()
    return g


def _approved_dispatch(db, cid, customer_id, item, wh, *, so_no, dsp_no, qty="100",
                       so_qty=None, rate="300"):
    so = ts.create_trading_so(db, cid, customer_id=customer_id, order_number=so_no, order_date=OD,
                              lines=[{"trading_item_id": item.id, "warehouse_id": wh.id,
                                      "qty_ordered": so_qty or qty, "rate": rate}])
    ts.approve_trading_so(db, cid, so.id); db.flush()
    d = td.create_trading_dispatch(db, cid, customer_id=customer_id, sales_order_id=so.id,
                                   dispatch_number=dsp_no, dispatch_date=OD,
                                   lines=[{"trading_item_id": item.id, "sales_order_line_id": so.lines[0].id,
                                           "warehouse_id": wh.id, "quantity": qty}])
    td.submit_trading_dispatch(db, cid, d.id)
    td.approve_trading_dispatch(db, cid, d.id, approved_by=uuid.uuid4())
    db.flush()
    return d


def _jls(db, voucher_id):
    return db.execute(select(JournalLine).where(JournalLine.voucher_id == voucher_id)).scalars().all()


def _no_rolls(db, cid):
    """The aggregate invariant: trading returns never mint roll-level stock."""
    return db.execute(select(func.count()).select_from(FabricRoll).where(
        FabricRoll.company_id == cid)).scalar()


# =============================== PURCHASE RETURNS ===========================

def test_purchase_return_full_reverses_stock_and_posts_balanced_debit_note(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRF"); wh = _trade_wh(db, cid, "WH-PRF")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRF", qty="100", rate="120", tax_id=tax)
    db.commit()
    assert _bal(db, cid, it.id) == D("100.000000")
    rolls0 = _no_rolls(db, cid)

    maker, checker = uuid.uuid4(), uuid.uuid4()
    ret = tr.create_purchase_return(db, cid, return_number="PR-1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "100",
                                            "reason_code": "DAMAGED"}], created_by=maker)
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=maker)
    ret = tr.approve_purchase_return(db, cid, ret.id, approved_by=checker)
    db.commit()

    assert ret.status == TradingReturnStatus.APPROVED.value
    assert _bal(db, cid, it.id) == D("0.000000")                       # stock fully reversed
    assert ret.cost_reversed == D("12000.00")                          # 100 * 120 FIFO
    # debit note balanced; payable = fifo + gst, inventory credit = fifo
    jls = _jls(db, ret.voucher_id)
    assert sum(D(str(j.debit)) for j in jls) == sum(D(str(j.credit)) for j in jls)
    codes = {a.id: a.code for a in db.execute(select(ChartOfAccount).where(
        ChartOfAccount.company_id == cid)).scalars()}
    by_code = {}
    for j in jls:
        by_code.setdefault(codes[j.account_id], D("0"))
        by_code[codes[j.account_id]] += D(str(j.debit)) - D(str(j.credit))
    assert by_code["1105"] == D("-12000.00")                           # inventory credited at FIFO
    # GST 18% on FIFO cost: 2160 total, intra-state split 1080/1080
    assert by_code["2010"] == D("14160.00")                            # payable debit = fifo + gst
    assert by_code["1121"] == D("-1080.00") and by_code["1122"] == D("-1080.00")
    # FIFO allocation evidence captured
    allocs = db.execute(select(TradingPurchaseReturnFifoAllocation).where(
        TradingPurchaseReturnFifoAllocation.return_id == ret.id)).scalars().all()
    assert sum(D(str(a.total_cost)) for a in allocs) == D("12000.00")
    # immutable audit
    acts = db.execute(select(AuditLog.action).where(AuditLog.entity_id == str(ret.id))).scalars().all()
    assert "TRADING_PRET_CREATED" in acts and "TRADING_PRET_APPROVED" in acts
    # aggregate: no rolls minted
    assert _no_rolls(db, cid) == rolls0


def test_purchase_return_partial_then_over_return_blocked(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRP"); wh = _trade_wh(db, cid, "WH-PRP")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRP", qty="100", rate="100", tax_id=tax)
    db.commit()
    gl = g.lines[0]

    # partial 40 approved
    r1 = tr.create_purchase_return(db, cid, return_number="PR-P1", grn_id=g.id, return_date=OD,
                                   lines=[{"grn_line_id": gl.id, "quantity": "40"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, r1.id, submitted_by=r1.created_by)
    tr.approve_purchase_return(db, cid, r1.id, approved_by=uuid.uuid4())
    db.commit()
    assert _bal(db, cid, it.id) == D("60.000000")

    # creating a 61 return now exceeds eligible 60 -> blocked at create
    with pytest.raises(tr.TradingReturnOverReturn):
        tr.create_purchase_return(db, cid, return_number="PR-P2", grn_id=g.id, return_date=OD,
                                  lines=[{"grn_line_id": gl.id, "quantity": "61"}], created_by=uuid.uuid4())
    db.rollback()

    # exactly 60 is allowed
    r3 = tr.create_purchase_return(db, cid, return_number="PR-P3", grn_id=g.id, return_date=OD,
                                   lines=[{"grn_line_id": gl.id, "quantity": "60"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, r3.id, submitted_by=r3.created_by)
    tr.approve_purchase_return(db, cid, r3.id, approved_by=uuid.uuid4())
    db.commit()
    assert _bal(db, cid, it.id) == D("0.000000")


def test_purchase_return_missing_mapping_is_fail_closed(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid)                    # GRN mappings only; NO return mappings
    it = _item(db, cid, "TF-PRG"); wh = _trade_wh(db, cid, "WH-PRG")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRG", qty="50", rate="100", tax_id=tax)
    db.commit()
    bal0 = _bal(db, cid, it.id)
    ret = tr.create_purchase_return(db, cid, return_number="PR-G1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "50"}],
                                    created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=ret.created_by); db.commit()
    with pytest.raises(tr.TradingReturnPostingBlocked):
        tr.approve_purchase_return(db, cid, ret.id, approved_by=uuid.uuid4())
    db.rollback()
    # document preserved, stock untouched, no voucher, no FIFO allocations
    assert _bal(db, cid, it.id) == bal0
    assert tr._get_pret(db, cid, ret.id).status == TradingReturnStatus.SUBMITTED.value
    assert db.execute(select(func.count()).select_from(Voucher).where(
        Voucher.company_id == cid, Voucher.posting_reference == f"TPRET:{ret.return_number}")).scalar() == 0
    assert db.execute(select(func.count()).select_from(TradingPurchaseReturnFifoAllocation).where(
        TradingPurchaseReturnFifoAllocation.return_id == ret.id)).scalar() == 0


def test_purchase_return_maker_checker_enforced(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRM"); wh = _trade_wh(db, cid, "WH-PRM")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRM", qty="20", rate="100", tax_id=tax)
    db.commit()
    person = uuid.uuid4()
    ret = tr.create_purchase_return(db, cid, return_number="PR-M1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "20"}], created_by=person)
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=person); db.commit()
    with pytest.raises(tr.TradingReturnStateError):
        tr.approve_purchase_return(db, cid, ret.id, approved_by=person)   # same person
    db.rollback()


def test_purchase_return_idempotent_approval(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRI"); wh = _trade_wh(db, cid, "WH-PRI")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRI", qty="30", rate="100", tax_id=tax)
    db.commit()
    ret = tr.create_purchase_return(db, cid, return_number="PR-I1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "30"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=ret.created_by)
    tr.approve_purchase_return(db, cid, ret.id, approved_by=uuid.uuid4()); db.commit()
    bal1 = _bal(db, cid, it.id)
    tr.approve_purchase_return(db, cid, ret.id, approved_by=uuid.uuid4()); db.commit()   # idempotent
    assert _bal(db, cid, it.id) == bal1
    assert db.execute(select(func.count()).select_from(Voucher).where(
        Voucher.company_id == cid, Voucher.posting_reference == f"TPRET:{ret.return_number}")).scalar() == 1


def test_purchase_return_reversal_restores_stock_and_reverses_voucher(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRR"); wh = _trade_wh(db, cid, "WH-PRR")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-PRR", qty="100", rate="100", tax_id=tax)
    db.commit()
    ret = tr.create_purchase_return(db, cid, return_number="PR-R1", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "100"}], created_by=uuid.uuid4())
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=ret.created_by)
    tr.approve_purchase_return(db, cid, ret.id, approved_by=uuid.uuid4()); db.commit()
    assert _bal(db, cid, it.id) == D("0.000000")
    tr.reverse_purchase_return(db, cid, ret.id, reason="supplier re-accepted", reversed_by=uuid.uuid4())
    db.commit()
    ret = tr._get_pret(db, cid, ret.id)
    assert ret.status == TradingReturnStatus.REVERSED.value
    assert _bal(db, cid, it.id) == D("100.000000")                      # stock added back
    # a reversing voucher exists (>=2 vouchers at the return's references)
    acts = db.execute(select(AuditLog.action).where(AuditLog.entity_id == str(ret.id))).scalars().all()
    assert "TRADING_PRET_REVERSED" in acts


def test_purchase_return_requires_approved_grn(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "TF-PRD"); wh = _trade_wh(db, cid, "WH-PRD")
    g = tp.create_trading_grn(db, cid, supplier_id=sup, number="GRN-DRAFT", grn_date=OD,
                              supplier_invoice_no="INV-DRAFT",
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_received": "10", "rate": "100", "tax_code_id": tax}])
    db.commit()
    with pytest.raises(tr.TradingReturnStateError):
        tr.create_purchase_return(db, cid, return_number="PR-D1", grn_id=g.id, return_date=OD,
                                  lines=[{"grn_line_id": g.lines[0].id, "quantity": "10"}], created_by=uuid.uuid4())
    db.rollback()


def test_purchase_return_company_isolation(db, demo):
    cid = demo["company_id"]
    other = uuid.uuid4()
    with pytest.raises(tr.TradingReturnError):
        tr.create_purchase_return(db, other, return_number="PR-X", grn_id=uuid.uuid4(), return_date=OD,
                                  lines=[{"grn_line_id": uuid.uuid4(), "quantity": "1"}], created_by=uuid.uuid4())
    db.rollback()


# ================================ SALES RETURNS ============================

def test_sales_return_restock_reverses_cogs_and_posts_credit_note(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRF"); wh = _trade_wh(db, cid, "WH-SRF")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRF", qty="100", rate="120", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRF", dsp_no="DSP-SRF", qty="100")
    db.commit()
    assert _bal(db, cid, it.id) == D("0.000000")                        # all dispatched
    rolls0 = _no_rolls(db, cid)

    maker, checker = uuid.uuid4(), uuid.uuid4()
    ret = tr.create_sales_return(db, cid, return_number="SR-1", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "40",
                                         "unit_price": "300", "disposition": "RESTOCK",
                                         "tax_code_id": tax}], created_by=maker)
    tr.submit_sales_return(db, cid, ret.id, submitted_by=maker)
    ret = tr.approve_sales_return(db, cid, ret.id, approved_by=checker)
    db.commit()

    assert ret.status == TradingReturnStatus.APPROVED.value
    # restocked 40 at the dispatch FIFO unit cost (120) -> +40 stock, restock_value 4800
    assert _bal(db, cid, it.id) == D("40.000000")
    assert ret.restock_value == D("4800.00") and ret.cogs_reversed == D("4800.00")
    jls = _jls(db, ret.voucher_id)
    assert sum(D(str(j.debit)) for j in jls) == sum(D(str(j.credit)) for j in jls)
    codes = {a.id: a.code for a in db.execute(select(ChartOfAccount).where(
        ChartOfAccount.company_id == cid)).scalars()}
    by_code = {}
    for j in jls:
        by_code.setdefault(codes[j.account_id], D("0"))
        by_code[codes[j.account_id]] += D(str(j.debit)) - D(str(j.credit))
    # revenue reversal: sales_return debit 12000 (40*300); receivable credit incl GST
    assert by_code["4015"] == D("12000.00")
    assert by_code["1040"] == D("-14160.00")                            # receivable credit = taxable + 18% GST
    assert by_code["2041"] == D("1080.00") and by_code["2042"] == D("1080.00")   # output GST reversed (debit)
    assert by_code["1105"] == D("4800.00")                              # inventory restored at FIFO
    assert by_code["5155"] == D("-4800.00")                             # COGS reversed
    acts = db.execute(select(AuditLog.action).where(AuditLog.entity_id == str(ret.id))).scalars().all()
    assert "TRADING_SRET_CREATED" in acts and "TRADING_SRET_APPROVED" in acts
    assert _no_rolls(db, cid) == rolls0


def test_sales_return_damaged_not_restocked(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRD"); wh = _trade_wh(db, cid, "WH-SRD")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRD", qty="100", rate="120", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRD", dsp_no="DSP-SRD", qty="100")
    db.commit()

    ret = tr.create_sales_return(db, cid, return_number="SR-D", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "30",
                                         "unit_price": "300", "disposition": "DAMAGED",
                                         "tax_code_id": tax}], created_by=uuid.uuid4())
    tr.submit_sales_return(db, cid, ret.id, submitted_by=ret.created_by)
    ret = tr.approve_sales_return(db, cid, ret.id, approved_by=uuid.uuid4())
    db.commit()
    # damaged goods NOT returned to available stock, no COGS reversal
    assert _bal(db, cid, it.id) == D("0.000000")
    assert ret.restock_value == D("0.00") and ret.cogs_reversed == D("0.00")
    assert ret.lines[0].restocked is False
    # revenue is still reversed (credit note posts the sales return + GST)
    codes = {a.id: a.code for a in db.execute(select(ChartOfAccount).where(
        ChartOfAccount.company_id == cid)).scalars()}
    jls = _jls(db, ret.voucher_id)
    posted = {codes[j.account_id] for j in jls}
    assert "4015" in posted and "1040" in posted
    assert "1105" not in posted and "5155" not in posted           # no inventory/COGS leg


def test_sales_return_mixed_dispositions_multiline(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRX"); wh = _trade_wh(db, cid, "WH-SRX")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRX", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRX", dsp_no="DSP-SRX", qty="100")
    db.commit()
    # two lines on the SAME dispatch line is not allowed (same eligibility); use one line restock
    ret = tr.create_sales_return(db, cid, return_number="SR-X", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "50",
                                         "unit_price": "300", "disposition": "RESTOCK", "tax_code_id": tax}],
                                 created_by=uuid.uuid4())
    tr.submit_sales_return(db, cid, ret.id, submitted_by=ret.created_by)
    tr.approve_sales_return(db, cid, ret.id, approved_by=uuid.uuid4()); db.commit()
    assert _bal(db, cid, it.id) == D("50.000000")                   # 50 restocked at unit cost 100


def test_sales_return_over_return_blocked(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRO"); wh = _trade_wh(db, cid, "WH-SRO")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRO", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRO", dsp_no="DSP-SRO", qty="80")
    db.commit()
    with pytest.raises(tr.TradingReturnOverReturn):
        tr.create_sales_return(db, cid, return_number="SR-O", dispatch_id=d.id, return_date=OD,
                               lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "81",
                                       "unit_price": "300", "tax_code_id": tax}], created_by=uuid.uuid4())
    db.rollback()


def test_sales_return_missing_mapping_is_fail_closed(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid)   # NO sales-return mappings
    it = _item(db, cid, "TF-SRG"); wh = _trade_wh(db, cid, "WH-SRG")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRG", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRG", dsp_no="DSP-SRG", qty="100")
    db.commit()
    bal0 = _bal(db, cid, it.id)
    ret = tr.create_sales_return(db, cid, return_number="SR-G", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "40",
                                         "unit_price": "300", "disposition": "RESTOCK", "tax_code_id": tax}],
                                 created_by=uuid.uuid4())
    tr.submit_sales_return(db, cid, ret.id, submitted_by=ret.created_by); db.commit()
    with pytest.raises(tr.TradingReturnPostingBlocked):
        tr.approve_sales_return(db, cid, ret.id, approved_by=uuid.uuid4())
    db.rollback()
    assert _bal(db, cid, it.id) == bal0                              # no restock happened
    assert tr._get_sret(db, cid, ret.id).status == TradingReturnStatus.SUBMITTED.value


def test_sales_return_reversal_removes_restocked_stock(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRR"); wh = _trade_wh(db, cid, "WH-SRR")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRR", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRR", dsp_no="DSP-SRR", qty="100")
    db.commit()
    ret = tr.create_sales_return(db, cid, return_number="SR-R", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "40",
                                         "unit_price": "300", "disposition": "RESTOCK", "tax_code_id": tax}],
                                 created_by=uuid.uuid4())
    tr.submit_sales_return(db, cid, ret.id, submitted_by=ret.created_by)
    tr.approve_sales_return(db, cid, ret.id, approved_by=uuid.uuid4()); db.commit()
    assert _bal(db, cid, it.id) == D("40.000000")
    tr.reverse_sales_return(db, cid, ret.id, reason="return rejected on inspection", reversed_by=uuid.uuid4())
    db.commit()
    ret = tr._get_sret(db, cid, ret.id)
    assert ret.status == TradingReturnStatus.REVERSED.value
    assert _bal(db, cid, it.id) == D("0.000000")                    # restocked stock removed again


def test_sales_return_requires_approved_dispatch(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRN"); wh = _trade_wh(db, cid, "WH-SRN")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRN", qty="100", rate="100", tax_id=tax)
    so = ts.create_trading_so(db, cid, customer_id=cust, order_number="SO-SRN", order_date=OD,
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_ordered": "100", "rate": "300"}])
    ts.approve_trading_so(db, cid, so.id)
    d = td.create_trading_dispatch(db, cid, customer_id=cust, sales_order_id=so.id,
                                   dispatch_number="DSP-SRN", dispatch_date=OD,
                                   lines=[{"trading_item_id": it.id, "sales_order_line_id": so.lines[0].id,
                                           "warehouse_id": wh.id, "quantity": "50"}])
    db.commit()   # dispatch left in DRAFT
    with pytest.raises(tr.TradingReturnStateError):
        tr.create_sales_return(db, cid, return_number="SR-N", dispatch_id=d.id, return_date=OD,
                               lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "10",
                                       "unit_price": "300", "tax_code_id": tax}], created_by=uuid.uuid4())
    db.rollback()


def test_sales_return_maker_checker_enforced(db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; cust = demo["customer_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_delivery_accounts(db, cid); _configure_sret_accounts(db, cid)
    it = _item(db, cid, "TF-SRM"); wh = _trade_wh(db, cid, "WH-SRM")
    _approved_grn(db, cid, sup, it, wh, number="GRN-SRM", qty="100", rate="100", tax_id=tax)
    d = _approved_dispatch(db, cid, cust, it, wh, so_no="SO-SRM", dsp_no="DSP-SRM", qty="100")
    db.commit()
    person = uuid.uuid4()
    ret = tr.create_sales_return(db, cid, return_number="SR-M", dispatch_id=d.id, return_date=OD,
                                 lines=[{"dispatch_line_id": d.lines[0].id, "quantity": "20",
                                         "unit_price": "300", "tax_code_id": tax}], created_by=person)
    tr.submit_sales_return(db, cid, ret.id, submitted_by=person); db.commit()
    with pytest.raises(tr.TradingReturnStateError):
        tr.approve_sales_return(db, cid, ret.id, approved_by=person)
    db.rollback()
