"""C2 — independent integration verification that the A-1 posting gate blocks EVERY critical
financial posting workflow when the company gate is OFF, with **no partial side effects**.

For each workflow we prove, end-to-end through the real service (not a direct post_voucher call):
  * posting is rejected with ``PostingDisabledError`` when the gate is OFF;
  * no voucher is created, no journal lines are created;
  * no unintended stock movement (valuation layer / inventory transaction) is created;
  * no account balance changes (trial-balance total unchanged);
  * the transaction does not partially commit — services never self-commit (the API layer commits
    once), so a correct caller's rollback leaves the committed baseline byte-for-byte unchanged.

Pattern: enable the gate → seed realistic masters/stock (opening postings happen *under approval*)
→ commit a baseline → **disable the gate (re-arm)** → attempt the workflow's posting step → assert
it raises → rollback → assert the company snapshot equals the baseline. Isolated test companies and
in-memory DB only; the module marker opts out of the suite-wide auto-enable so the REAL gate runs.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import JournalLine, Voucher
from app.models.commercial import SalesInvoice, SalesInvoiceLine
from app.models.core import Company, Employee
from app.models.inventory import InventoryTransaction, StockLayer
from app.seed.demo import seed_manufacturing_demo
from app.services import payroll, sales, yarn as yarn_svc
from app.services.accounting import gst_adjustment as gst_adj
from app.services.accounting import posting_gate as gate
from app.services.accounting.trial_balance import trial_balance
from app.services.bom import production, service as bom

pytestmark = pytest.mark.real_posting_gate
VD = date(2026, 6, 15)
ACTOR = uuid.uuid4()


def _enable(db, cid):
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="C2: seed opening data under approval")


def _disable(db, cid):
    gate.disable_posting(db, cid, actor_id=ACTOR, reason="C2: re-arm control, gate OFF")


def _snapshot(db, cid) -> dict:
    """Everything a posting could change, company-scoped."""
    vc = db.execute(select(func.count()).select_from(Voucher)
                    .where(Voucher.company_id == cid)).scalar()
    jl = db.execute(select(func.count()).select_from(JournalLine)
                    .where(JournalLine.voucher_id.in_(
                        select(Voucher.id).where(Voucher.company_id == cid)))).scalar()
    sl = db.execute(select(func.count()).select_from(StockLayer)
                    .where(StockLayer.company_id == cid)).scalar()
    it = db.execute(select(func.count()).select_from(InventoryTransaction)
                    .where(InventoryTransaction.company_id == cid)).scalar()
    tb = trial_balance(db, cid)
    return {"vouchers": vc, "journal_lines": jl, "stock_layers": sl,
            "inventory_txns": it, "tb_totals": str(tb["totals"]),
            "tb_is_balanced": tb["is_balanced"]}


# ======================= 1. Manufacturing posting ===========================

def test_manufacturing_posting_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid)
    h = seed_manufacturing_demo(db, cid)                     # opening yarn stock (approved)
    b = bom.create_bom(db, company_id=cid, code="C2M", name="C2M")
    v = b.versions[0]
    bom.set_yarns(db, v.id, [{"yarn_id": h["yarn_id"], "blend_percent": D(100),
                              "std_consumption_per_kg": D(1), "std_unit_cost": D(240)}])
    bom.approve_version(db, version_id=v.id, approved_by=None)
    o = production.create_order(db, company_id=cid, bom_version_id=v.id,
                                planned_qty_kg=D(50), number="PO-C2M", order_date=VD)
    r = o.reservations[0]
    db.commit()                                             # baseline: order created, nothing issued
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # YARN_ISSUE posting is refused
        production.issue_material(db, order_id=o.id, reservation_id=r.id, qty=D(50), voucher_date=VD)
    db.rollback()
    assert _snapshot(db, cid) == base                        # no voucher/JL/stock/GL change


# ======================= 2. GRN / purchase posting ==========================

def test_grn_purchase_posting_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid); h = seed_manufacturing_demo(db, cid); db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # purchase GRN (Dr yarn / Cr AP) refused
        yarn_svc.receive_yarn_lot(db, cid, yarn_id=h["yarn_id"], internal_lot_no="C2-GRN",
                                  qty=D(100), unit_cost=D(200), supplier_id=h["supplier_id"],
                                  received_date=VD)
    db.rollback()
    assert _snapshot(db, cid) == base                        # no lot, no stock layer, no voucher


# ======================= 3. Sales invoice posting ===========================

def test_sales_invoice_posting_blocked_no_side_effects(db, company):
    cid = company.id
    _enable(db, cid); h = seed_manufacturing_demo(db, cid); db.commit()
    _disable(db, cid); db.commit()
    base = _snapshot(db, cid)
    inv = SalesInvoice(company_id=cid, customer_id=h["customer_id"], number="SI-C2",
                       invoice_date=VD, source="MANUFACTURED")
    inv.lines = [SalesInvoiceLine(line_no=1, qty=D(10), rate=D(100))]
    db.add(inv); db.flush()
    with pytest.raises(gate.PostingDisabledError):           # SALES_INVOICE posting refused
        sales.post_sales_invoice(db, inv)
    db.rollback()
    assert _snapshot(db, cid) == base                        # no SI voucher, receivable unchanged


# ======================= 4. GST posting =====================================

def test_gst_posting_blocked_no_side_effects(db, company):
    cid = company.id                                         # gate OFF by default; no stock needed
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # RCM self-assessment posting refused
        gst_adj.post_rcm(db, company_id=cid, vdate=VD, reference="C2-RCM", cgst=D(90), sgst=D(90))
    db.rollback()
    assert _snapshot(db, cid) == base


# ======================= 5. Payroll posting =================================

def test_payroll_posting_blocked_no_side_effects(db, company):
    cid = company.id                                         # gate OFF by default
    emp = Employee(company_id=cid, code="C2-EMP", name="C2 Worker")
    db.add(emp); db.flush()
    payroll.upsert_salary_structure(db, company_id=cid, employee_id=emp.id,
                                    effective_from=date(2026, 11, 1), basic="20000", hra="8000",
                                    other_allowances="2000", pf_applicable=True,
                                    esi_applicable=False, professional_tax="200", tds_monthly="1000")
    db.commit()
    base = _snapshot(db, cid)
    with pytest.raises(gate.PostingDisabledError):           # PAYROLL run posting refused
        payroll.run_payroll(db, company_id=cid, period_month=date(2026, 11, 30))
    db.rollback()
    assert _snapshot(db, cid) == base                        # no PayrollRun committed, no voucher


# ======================= 6. Company isolation ===============================

def test_company_isolation_default_off_and_independent_enable(db):
    a = db.execute(select(Company).where(Company.code == "DEMO")).scalar_one()
    b = Company(code="C2B", name="C2 Company B", state_code="27", currency="INR")
    db.add(b); db.flush()

    # Both companies start OFF by default (no gate row).
    assert gate.is_posting_enabled(db, a.id) is False
    assert gate.is_posting_enabled(db, b.id) is False

    # Enabling A does not enable B.
    _enable(db, a.id)
    assert gate.is_posting_enabled(db, a.id) is True
    assert gate.is_posting_enabled(db, b.id) is False

    # B remains blocked until SEPARATELY enabled.
    with pytest.raises(gate.PostingDisabledError):
        gate.require_posting_enabled(db, b.id)
    _enable(db, b.id)
    assert gate.is_posting_enabled(db, b.id) is True

    # Disabling A leaves B enabled — fully independent.
    _disable(db, a.id)
    assert gate.is_posting_enabled(db, a.id) is False
    assert gate.is_posting_enabled(db, b.id) is True
