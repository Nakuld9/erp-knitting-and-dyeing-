"""Stage 19 Part B — intercompany saga gate-OFF harness.

The cross-database inter-company saga (`post_intercompany_saga`) posts a seller leg in company A and a
buyer leg in company B, each through the central posting engine, with saga status transitions and
compensation. In this harness both companies live in one control database (the router falls back to it,
as in the existing `test_intercompany_saga.py`), which exercises the saga LOGIC with the REAL A-1 gate
per company. A true two-PostgreSQL-database run is addressed in the PG verification report.

Verifies with the A-1 gate OFF: gate OFF in seller -> saga FAILED, nothing committed; gate OFF in buyer
only -> seller leg posts then is COMPENSATED (reversed) -> net zero, no buyer voucher; both enabled ->
COMPLETED and idempotent (duplicate prevention); cross-company gate isolation; both ledgers reconcile.

Marker opts out of the suite-wide gate auto-enable so the genuine gate runs. Isolated test companies;
no real company enabled; the gate is never weakened; `require_live_flag=False` only bypasses the
intercompany *production* flag (separate from A-1), exactly as the existing saga tests do.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.models.accounting import Voucher
from app.models.core import Company
from app.models.tenancy import IntercompanyAccountMapping, IntercompanyTxn, IntercompanyTxnStatus
from app.seed.seed import seed_chart_of_accounts, seed_periods
from app.services.accounting import intercompany_saga as saga
from app.services.accounting import posting_gate as gate
from app.services.accounting.intercompany_saga import IntercompanySagaError
from app.services.accounting.posting_rules import seed_default_posting_rules

pytestmark = pytest.mark.real_posting_gate
VD = date(2026, 6, 15)
ACTOR = uuid.uuid4()


def _seed_company(db, code):
    c = Company(code=code, name=code, state_code="03", currency="INR")
    db.add(c); db.flush()
    seed_chart_of_accounts(db, c); seed_default_posting_rules(db, c.id); seed_periods(db, c, 2026)
    db.commit()
    return c


def _setup(db):
    """Two companies with reciprocal intercompany mappings. A-1 gate OFF for both by default."""
    a = db.execute(select(Company).where(Company.code == "DEMO")).scalar_one()
    b = _seed_company(db, "ICGB")

    def acc(cid, code):
        from app.models.accounting import ChartOfAccount
        return db.execute(select(ChartOfAccount).where(
            ChartOfAccount.company_id == cid, ChartOfAccount.code == code)).scalar_one().id
    for (x, y) in [(a, b), (b, a)]:
        db.add(IntercompanyAccountMapping(
            company_id=x.id, counterparty_company_id=y.id,
            due_from_account_id=acc(x.id, "1050"), due_to_account_id=acc(x.id, "2070"),
            due_from_account_code="1050", due_to_account_code="2070", is_approved=True))
    db.commit()
    return a, b


def _vcount(db, cid, ref=None):
    q = select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)
    if ref is not None:
        q = q.where(Voucher.posting_reference == ref)
    return db.execute(q).scalar()


def _run(db, a, b, key):
    return saga.post_intercompany_saga(db, seller_company_id=a.id, buyer_company_id=b.id,
                                       taxable=D(100000), idempotency_key=key, voucher_date=VD,
                                       require_live_flag=False)


def _enable(db, cid):
    gate.enable_posting(db, cid, actor_id=ACTOR, reason="IC leg")


# ---- gate OFF in seller: saga FAILED, nothing committed --------------------

def test_seller_gate_off_saga_fails_no_commit(db):
    a, b = _setup(db)                                # both gates OFF
    with pytest.raises(IntercompanySagaError):
        _run(db, a, b, "ICG-SELLOFF")
    db.commit()
    txn = db.execute(select(IntercompanyTxn).where(
        IntercompanyTxn.idempotency_key == "ICG-SELLOFF")).scalar_one()
    assert IntercompanyTxnStatus(txn.status) == IntercompanyTxnStatus.FAILED
    assert _vcount(db, a.id, "ICSAGA:ICG-SELLOFF:SELL") == 0       # no seller voucher
    assert _vcount(db, b.id, "ICSAGA:ICG-SELLOFF:BUY") == 0        # no buyer voucher


# ---- gate OFF in buyer only: seller posts then compensates -----------------

def test_buyer_gate_off_compensates_seller(db):
    a, b = _setup(db)
    _enable(db, a.id); db.commit()                   # seller ON, buyer OFF
    with pytest.raises(IntercompanySagaError):
        _run(db, a, b, "ICG-BUYOFF")
    db.commit()
    txn = db.execute(select(IntercompanyTxn).where(
        IntercompanyTxn.idempotency_key == "ICG-BUYOFF")).scalar_one()
    assert IntercompanyTxnStatus(txn.status) == IntercompanyTxnStatus.COMPENSATED
    sell = db.execute(select(Voucher).where(Voucher.company_id == a.id,
           Voucher.posting_reference == "ICSAGA:ICG-BUYOFF:SELL")).scalar_one()
    rev = db.execute(select(Voucher).where(Voucher.company_id == a.id,
          Voucher.posting_reference == "ICSAGA:ICG-BUYOFF:SELL-REV")).scalar_one()
    assert sell.total_debit == rev.total_credit      # seller leg reversed -> net zero (reconciled)
    assert _vcount(db, b.id, "ICSAGA:ICG-BUYOFF:BUY") == 0         # no buyer voucher committed


# ---- both enabled: COMPLETED + idempotent (duplicate prevention) -----------

def test_both_enabled_completes_and_idempotent(db):
    a, b = _setup(db)
    _enable(db, a.id); _enable(db, b.id); db.commit()
    t1 = _run(db, a, b, "ICG-OK"); db.commit()
    assert IntercompanyTxnStatus(t1.status) == IntercompanyTxnStatus.COMPLETED
    t2 = _run(db, a, b, "ICG-OK"); db.commit()       # retry same key
    assert t1.id == t2.id                            # idempotent: same saga, not a duplicate
    assert _vcount(db, a.id, "ICSAGA:ICG-OK:SELL") == 1
    assert _vcount(db, b.id, "ICSAGA:ICG-OK:BUY") == 1


# ---- cross-company gate isolation ------------------------------------------

def test_gate_isolation_between_companies(db):
    a, b = _setup(db)
    _enable(db, a.id); db.commit()
    assert gate.is_posting_enabled(db, a.id) is True
    assert gate.is_posting_enabled(db, b.id) is False    # enabling A did not enable B
    with pytest.raises(gate.PostingDisabledError):
        gate.require_posting_enabled(db, b.id)
