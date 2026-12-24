"""Stage 15 — PostgreSQL-specific verification that needs REAL separate connections (MVCC):
posting-gate OFF leaves no committed partial write, GSTIN snapshot persists across connections,
concurrent GSTIN selection, and gate-disable-then-post. Skipped unless running against PostgreSQL
(SQLite's shared in-memory connection cannot demonstrate cross-connection commit semantics).

Marker ``real_posting_gate`` opts out of the suite-wide gate auto-enable so the genuine gate runs.
Isolated test company + disposable PG database only; no real company enabled; the gate is not weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.core.database import SessionLocal, engine
from app.models.accounting import Voucher, VoucherType
from app.models.commercial import SalesInvoice, SalesInvoiceLine
from app.models.masters import Customer, TaxCode
from app.models.tenancy import GSTRegistration
from app.services import sales
from app.services.accounting import posting_engine as pe
from app.services.accounting import posting_gate as gate

_IS_PG = engine.dialect.name == "postgresql"
pytestmark = [pytest.mark.real_posting_gate,
              pytest.mark.skipif(not _IS_PG, reason="PostgreSQL-only (needs real separate connections)")]
VD = date(2026, 6, 15)
A = uuid.uuid4()


def _vcount(session, cid):
    return session.execute(select(func.count()).select_from(Voucher)
                           .where(Voucher.company_id == cid)).scalar()


def _vt(db):
    return db.execute(select(VoucherType.code)).scalars().first()


def _req(cid, vt, ref):
    return pe.PostingRequest(company_id=cid, voucher_type_code=vt, voucher_date=VD,
                             posting_reference=ref, narration="pg gate test",
                             lines=[pe.PostingLine("1020", debit=100), pe.PostingLine("3010", credit=100)])


def _reg(db, cid, gstin, state, *, active=True):
    g = GSTRegistration(company_id=cid, gstin=gstin, state_code=state, is_active=active)
    db.add(g); db.flush()
    return g


# ---- 2. gate OFF: no committed partial write (verified on a SECOND connection) -------------

def test_gate_off_no_committed_write_second_connection(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=A, reason="seed"); db.commit()
    gate.disable_posting(db, cid, actor_id=A, reason="arm off"); db.commit()
    s2 = SessionLocal()
    base = _vcount(s2, cid); s2.close()
    with pytest.raises(gate.PostingDisabledError):
        pe.post_voucher(db, _req(cid, _vt(db), "PG-OFF-1"))
    db.rollback()
    s3 = SessionLocal()
    after = _vcount(s3, cid); s3.close()
    assert after == base                                   # no committed voucher on real PG MVCC


# ---- 3. concurrent posting vs gate disable (deterministic ordering) -------------------------

def test_disable_committed_in_other_session_blocks_post(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=A, reason="on"); db.commit()
    # another connection disables + commits
    s2 = SessionLocal()
    gate.disable_posting(s2, cid, actor_id=A, reason="other session off"); s2.commit(); s2.close()
    # this session (READ COMMITTED) now sees the committed disable and is blocked
    with pytest.raises(gate.PostingDisabledError):
        pe.post_voucher(db, _req(cid, _vt(db), "PG-RACE-1"))
    db.rollback()


# ---- 7 & 8. GSTIN selection + snapshot persistence across connections -----------------------

def _invoice(db, cid, cust, tc, reg, number):
    inv = SalesInvoice(company_id=cid, customer_id=cust.id, number=number, invoice_date=VD,
                       source="MANUFACTURED", gst_registration_id=reg.id if reg else None)
    inv.lines = [SalesInvoiceLine(line_no=1, qty=D(10), rate=D(100), tax_code_id=tc.id)]
    db.add(inv); db.flush()
    return inv


def test_gstin_snapshot_persists_across_connections(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=A, reason="post");
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    cust = Customer(company_id=cid, code="C-PG", name="PG Cust", state_code="27")
    tc = TaxCode(company_id=cid, code="GST18", name="GST18", cgst_rate=9, sgst_rate=9, igst_rate=18)
    db.add_all([cust, tc]); db.flush()
    inv = _invoice(db, cid, cust, tc, reg, "SI-PG-SNAP")
    sales.post_sales_invoice(db, inv)
    db.commit()
    inv_id = inv.id
    # deactivate the registration AFTER posting, commit — the posted invoice's snapshot must not move
    from app.services import gst_registration as gstreg
    gstreg.set_active(db, reg.id, active=False, actor_id=A); db.commit()
    # read the posted invoice on a SECOND connection: snapshot is intact + committed
    s2 = SessionLocal()
    got = s2.get(SalesInvoice, inv_id)
    assert got.seller_gstin == "27AAAAA0000A1Z5" and got.seller_state_code == "27"
    s2.close()


def test_concurrent_gstin_selection_two_sessions(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=A, reason="post");
    reg27 = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    reg24 = _reg(db, cid, "24AAAAA0000A1Z5", "24")
    cust = Customer(company_id=cid, code="C-PG2", name="PG Cust2", state_code="27")
    tc = TaxCode(company_id=cid, code="GST18", name="GST18", cgst_rate=9, sgst_rate=9, igst_rate=18)
    db.add_all([cust, tc]); db.commit()
    # session 1 posts under GSTIN 27
    sales.post_sales_invoice(db, _invoice(db, cid, cust, tc, reg27, "SI-PG-A")); db.commit()
    # session 2 (separate connection) posts under GSTIN 24
    s2 = SessionLocal()
    cust2 = s2.get(Customer, cust.id); tc2 = s2.get(TaxCode, tc.id); reg24b = s2.get(GSTRegistration, reg24.id)
    sales.post_sales_invoice(s2, _invoice(s2, cid, cust2, tc2, reg24b, "SI-PG-B")); s2.commit(); s2.close()
    # a third connection sees both, with distinct persisted snapshots
    s3 = SessionLocal()
    rows = {r.number: r for r in s3.execute(select(SalesInvoice).where(
        SalesInvoice.company_id == cid, SalesInvoice.number.in_(["SI-PG-A", "SI-PG-B"]))).scalars()}
    assert rows["SI-PG-A"].seller_gstin == "27AAAAA0000A1Z5"
    assert rows["SI-PG-B"].seller_gstin == "24AAAAA0000A1Z5"
    s3.close()
