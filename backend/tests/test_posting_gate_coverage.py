"""Stage 13 — extended gate-OFF integration coverage for the A-1 posting gate.

Adds representative real-service gate-OFF tests for workflows not covered by the C2 suite
(tests/test_posting_gate_workflows.py): **dyeing completion, COGS/dispatch delivery, customer
receipts, supplier payments, and a real-service reversal (production order cancellation)**. Each
proves that when the company posting gate is OFF the workflow is rejected with PostingDisabledError
and leaves **no** committed side effect — no voucher, no journal lines, no stock movement, no balance
change — after the caller's rollback. Company isolation is re-verified at this layer.

Module marker opts out of the suite-wide gate auto-enable so the REAL gate runs. Isolated test
companies + in-memory DB only; no real company enabled; the gate is never weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import JournalLine, Voucher
from app.models.core import Company
from app.models.dyeing_cost import DyeingOutput
from app.models.inventory import InventoryTransaction, StockLayer
from app.seed.demo import seed_manufacturing_demo
from app.services import banking, order_lifecycle as ol, yarn as yarn_svc
from app.services.accounting import posting_gate as gate
from app.services.accounting.trial_balance import trial_balance
from app.services.bom import production, service as bom
from app.services.dyeing import service as dyeing

pytestmark = pytest.mark.real_posting_gate
VD = date(2026, 6, 15)
ACTOR = uuid.uuid4()


def _enable(db, cid):
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="S13 seed under approval")


def _disable(db, cid):
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="S13 re-arm gate OFF")


def _snapshot(db, cid) -> dict:
    vc = db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar()
    jl = db.execute(select(func.count()).select_from(JournalLine).where(
        JournalLine.voucher_id.in_(select(Voucher.id).where(Voucher.company_id == cid)))).scalar()
    sl = db.execute(select(func.count()).select_from(StockLayer).where(StockLayer.company_id == cid)).scalar()
    it = db.execute(select(func.count()).select_from(InventoryTransaction).where(
        InventoryTransaction.company_id == cid)).scalar()
    tb = trial_balance(db, cid)
    return {"vouchers": vc, "journal_lines": jl, "stock_layers": sl, "inventory_txns": it,
            "tb_totals": str(tb["totals"]), "tb_is_balanced": tb["is_balanced"]}


def _grey_order(db, cid, h, qty="100"):
    """Yarn issue → knitting → valued grey output (all posted while gate enabled). Returns the order."""
    b = bom.create_bom(db, company_id=cid, code="S13", name="S13")
    v = b.versions[0]
    bom.set_yarns(db, v.id, [{"yarn_id": h["yarn_id"], "blend_percent": D(100),
                              "std_consumption_per_kg": D(1), "std_unit_cost": D(240)}])
    bom.approve_version(db, version_id=v.id, approved_by=None)
    o = production.create_order(db, company_id=cid, bom_version_id=v.id, planned_qty_kg=D(qty),
                                number="PO-S13", order_date=VD)
    production.issue_material(db, order_id=o.id, reservation_id=o.reservations[0].id, qty=D(qty),
                              voucher_date=VD)
    production.complete_order(db, order_id=o.id, produced_qty_kg=D(qty))
    production.record_actual_knitting_conversion_cost(db, order_id=o.id, amount=D(600))
    production.value_grey_output(db, order_id=o.id, voucher_date=VD)
    return o


def _dye_job_to_output(db, cid, h, o, qty="100"):
    """Dyeing job up to recorded output (not completed). Returns the job."""
    job = dyeing.create_job(db, company_id=cid, number="DJ-S13", mode="INTERNAL",
                            grey_production_order_id=o.id, shade_id=h["shade_id"])
    dyeing.issue_grey(db, job_id=job.id, source_production_order_id=o.id, qty_kg=D(qty), voucher_date=VD)
    dyeing.record_costs(db, job_id=job.id, dyeing_charge=D(3000), chemical_cost=D(1500))
    dyeing.record_output(db, job_id=job.id, lots=[{"lot_code": "A", "qty_kg": D(qty)}])
    return job


# ----------------------------- 1. Dyeing completion -------------------------

def test_dyeing_completion_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid)
    h = seed_manufacturing_demo(db, cid)
    o = _grey_order(db, cid, h)
    job = _dye_job_to_output(db, cid, h, o)
    db.commit()                                   # baseline: output recorded, not yet completed/posted
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):     # DYED_PRODUCE posting refused
        dyeing.complete_job(db, job_id=job.id, voucher_date=VD)
    db.rollback()
    assert _snapshot(db, cid) == base


# ----------------------------- 2. COGS / dispatch ---------------------------

def test_cogs_dispatch_delivery_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid)
    h = seed_manufacturing_demo(db, cid)
    o = _grey_order(db, cid, h)
    job = _dye_job_to_output(db, cid, h, o)
    dyeing.complete_job(db, job_id=job.id, voucher_date=VD)       # dyed stock now exists
    outs = {x.lot_code: x for x in db.execute(
        select(DyeingOutput).where(DyeingOutput.job_id == job.id)).scalars()}
    so = ol.create_sales_order(db, company_id=cid, customer_id=h["customer_id"], number="SO-S13",
                               order_date=VD, lines=[{"fabric_type_id": h["fabric_type_id"],
                                                      "shade_id": h["shade_id"], "qty_kg": "100",
                                                      "rate": "400"}])
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):     # FABRIC_DELIVERY / COGS posting refused
        ol.create_delivery(db, company_id=cid, customer_id=h["customer_id"], sales_order_id=so.id,
                           number="DN-S13", delivery_date=VD, roll_ids=[outs["A"].dyed_item_id])
    db.rollback()
    assert _snapshot(db, cid) == base


# ----------------------------- 3. Receipts ----------------------------------

def test_customer_receipt_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid); h = seed_manufacturing_demo(db, cid); db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        banking.customer_receipt(db, company_id=cid, bank_account_id=h["bank_account_id"],
                                 customer_id=h["customer_id"], amount=D(1000), vdate=VD, ref="RCPT-S13")
    db.rollback()
    assert _snapshot(db, cid) == base


# ----------------------------- 4. Payments ----------------------------------

def test_supplier_payment_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid); h = seed_manufacturing_demo(db, cid); db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):
        banking.supplier_payment(db, company_id=cid, bank_account_id=h["bank_account_id"],
                                 supplier_id=h["supplier_id"], amount=D(1000), vdate=VD, ref="PAY-S13")
    db.rollback()
    assert _snapshot(db, cid) == base


# ----------------------------- 5. Real-service reversal ---------------------

def test_order_cancellation_reversal_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid)
    h = seed_manufacturing_demo(db, cid)
    b = bom.create_bom(db, company_id=cid, code="S13R", name="S13R")
    v = b.versions[0]
    bom.set_yarns(db, v.id, [{"yarn_id": h["yarn_id"], "blend_percent": D(100),
                              "std_consumption_per_kg": D(1), "std_unit_cost": D(240)}])
    bom.approve_version(db, version_id=v.id, approved_by=None)
    o = production.create_order(db, company_id=cid, bom_version_id=v.id, planned_qty_kg=D(50),
                                number="PO-S13R", order_date=VD)
    production.issue_material(db, order_id=o.id, reservation_id=o.reservations[0].id, qty=D(50),
                              voucher_date=VD)                    # issue voucher posted (IN_PROGRESS)
    db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):     # cancel reverses the issue voucher -> gated
        production.cancel_order(db, order_id=o.id, voucher_date=VD)
    db.rollback()
    assert _snapshot(db, cid) == base


# ----------------------------- 6. Isolation (this layer) --------------------

def test_isolation_second_company_unaffected(db, company):
    cid = company.id
    _enable(db, cid); h = seed_manufacturing_demo(db, cid); db.commit()
    b = Company(code="S13B", name="S13 Co B", state_code="29", currency="INR")
    db.add(b); db.flush()
    # company A enabled + seeded; B has no gate row -> B blocked, and A's receipt attempt while A is
    # disabled does not touch B.
    _disable(db, cid); db.commit()
    assert gate.is_posting_enabled(db, b.id) is False
    with pytest.raises(gate.PostingDisabledError):
        gate.require_posting_enabled(db, b.id)
    base_b = _snapshot(db, b.id)
    with pytest.raises(gate.PostingDisabledError):
        banking.customer_receipt(db, company_id=cid, bank_account_id=h["bank_account_id"],
                                 customer_id=h["customer_id"], amount=D(500), vdate=VD, ref="X")
    db.rollback()
    assert _snapshot(db, b.id) == base_b               # B wholly unaffected
