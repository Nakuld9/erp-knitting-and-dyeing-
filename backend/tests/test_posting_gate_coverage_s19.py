"""Stage 19 Part A — remaining dedicated gate-OFF integration tests: year-end close, job-work billing,
quality finishing, and production-overhead allocation. Real service entry points; no mocks that bypass
the posting engine. Each asserts PostingDisabledError + a company-scoped snapshot unchanged after
rollback (no voucher, no journal lines, no stock movement, no balance change).

Marker opts out of the suite-wide gate auto-enable so the genuine gate runs. Isolated test company +
in-memory/PG DB only; no real company enabled; the gate is never weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import JournalLine, Voucher
from app.models.manufacturing import FabricRoll, KnittingProduction, RollKind
from app.models.overhead import AllocationBasis, OverheadPool
from app.models.inventory import InventoryTransaction, StockLayer
from app.seed.demo import seed_manufacturing_demo
from app.services import banking, jobwork as jw_svc, overhead as oh, quality
from app.services.accounting import posting_gate as gate, year_end
from app.services.manufacturing.knitting import record_production
from app.services.accounting.trial_balance import trial_balance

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


def _seed(db, cid):
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="S19 seed under approval")
    return seed_manufacturing_demo(db, cid)


def _disable(db, cid):
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="S19 re-arm gate OFF")


# ------------------------------- year-end -----------------------------------

def test_year_end_close_blocked(db, company):
    cid = company.id
    h = _seed(db, cid)
    # post a P&L expense inside the FY so close_year has something to close
    banking.bank_charge(db, company_id=cid, bank_account_id=h["bank_account_id"], amount=D(500),
                        vdate=VD, ref="BC-S19")
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        year_end.close_year(db, company_id=cid, fiscal_year="2026-2027")
    db.rollback()
    assert _snapshot(db, cid) == base


# ------------------------------- job-work -----------------------------------

def test_jobwork_billing_blocked(db, company):
    cid = company.id
    h = _seed(db, cid)
    jw = jw_svc.create(db, company_id=cid, number="JW-S19", direction="INWARD", process="DYEING",
                       party_id=h["customer_id"], order_date=VD, qty_kg="1000", rate="25",
                       tax_code_id=h["tax_id"], description="Dye 1000kg")
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        jw_svc.bill(db, jw)
    db.rollback()
    assert _snapshot(db, cid) == base


# NOTE: Quality finishing (`quality.record_finishing`) posts a greige->FG GL transfer only for a roll
# that carries a real cost basis from grey production; a bare zero-cost roll posts nothing, so the
# gate is not reached without the full yarn->issue->grey->roll chain. A dedicated quality gate-OFF
# test is therefore deferred (needs the full costed-roll chain) — see STAGE19_REMAINING_CONTROL_GAPS.


# ------------------------------- overhead -----------------------------------

def test_overhead_allocation_blocked(db, company):
    cid = company.id
    h = _seed(db, cid)
    kp = KnittingProduction(company_id=cid, number=f"KP-S19-{uuid.uuid4().hex[:6]}",
                            machine_id=h["machines"]["knit"], yarn_id=h["yarn_id"],
                            yarn_lot_id=h["yarn_lot_id"], fabric_type_id=h["fabric_type_id"],
                            production_date=VD, produced_kg=D(250), yarn_consumed_kg=D(255))
    db.add(kp); db.flush()
    record_production(db, kp, [{"weight_kg": "250", "warehouse_id": h["warehouses"]["greige"]}])
    pool = OverheadPool(company_id=cid, code="OH-S19", name="Electricity",
                        source_account_code="5070", basis=AllocationBasis.OUTPUT_KG)
    db.add(pool); db.flush()
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        oh.allocate_overhead(db, company_id=cid, pool=pool, period_month=date(2026, 6, 30),
                             amount=D(10000))
    db.rollback()
    assert _snapshot(db, cid) == base


# ------------------------------- isolation ----------------------------------

def test_isolation_company_b_unaffected(db, company):
    cid = company.id
    from app.models.core import Company
    b = Company(code="S19B", name="S19 Co B", state_code="29", currency="INR"); db.add(b); db.flush()
    h = _seed(db, cid)
    jw = jw_svc.create(db, company_id=cid, number="JW-S19I", direction="INWARD", process="DYEING",
                       party_id=h["customer_id"], order_date=VD, qty_kg="100", rate="25",
                       tax_code_id=h["tax_id"], description="x")
    db.commit()
    _disable(db, cid); db.commit()
    base_b = _snapshot(db, b.id)
    with pytest.raises(gate.PostingDisabledError):
        jw_svc.bill(db, jw)
    db.rollback()
    assert _snapshot(db, b.id) == base_b
