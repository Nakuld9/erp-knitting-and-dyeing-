"""Stage 7C — first-class company/factory attribution on the audit log.

Verifies record_audit populates the new structured columns (explicit args, and the
caller-provided company_id inside ``detail``), never infers factory_id, keeps the
append-only contract, retains full before/after detail, and supports per-company
querying without cross-company leakage.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select

from app.models.audit import AuditLog
from app.services.audit import record_audit


def test_explicit_company_and_factory_are_stored(db):
    cid, fid = uuid.uuid4(), uuid.uuid4()
    row = record_audit(db, action="POST", entity="voucher", entity_id="v1",
                       actor_id=uuid.uuid4(), company_id=cid, factory_id=fid,
                       detail={"before": {"status": "DRAFT"}, "after": {"status": "POSTED"}})
    db.flush()
    assert row.company_id == cid and row.factory_id == fid
    assert '"before"' in row.detail and '"after"' in row.detail   # before/after preserved


def test_company_id_falls_back_to_detail_but_factory_is_not_inferred(db):
    cid = uuid.uuid4()
    # caller put company_id in detail (its own value) and NO factory anywhere
    row = record_audit(db, action="CREATE", entity="trading_purchase_return",
                       entity_id="r1", detail={"company_id": str(cid), "return_number": "PR-1"})
    db.flush()
    assert row.company_id == cid          # taken from caller-provided detail
    assert row.factory_id is None          # never guessed


def test_factory_from_detail_only_when_present(db):
    cid, fid = uuid.uuid4(), uuid.uuid4()
    row = record_audit(db, action="UPDATE", entity="dispatch", entity_id="d1",
                       detail={"company_id": str(cid), "factory_id": str(fid)})
    db.flush()
    assert row.company_id == cid and row.factory_id == fid


def test_missing_attribution_stays_null_not_fabricated(db):
    row = record_audit(db, action="LOGIN", entity="user", entity_id="u1")
    db.flush()
    assert row.company_id is None and row.factory_id is None


def test_per_company_query_has_no_cross_company_leak(db):
    a, b = uuid.uuid4(), uuid.uuid4()
    record_audit(db, action="POST", entity="voucher", entity_id="a1", company_id=a)
    record_audit(db, action="POST", entity="voucher", entity_id="a2", company_id=a)
    record_audit(db, action="POST", entity="voucher", entity_id="b1", company_id=b)
    db.flush()
    rows_a = db.execute(select(AuditLog).where(AuditLog.company_id == a)).scalars().all()
    rows_b = db.execute(select(AuditLog).where(AuditLog.company_id == b)).scalars().all()
    assert {r.entity_id for r in rows_a} == {"a1", "a2"}
    assert {r.entity_id for r in rows_b} == {"b1"}


def test_append_only_contract_rows_are_written_not_mutated(db):
    cid = uuid.uuid4()
    r1 = record_audit(db, action="CREATE", entity="x", entity_id="1", company_id=cid)
    db.flush()
    first_id = r1.id
    r2 = record_audit(db, action="UPDATE", entity="x", entity_id="1", company_id=cid,
                      detail={"before": {"a": 1}, "after": {"a": 2}})
    db.flush()
    # a new row exists; the original is unchanged (append-only, not an in-place edit)
    assert r2.id != first_id
    rows = db.execute(select(AuditLog).where(AuditLog.entity == "x", AuditLog.entity_id == "1")
                      .order_by(AuditLog.at)).scalars().all()
    assert [r.action for r in rows] == ["CREATE", "UPDATE"]
