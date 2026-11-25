"""Stage 6F-P7 — final cutover controls (service + API, SQLite).

Covers the company cutover lifecycle + guarded transitions, the fresh-reconciliation
preflight and source-fingerprint stale-invalidation, trading/stores mapping blockers,
the immutable hash-stamped snapshot + verification, the hash-chained audit events +
verification, maker-checker go-live, authorised reopen (reusing the P5 reversal) with
preserved history/snapshots, company isolation, and the no-posting guarantee (preflight
+ snapshot create no stock/voucher/roll/lot).
"""
from __future__ import annotations

import datetime as _dt
import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models.accounting import JournalLine, Voucher
from app.models.core import Company
from app.models.hybrid import WarehouseCategory
from app.models.inventory import InventoryTransaction, ItemType, StockLayer
from app.models.jobwork import JobWorkIssue
from app.models.manufacturing import FabricRoll
from app.models.masters import Warehouse, YarnLot
from app.models.opening_cutover import (
    CutoverStatus, OpeningCutover, OpeningCutoverEvent, OpeningCutoverSnapshot,
)
from app.models.opening_financial import CaDecisionStatus, OpeningCaDecision
from app.services import opening as batch_svc
from app.services import opening_cutover as cut

ED = date(2026, 11, 15)
A, B = uuid.uuid4(), uuid.uuid4()   # two distinct actors (maker / checker)


@pytest.fixture()
def co(db, company):
    return company


def _wh(db, cid, cat):
    w = Warehouse(company_id=cid, code=cat[:6], name=cat, category=cat)
    db.add(w); db.flush()
    return w


def _layer(db, cid, item_type, value, wh_id):
    db.add(StockLayer(company_id=cid, item_type=item_type, item_id=uuid.uuid4(),
                      qty_in=Decimal("1"), qty_remaining=Decimal("1"), unit_cost=Decimal("1"),
                      value_remaining=Decimal(str(value)), warehouse_id=wh_id,
                      received_at=_dt.datetime.now(_dt.timezone.utc)))
    db.flush()


def _reach_ready(db, cid):
    """Drive an empty (trivially-reconciled) company to CA_APPROVAL_PENDING."""
    cut.start_preparation(db, cid, actor=A)
    res = cut.run_preflight(db, cid, effective_date=ED, actor=A)
    return res


# ------------------------------ lifecycle -----------------------------------

def test_create_one_per_company(db, co):
    c1 = cut.get_or_create(db, co.id, actor=A)
    c2 = cut.get_or_create(db, co.id, actor=A)
    assert c1.id == c2.id
    assert db.execute(select(func.count()).select_from(OpeningCutover).where(
        OpeningCutover.company_id == co.id)).scalar() == 1
    assert c1.status == CutoverStatus.NOT_READY.value


def test_invalid_transition_rejected(db, co):
    cut.get_or_create(db, co.id, actor=A)
    # cannot authorise straight from NOT_READY
    with pytest.raises(cut.OpeningCutoverStateError):
        cut.authorise_cutover(db, co.id, actor=A)


def test_full_happy_path_to_live(db, co):
    res = _reach_ready(db, co.id)
    assert res["overall"] == "READY", res
    c = cut._require(db, co.id)
    assert c.status == CutoverStatus.CA_APPROVAL_PENDING.value
    cut.record_ca_approval(db, co.id, approval_reference="CA-SIGN-2026-01", actor=A)
    cut.authorise_cutover(db, co.id, actor=A)
    assert cut._require(db, co.id).status == CutoverStatus.READY_FOR_CUTOVER.value
    cut.start_cutover(db, co.id, actor=A)
    c = cut.complete_cutover(db, co.id, actor=A)
    assert c.status == CutoverStatus.CUTOVER_COMPLETED.value and c.last_snapshot_id
    # go-live maker-checker: same actor rejected, different actor allowed
    with pytest.raises(cut.OpeningCutoverStateError):
        cut.go_live(db, co.id, actor=A)
    c = cut.go_live(db, co.id, actor=B)
    assert c.status == CutoverStatus.LIVE.value and c.go_live_at is not None


def test_authorise_requires_ca_reference(db, co):
    _reach_ready(db, co.id)
    with pytest.raises(cut.OpeningCutoverError):
        cut.authorise_cutover(db, co.id, actor=A)   # no CA reference recorded


# ------------------------------ preflight gates -----------------------------

def test_preflight_blocks_on_discrepancy(db, co):
    ys = _wh(db, co.id, WarehouseCategory.YARN_STORE.value)
    _layer(db, co.id, ItemType.YARN.value, 1000, ys.id)   # stock but GL 0 -> discrepancy
    cut.start_preparation(db, co.id, actor=A)
    res = cut.run_preflight(db, co.id, effective_date=ED, actor=A)
    assert res["overall"] == "BLOCKED"
    assert res["fresh_discrepancies"] >= 1
    assert cut._require(db, co.id).status == CutoverStatus.CUTOVER_BLOCKED.value


def test_preflight_blocks_on_missing_trading_mapping(db, co):
    tr = _wh(db, co.id, WarehouseCategory.TRADING.value)
    _layer(db, co.id, ItemType.TRADING_FABRIC.value, 2000, tr.id)
    cut.start_preparation(db, co.id, actor=A)
    res = cut.run_preflight(db, co.id, effective_date=ED, actor=A)
    assert res["overall"] in ("BLOCKED", "INCOMPLETE")
    assert res["mapping_blockers"] or res["reconciliation_incomplete"]


def test_preflight_blocks_on_pending_ca(db, co):
    db.add(OpeningCaDecision(company_id=co.id, batch_id=_batch(db, co.id).id,
                             decision_key="k1", title="t", is_required=True,
                             status=CaDecisionStatus.PENDING.value))
    db.flush()
    cut.start_preparation(db, co.id, actor=A)
    res = cut.run_preflight(db, co.id, effective_date=ED, actor=A)
    assert res["overall"] == "BLOCKED" and res["pending_ca_decisions"] >= 1


def test_preflight_blocks_on_unapproved_batch(db, co):
    _batch(db, co.id)   # DRAFT batch
    cut.start_preparation(db, co.id, actor=A)
    res = cut.run_preflight(db, co.id, effective_date=ED, actor=A)
    assert res["overall"] == "BLOCKED"
    assert res["required_batches"]["issues"]


def _batch(db, cid):
    return batch_svc.create_batch(db, cid, batch_type="GL_BALANCES", effective_date=ED,
                                  created_by=A)


# --------------------------- stale fingerprint ------------------------------

def test_stale_data_invalidates_readiness(db, co):
    _reach_ready(db, co.id)
    cut.record_ca_approval(db, co.id, approval_reference="CA-1", actor=A)
    # change source data AFTER preflight passed
    ys = _wh(db, co.id, WarehouseCategory.YARN_STORE.value)
    _layer(db, co.id, ItemType.YARN.value, 500, ys.id)
    with pytest.raises(cut.OpeningCutoverStateError):
        cut.authorise_cutover(db, co.id, actor=A)   # fingerprint changed -> blocked
    assert cut._require(db, co.id).status == CutoverStatus.CUTOVER_BLOCKED.value


# ------------------------------- snapshot -----------------------------------

def _complete(db, cid):
    _reach_ready(db, cid)
    cut.record_ca_approval(db, cid, approval_reference="CA-1", actor=A)
    cut.authorise_cutover(db, cid, actor=A)
    cut.start_cutover(db, cid, actor=A)
    return cut.complete_cutover(db, cid, actor=A)


def test_snapshot_immutable_and_verifiable(db, co):
    c = _complete(db, co.id)
    snap = cut.get_snapshot(db, co.id)
    assert snap is not None and snap.version == 1
    assert cut.verify_snapshot(db, co.id, snap.id)["result"] == "VALID"
    # tamper the stored content -> verification fails
    snap.content = snap.content.replace("0.00", "9.99", 1)
    db.flush()
    assert cut.verify_snapshot(db, co.id, snap.id)["result"] == "INVALID"


def test_snapshot_deterministic_hash(db, co):
    content1 = cut._build_snapshot_content(db, co.id, ED, None)
    content2 = cut._build_snapshot_content(db, co.id, ED, None)
    assert cut._sha(cut._canonical(content1)) == cut._sha(cut._canonical(content2))


# ------------------------------ event chain ---------------------------------

def test_event_chain_valid_and_tamper_detected(db, co):
    _complete(db, co.id)
    c = cut._require(db, co.id)
    res = cut.verify_event_chain(db, co.id, c.id)
    assert res["valid"] is True and res["event_count"] >= 6
    # tamper one event's payload -> chain detects it
    evt = db.execute(select(OpeningCutoverEvent).where(
        OpeningCutoverEvent.cutover_id == c.id).order_by(OpeningCutoverEvent.seq)).scalars().all()[2]
    evt.payload = evt.payload.replace("PREFLIGHT", "TAMPERED")
    db.flush()
    assert cut.verify_event_chain(db, co.id, c.id)["valid"] is False


# ------------------------------- reopen -------------------------------------

def test_reopen_preserves_history_and_versions_snapshot(db, co):
    _complete(db, co.id)
    c = cut.go_live(db, co.id, actor=B)
    assert c.status == CutoverStatus.LIVE.value
    v1 = cut.get_snapshot(db, co.id).id
    c = cut.reopen_cutover(db, co.id, reason="auditor found a mis-keyed AR invoice", actor=A)
    assert c.status == CutoverStatus.PREPARATION.value and c.lifecycle_version == 2
    # original snapshot retained
    assert db.get(OpeningCutoverSnapshot, v1) is not None
    # re-run to a new completion -> new snapshot version linked to the first
    cut.run_preflight(db, co.id, effective_date=ED, actor=A)
    cut.record_ca_approval(db, co.id, approval_reference="CA-2", actor=A)
    cut.authorise_cutover(db, co.id, actor=A)
    cut.start_cutover(db, co.id, actor=A)
    cut.complete_cutover(db, co.id, actor=A)
    snaps = cut.list_snapshots(db, co.id)
    assert [s.version for s in snaps] == [1, 2]
    assert snaps[1].previous_snapshot_id == v1


def test_reopen_requires_reason(db, co):
    _complete(db, co.id)
    with pytest.raises(cut.OpeningCutoverError):
        cut.reopen_cutover(db, co.id, reason="  ", actor=A)


# ------------------------------ no-posting ----------------------------------

def _counts(db, cid):
    def c(model):
        return db.execute(select(func.count()).select_from(model).where(
            model.company_id == cid)).scalar()
    return {"stock": c(StockLayer), "inv_txn": c(InventoryTransaction), "roll": c(FabricRoll),
            "lot": c(YarnLot), "jobwork": c(JobWorkIssue), "voucher": c(Voucher),
            "journal": db.execute(select(func.count()).select_from(JournalLine).join(
                Voucher, Voucher.id == JournalLine.voucher_id).where(
                Voucher.company_id == cid)).scalar()}


def test_preflight_and_snapshot_create_no_postings(db, co):
    before = _counts(db, co.id)
    _complete(db, co.id)             # prepare -> preflight -> authorise -> start -> complete(snapshot)
    cut.go_live(db, co.id, actor=B)
    after = _counts(db, co.id)
    assert before == after            # no stock / voucher / roll / lot / jobwork created


# ------------------------------ isolation -----------------------------------

def test_company_isolation(db, co):
    other = Company(code="OTHR", name="Other")
    db.add(other); db.flush()
    cut.get_or_create(db, co.id, actor=A)
    assert cut._get_cutover(db, other.id) is None
    # other company's own cutover is independent
    oc = cut.get_or_create(db, other.id, actor=A)
    assert oc.company_id == other.id and oc.id != cut._require(db, co.id).id


# --------------------------------- API --------------------------------------

def test_api_lifecycle_and_verify(client, db, company, auth_headers):
    h = auth_headers
    assert client.post("/api/opening/cutover", headers=h).status_code == 201
    assert client.post("/api/opening/cutover/prepare", headers=h).status_code == 200
    r = client.post("/api/opening/cutover/preflight", headers=h, json={"effective_date": ED.isoformat()})
    assert r.status_code == 200 and r.json()["overall"] == "READY", r.text
    assert client.post("/api/opening/cutover/ca-approval", headers=h,
                       json={"approval_reference": "CA-API-1"}).status_code == 200
    assert client.post("/api/opening/cutover/authorise", headers=h).status_code == 200
    assert client.post("/api/opening/cutover/start", headers=h).status_code == 200
    rc = client.post("/api/opening/cutover/complete", headers=h)
    assert rc.status_code == 200 and rc.json()["status"] == "CUTOVER_COMPLETED"
    ev = client.get("/api/opening/cutover/events/verify", headers=h)
    assert ev.status_code == 200 and ev.json()["valid"] is True
    # go-live by the SAME admin user is blocked by maker-checker
    assert client.post("/api/opening/cutover/go-live", headers=h).status_code == 409
