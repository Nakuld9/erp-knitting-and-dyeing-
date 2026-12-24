"""Stage 20 — remaining dedicated gate-OFF integration tests completing the Stage 19 NOT-RUN set:
trading returns (purchase + sales), quality finishing on a genuinely costed production roll (full
yarn→issue→grey→roll chain), and GST ITC cross-utilisation. Real service entry points; no mocks that
bypass the posting engine.

Each reaches the posting step with the A-1 gate OFF and asserts PostingDisabledError + a company-scoped
snapshot (vouchers, journal lines, valuation layers, inventory transactions, trial-balance totals)
unchanged after rollback — i.e. no voucher, no journal, no stock/valuation move, no partial commit.

Marker opts out of the suite-wide gate auto-enable so the genuine gate runs. Isolated test company;
no real company enabled; the gate is never weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import AccountType, ChartOfAccount, JournalLine, PostingRule, Voucher
from app.models.hybrid import WarehouseCategory
from app.models.inventory import InventoryTransaction, ItemType, StockLayer
from app.models.manufacturing import FabricRoll, KnittingProduction, RollKind
from app.models.masters import Warehouse
from app.seed.demo import seed_manufacturing_demo
from app.services import inventory, quality, trading
from app.services import trading_purchase as tp
from app.services import trading_sales as ts
from app.services import trading_dispatch as td
from app.services import trading_returns as tr
from app.services.gst_portal import utilisation as util_svc
from app.services.accounting import posting_gate as gate
from app.services.manufacturing.knitting import record_production
from app.services.accounting.trial_balance import trial_balance

pytestmark = pytest.mark.real_posting_gate
OD = date(2026, 11, 14)
ACTOR = uuid.uuid4()
GSTIN = "27AABCU9603R1ZM"


def _snapshot(db, cid) -> dict:
    vc = db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar()
    jl = db.execute(select(func.count()).select_from(JournalLine).where(
        JournalLine.voucher_id.in_(select(Voucher.id).where(Voucher.company_id == cid)))).scalar()
    sl = db.execute(select(func.count()).select_from(StockLayer).where(StockLayer.company_id == cid)).scalar()
    it = db.execute(select(func.count()).select_from(InventoryTransaction).where(
        InventoryTransaction.company_id == cid)).scalar()
    tb = trial_balance(db, cid)
    return {"v": vc, "jl": jl, "sl": sl, "it": it, "tb": str(tb["totals"]), "bal": tb["is_balanced"]}


def _seed(db, cid):
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="S20 seed under approval")
    return seed_manufacturing_demo(db, cid)


def _disable(db, cid):
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="S20 re-arm gate OFF")


# --- trading-returns account config (synthetic TEST mappings, not CA-approved) ---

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


def _configure_trading_accounts(db, cid):
    _ensure_account(db, cid, "1105", "Trading Fabric Inventory", AccountType.ASSET.value, control=True)
    _ensure_account(db, cid, "5155", "Trading COGS", AccountType.EXPENSE.value)
    _ensure_account(db, cid, "4015", "Trading Sales Returns", AccountType.INCOME.value)
    _rules(db, cid, "TRADING_GRN", {"inventory": "1105", "input_cgst": "1121",
           "input_sgst": "1122", "input_igst": "1123", "payable": "2010"})
    _rules(db, cid, "TRADING_DELIVERY", {"cogs": "5155", "inventory": "1105"})
    _rules(db, cid, "TRADING_PURCHASE_RETURN", {"payable": "2010", "inventory": "1105",
           "input_cgst": "1121", "input_sgst": "1122", "input_igst": "1123"})
    _rules(db, cid, "TRADING_SALES_RETURN", {"receivable": "1040", "sales_return": "4015",
           "output_cgst": "2041", "output_sgst": "2042", "output_igst": "2043",
           "cogs": "5155", "inventory": "1105"})


def _trade_wh(db, cid, code):
    w = Warehouse(company_id=cid, code=code, name=code, kind="STORE",
                  category=WarehouseCategory.TRADING.value)
    db.add(w); db.flush()
    return w


# ------------------------- trading PURCHASE return --------------------------

def test_trading_purchase_return_blocked(db, company):
    cid = company.id
    h = _seed(db, cid)
    _configure_trading_accounts(db, cid)
    it = trading.create_trading_item(db, cid, code="TF-S20P", name="TF-S20P"); db.flush()
    wh = _trade_wh(db, cid, "WH-S20P")
    g = tp.create_trading_grn(db, cid, supplier_id=h["supplier_id"], number="GRN-S20P", grn_date=OD,
                              supplier_invoice_no="INV-S20P",
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_received": "100", "rate": "120", "tax_code_id": h["tax_id"]}])
    tp.submit_trading_grn(db, cid, g.id); tp.approve_trading_grn(db, cid, g.id)
    db.commit()
    maker, checker = uuid.uuid4(), uuid.uuid4()
    ret = tr.create_purchase_return(db, cid, return_number="PR-S20", grn_id=g.id, return_date=OD,
                                    lines=[{"grn_line_id": g.lines[0].id, "quantity": "100",
                                            "reason_code": "DAMAGED"}], created_by=maker)
    tr.submit_purchase_return(db, cid, ret.id, submitted_by=maker)
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        tr.approve_purchase_return(db, cid, ret.id, approved_by=checker)
    db.rollback()
    assert _snapshot(db, cid) == base                      # no debit note, no stock reversal


# --------------------------- trading SALES return ---------------------------

def test_trading_sales_return_blocked(db, company):
    cid = company.id
    h = _seed(db, cid)
    _configure_trading_accounts(db, cid)
    it = trading.create_trading_item(db, cid, code="TF-S20S", name="TF-S20S"); db.flush()
    wh = _trade_wh(db, cid, "WH-S20S")
    g = tp.create_trading_grn(db, cid, supplier_id=h["supplier_id"], number="GRN-S20S", grn_date=OD,
                              supplier_invoice_no="INV-S20S",
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_received": "100", "rate": "120", "tax_code_id": h["tax_id"]}])
    tp.submit_trading_grn(db, cid, g.id); tp.approve_trading_grn(db, cid, g.id)
    so = ts.create_trading_so(db, cid, customer_id=h["customer_id"], order_number="SO-S20", order_date=OD,
                              lines=[{"trading_item_id": it.id, "warehouse_id": wh.id,
                                      "qty_ordered": "100", "rate": "300"}])
    ts.approve_trading_so(db, cid, so.id)
    dsp = td.create_trading_dispatch(db, cid, customer_id=h["customer_id"], sales_order_id=so.id,
                                     dispatch_number="DSP-S20", dispatch_date=OD,
                                     lines=[{"trading_item_id": it.id, "sales_order_line_id": so.lines[0].id,
                                             "warehouse_id": wh.id, "quantity": "100"}])
    td.submit_trading_dispatch(db, cid, dsp.id)
    td.approve_trading_dispatch(db, cid, dsp.id, approved_by=uuid.uuid4())
    db.commit()
    maker, checker = uuid.uuid4(), uuid.uuid4()
    ret = tr.create_sales_return(db, cid, return_number="SR-S20", dispatch_id=dsp.id, return_date=OD,
                                 lines=[{"dispatch_line_id": dsp.lines[0].id, "quantity": "100",
                                         "disposition": "RESTOCK"}], created_by=maker)
    tr.submit_sales_return(db, cid, ret.id, submitted_by=maker)
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        tr.approve_sales_return(db, cid, ret.id, approved_by=checker)
    db.rollback()
    assert _snapshot(db, cid) == base                      # no credit note, no restock


# --------------------- quality finishing (costed roll) ----------------------

def test_quality_finishing_blocked_on_costed_roll(db, company):
    cid = company.id
    h = _seed(db, cid)
    # full chain: yarn issue -> grey production -> costed greige roll in the fabric sub-ledger
    kp = KnittingProduction(company_id=cid, number=f"KP-S20-{uuid.uuid4().hex[:6]}",
                            machine_id=h["machines"]["knit"], yarn_id=h["yarn_id"],
                            yarn_lot_id=h["yarn_lot_id"], fabric_type_id=h["fabric_type_id"],
                            production_date=OD, produced_kg=D(250), yarn_consumed_kg=D(255))
    db.add(kp); db.flush()
    record_production(db, kp, [{"roll_no": "R-S20", "weight_kg": "250",
                               "warehouse_id": h["warehouses"]["greige"]}])
    db.commit()
    roll = db.execute(select(FabricRoll).where(FabricRoll.company_id == cid,
                      FabricRoll.roll_no == "R-S20")).scalar_one()
    val = inventory.balance(db, company_id=cid, item_type=ItemType.FABRIC, item_id=roll.id)["value"]
    assert val > 0                                         # roll is genuinely costed
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):         # greige->FG transfer posting refused
        quality.record_finishing(db, cid, process_type="COMPACTING", process_date=OD,
                                 fabric_roll_id=roll.id, output_weight_kg=D(248))
    db.rollback()
    assert _snapshot(db, cid) == base
    db.refresh(roll)
    assert roll.kind == RollKind.GREIGE                    # roll mutation rolled back


# ----------------------- GST ITC cross-utilisation --------------------------

def test_gst_cross_utilisation_posting_blocked(db, company):
    cid = company.id
    company.gstin = GSTIN
    company.state_code = company.state_code or "27"
    db.flush()
    pol = util_svc.create_policy(db, cid, title="S20 ITC policy")
    util_svc.approve_policy(db, cid, pol.id, approver_name="CA Firm LLP")
    res = util_svc.propose_cross_adjustment(db, cid, tax_period="112026",
                                            available={"IGST": 1000},
                                            liability={"CGST": 400, "SGST": 300})
    adj_id = uuid.UUID(res["cross_adjustment_id"])
    util_svc.approve_cross_adjustment(db, cid, adj_id, approver_name="CA Firm")  # pass CA gate
    db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):          # A-1 gate OFF blocks the GADJ voucher
        util_svc.post_cross_adjustment(db, cid, adj_id, authorize=True)
    db.rollback()
    assert _snapshot(db, cid) == base
