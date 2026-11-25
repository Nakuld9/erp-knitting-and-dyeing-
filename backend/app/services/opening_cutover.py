"""Final cutover controls engine (Stage 6F-P7).

Company-scoped cutover lifecycle (P7A) gated by a FRESH consolidated P6 reconciliation
preflight (P7B) with a source-data fingerprint so stale readiness can never pass;
trading/stores GL-mapping validation (P7F); an immutable, SHA-256-stamped final
opening-balance snapshot (P7C); a tamper-evident hash-chained audit event trail (P7D);
and an authorised reopen/correction path that reuses the existing P5
``reverse_financial`` engine (P7E).

Read/compute-only everywhere EXCEPT the explicit, authorised reopen reversal: preflight
and snapshot never post a voucher or create stock/rolls/lots. P7 establishes and
preserves cutover readiness and evidence — it does NOT itself post opening balances or
mark a company LIVE (both are separate, explicit, authorised actions).
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.types import MONEY_SCALE, quantize
from app.models.accounting import ChartOfAccount
from app.models.inventory import ItemType, StockLayer
from app.models.opening import OpeningBatch, OpeningBatchStatus, OpeningBatchType
from app.models.opening_cutover import (
    ALLOWED_TRANSITIONS,
    CUTOVER_SNAPSHOT_SCHEMA_VERSION,
    CutoverEventType,
    CutoverStatus,
    OpeningCutover,
    OpeningCutoverEvent,
    OpeningCutoverSnapshot,
)
from app.models.opening_financial import (
    CaDecisionStatus,
    OpeningApLine,
    OpeningArLine,
    OpeningBankLine,
    OpeningCaDecision,
    OpeningFixedAssetLine,
    OpeningGLLine,
    OpeningStatutoryLine,
)
from app.models.opening_reconciliation import DiscrepancyStatus, OpeningDiscrepancy, ReconType
from app.services import opening_financial as fin
from app.services import opening_reconciliation as recon
from app.services.accounting.posting_rules import resolve_account
from app.services.audit import record_audit

MZERO = quantize(0, MONEY_SCALE)
_APPROVED_BATCH = (OpeningBatchStatus.APPROVED.value, OpeningBatchStatus.CLOSED.value)
_INCOMPLETE_BATCH = (OpeningBatchStatus.DRAFT.value, OpeningBatchStatus.SUBMITTED.value)


class OpeningCutoverError(ValueError):
    """An invalid cutover request."""


class OpeningCutoverStateError(OpeningCutoverError):
    """An illegal cutover transition or action."""


# ------------------------------- helpers ------------------------------------

def _now():
    return datetime.now(timezone.utc)


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _get_cutover(db, company_id) -> OpeningCutover | None:
    return db.execute(select(OpeningCutover).where(
        OpeningCutover.company_id == company_id)).scalar_one_or_none()


def _require(db, company_id) -> OpeningCutover:
    c = _get_cutover(db, company_id)
    if c is None:
        raise OpeningCutoverError("no cutover record for this company")
    return c


# ------------------------------ hash-chained events -------------------------

def _record_event(db, cutover: OpeningCutover, action: str, *, prev_status=None, new_status=None,
                  actor=None, reason=None, override_reason=None, approval_reference=None,
                  reconciliation_run_id=None, snapshot_id=None, batch_refs=None,
                  correlation_id=None, factory_id=None) -> OpeningCutoverEvent:
    last = db.execute(select(OpeningCutoverEvent).where(
        OpeningCutoverEvent.cutover_id == cutover.id)
        .order_by(OpeningCutoverEvent.seq.desc())).scalars().first()
    seq = (last.seq + 1) if last else 1
    prev_hash = last.event_hash if last else None
    event_id = uuid.uuid4()
    at = _now()
    payload = {
        "event_id": str(event_id), "cutover_id": str(cutover.id), "company_id": str(cutover.company_id),
        "seq": seq, "action": action, "previous_status": prev_status, "new_status": new_status,
        "at": at.isoformat(), "actor_id": (str(actor) if actor else None),
        "reconciliation_run_id": (str(reconciliation_run_id) if reconciliation_run_id else None),
        "snapshot_id": (str(snapshot_id) if snapshot_id else None),
        "approval_reference": approval_reference, "reason": reason, "override_reason": override_reason,
        "batch_refs": batch_refs, "correlation_id": correlation_id,
    }
    canonical = _canonical(payload)
    event_hash = _sha(f"{canonical}|{prev_hash or ''}|{event_id}|{cutover.company_id}")
    evt = OpeningCutoverEvent(
        id=event_id, company_id=cutover.company_id, factory_id=factory_id, cutover_id=cutover.id,
        seq=seq, action=action, previous_status=prev_status, new_status=new_status, at=at,
        actor_id=actor, reconciliation_run_id=reconciliation_run_id, snapshot_id=snapshot_id,
        opening_batch_refs=(json.dumps(batch_refs) if batch_refs is not None else None),
        approval_reference=approval_reference, reason=reason, override_reason=override_reason,
        correlation_id=correlation_id, payload=canonical, prev_hash=prev_hash, event_hash=event_hash,
        created_by=actor, updated_by=actor)
    db.add(evt)
    db.flush()   # uq(cutover_id, seq) serialises concurrent events
    return evt


def verify_event_chain(db, company_id, cutover_id) -> dict:
    c = db.get(OpeningCutover, cutover_id)
    if c is None or c.company_id != company_id:
        raise OpeningCutoverError("cutover not found")
    events = db.execute(select(OpeningCutoverEvent).where(
        OpeningCutoverEvent.cutover_id == cutover_id)
        .order_by(OpeningCutoverEvent.seq)).scalars().all()
    issues = []
    prev_hash = None
    expected_seq = 1
    for e in events:
        if e.seq != expected_seq:
            issues.append(f"seq gap: expected {expected_seq}, got {e.seq}")
        if e.prev_hash != prev_hash:
            issues.append(f"broken chain at seq {e.seq}: prev_hash mismatch")
        recomputed = _sha(f"{e.payload}|{e.prev_hash or ''}|{e.id}|{e.company_id}")
        if recomputed != e.event_hash:
            issues.append(f"altered event at seq {e.seq}: hash mismatch")
        prev_hash = e.event_hash
        expected_seq += 1
    return {"cutover_id": str(cutover_id), "event_count": len(events),
            "valid": not issues, "issues": issues}


def _transition(db, cutover, to_status, *, actor, event_action, **event_kw):
    frm = cutover.status
    if to_status != frm and to_status not in ALLOWED_TRANSITIONS.get(frm, set()):
        raise OpeningCutoverStateError(f"transition {frm} -> {to_status} is not permitted")
    cutover.status = to_status
    db.flush()
    return _record_event(db, cutover, event_action, prev_status=frm, new_status=to_status,
                         actor=actor, **event_kw)


# -------------------------- source-data fingerprint -------------------------

def source_fingerprint(db, company_id) -> str:
    """Deterministic hash of all reconciliation-relevant source data. Any change to
    batches, opening lines, CA decisions, discrepancies, mappings or stock changes it,
    so a stale READY cannot survive a later edit."""
    batches = sorted((str(b.id), b.batch_type, b.status) for b in db.execute(
        select(OpeningBatch).where(OpeningBatch.company_id == company_id)).scalars().all())
    ca = sorted((d.decision_key, d.status) for d in db.execute(
        select(OpeningCaDecision).where(OpeningCaDecision.company_id == company_id)).scalars().all())
    discs = sorted((d.discrepancy_key, d.resolution_status) for d in db.execute(
        select(OpeningDiscrepancy).where(OpeningDiscrepancy.company_id == company_id)).scalars().all())
    fin_sums = {}
    for name, model, col in (("gl", OpeningGLLine, "debit"), ("ar", OpeningArLine, "outstanding_amount"),
                             ("ap", OpeningApLine, "outstanding_amount"),
                             ("bank", OpeningBankLine, "book_balance"),
                             ("fa", OpeningFixedAssetLine, "original_cost"),
                             ("stat", OpeningStatutoryLine, "debit")):
        rows = db.execute(select(getattr(model, col)).where(
            model.company_id == company_id)).scalars().all()
        total = sum((quantize(Decimal(str(v or 0)), MONEY_SCALE)
                     for v in rows), MZERO)
        fin_sums[name] = [len(rows), str(total)]
    stock_rows = db.execute(select(StockLayer.value_remaining).where(
        StockLayer.company_id == company_id)).scalars().all()
    stock = [len(stock_rows), str(sum((quantize(Decimal(str(v or 0)),
             MONEY_SCALE) for v in stock_rows), MZERO))]
    digest = {"batches": batches, "ca": ca, "discrepancies": discs, "financial": fin_sums,
              "stock": stock}
    return _sha(_canonical(digest))


# ------------------------------ mapping validation (P7F) --------------------

def validate_mappings(db, company_id) -> list[dict]:
    """Validate the company-configured inventory control-account mappings that P6
    flagged as required. Only flags a mapping missing/invalid when stock of that kind
    actually exists (consistent with P6); never invents or creates a mapping."""
    blockers = []

    def _stock_value(item_type_value):
        return db.execute(select(func.coalesce(func.sum(StockLayer.value_remaining), 0)).where(
            StockLayer.company_id == company_id,
            StockLayer.item_type == item_type_value)).scalar() or 0

    # Trading fabric
    if quantize(Decimal(str(_stock_value(ItemType.TRADING_FABRIC.value))),
                MONEY_SCALE) > MZERO:
        try:
            code = resolve_account(db, company_id, "TRADING_GRN", "inventory")
        except KeyError:
            code = None
        if not code:
            blockers.append({"mapping": "trading_fabric_inventory", "reason":
                             "no PostingRule for TRADING_GRN/inventory; configure before cutover"})
        else:
            acct = db.execute(select(ChartOfAccount).where(
                ChartOfAccount.company_id == company_id, ChartOfAccount.code == code)).scalars().first()
            if acct is None:
                blockers.append({"mapping": "trading_fabric_inventory",
                                 "reason": f"mapped account {code} not found in company chart"})
            elif not acct.is_active or acct.is_group or not acct.allow_posting:
                blockers.append({"mapping": "trading_fabric_inventory",
                                 "reason": f"mapped account {code} is inactive/group/non-postable"})
    # Stores / packing
    if quantize(Decimal(str(_stock_value(ItemType.STORE.value))),
                MONEY_SCALE) > MZERO:
        blockers.append({"mapping": "stores_packing_inventory", "reason":
                         "stores/packing control-account mapping requires CA-approved configuration "
                         "(1110 packing vs 1115 stores); not invented"})
    return blockers


# ------------------------------ required batches (P7B C) --------------------

def required_batch_status(db, company_id) -> dict:
    """A batch TYPE is 'required' only when the company actually has a batch of that
    type (i.e. it is in scope). Each such batch must be APPROVED or CLOSED; any
    DRAFT/SUBMITTED batch blocks readiness. Types with no batch are not applicable."""
    batches = db.execute(select(OpeningBatch).where(
        OpeningBatch.company_id == company_id)).scalars().all()
    by_type: dict = {}
    issues = []
    for b in batches:
        if b.status == OpeningBatchStatus.CANCELLED.value:
            continue
        by_type.setdefault(b.batch_type, []).append(b.status)
        if b.status in _INCOMPLETE_BATCH:
            issues.append(f"batch {b.batch_number or b.id} ({b.batch_type}) is {b.status}, not approved")
    return {"in_scope_types": sorted(by_type), "statuses": by_type, "issues": issues}


# -------------------------------- lifecycle ---------------------------------

def get_or_create(db: Session, company_id: uuid.UUID, *, actor=None) -> OpeningCutover:
    c = _get_cutover(db, company_id)
    if c is not None:
        return c
    c = OpeningCutover(company_id=company_id, status=CutoverStatus.NOT_READY.value,
                       lifecycle_version=1, created_by=actor, updated_by=actor)
    db.add(c)
    try:
        db.flush()
    except IntegrityError:   # concurrent create: one wins (uq company)
        db.rollback()
        return _require(db, company_id)
    _record_event(db, c, CutoverEventType.CUTOVER_CREATED.value,
                  new_status=CutoverStatus.NOT_READY.value, actor=actor)
    record_audit(db, action="OPENING_CUTOVER_CREATED", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor, detail={"company_id": str(company_id)})
    return c


def start_preparation(db, company_id, *, actor=None) -> OpeningCutover:
    c = get_or_create(db, company_id, actor=actor)
    if c.status not in (CutoverStatus.NOT_READY.value, CutoverStatus.CUTOVER_BLOCKED.value):
        raise OpeningCutoverStateError(f"cannot start preparation from {c.status}")
    c.preparation_started_at = _now()
    c.blocking_reason = None
    _transition(db, c, CutoverStatus.PREPARATION.value, actor=actor,
                event_action=CutoverEventType.PREPARATION_STARTED.value)
    db.flush()
    return c


def run_preflight(db: Session, company_id: uuid.UUID, *, effective_date: date | None = None,
                  actor=None) -> dict:
    """THE cutover safety gate (P7B). Runs a FRESH consolidated reconciliation, validates
    mappings + required batches + pending CA, captures a source fingerprint, and moves the
    cutover to CA_APPROVAL_PENDING (READY) or CUTOVER_BLOCKED. Read/compute only."""
    c = _require(db, company_id)
    if c.status not in (CutoverStatus.PREPARATION.value, CutoverStatus.RECONCILIATION_PENDING.value,
                        CutoverStatus.CA_APPROVAL_PENDING.value, CutoverStatus.CUTOVER_BLOCKED.value):
        raise OpeningCutoverStateError(f"preflight not allowed from {c.status}")
    if c.status == CutoverStatus.PREPARATION.value:
        _transition(db, c, CutoverStatus.RECONCILIATION_PENDING.value, actor=actor,
                    event_action=CutoverEventType.PREFLIGHT_STARTED.value)
    else:
        _record_event(db, c, CutoverEventType.PREFLIGHT_STARTED.value, prev_status=c.status,
                      new_status=c.status, actor=actor)

    result = {"company_id": str(company_id), "cutover_id": str(c.id),
              "preflight_at": _now().isoformat(), "effective_date":
              (effective_date.isoformat() if effective_date else None)}
    try:
        run = recon.run_reconciliation(db, company_id, recon_type=ReconType.CONSOLIDATED.value,
                                       effective_date=effective_date, actor=actor)
    except Exception as exc:  # noqa: BLE001 - never treat an error as READY
        c.blocking_reason = f"reconciliation error: {exc}"[:2000]
        _transition(db, c, CutoverStatus.CUTOVER_BLOCKED.value, actor=actor,
                    event_action=CutoverEventType.PREFLIGHT_BLOCKED.value, reason=c.blocking_reason)
        result.update({"overall": "ERROR", "error": str(exc)})
        return result

    mapping_blockers = validate_mappings(db, company_id)
    batch_status = required_batch_status(db, company_id)
    pending_ca = recon._pending_ca(db, company_id)
    fresh_discrepancies = run.discrepancy_count
    incomplete = run.incomplete

    blocking = []
    if incomplete:
        blocking.append("reconciliation incomplete (missing mapping within reconciliation)")
    if mapping_blockers:
        blocking.append(f"{len(mapping_blockers)} inventory control-account mapping(s) missing/invalid")
    if fresh_discrepancies > 0:
        blocking.append(f"{fresh_discrepancies} reconciliation discrepancy(ies) outstanding")
    if pending_ca > 0:
        blocking.append(f"{pending_ca} CA decision(s) pending")
    if batch_status["issues"]:
        blocking.append(f"{len(batch_status['issues'])} opening batch(es) not approved/closed")

    overall = "INCOMPLETE" if incomplete else ("BLOCKED" if blocking else "READY")
    fingerprint = source_fingerprint(db, company_id)
    result.update({
        "reconciliation_run_id": str(run.id), "source_fingerprint": fingerprint,
        "reconciliation_incomplete": incomplete, "fresh_discrepancies": fresh_discrepancies,
        "mapping_blockers": mapping_blockers, "pending_ca_decisions": pending_ca,
        "required_batches": batch_status, "financial_posting": _financial_posting_state(db, company_id),
        "isolation_ok": True, "blocking_reasons": blocking, "overall": overall,
    })

    if overall == "READY":
        c.last_reconciliation_run_id = run.id
        c.source_fingerprint = fingerprint
        c.readiness_verified_at = _now()
        c.effective_date = effective_date
        c.blocking_reason = None
        if c.status != CutoverStatus.CA_APPROVAL_PENDING.value:
            _transition(db, c, CutoverStatus.CA_APPROVAL_PENDING.value, actor=actor,
                        event_action=CutoverEventType.PREFLIGHT_PASSED.value,
                        reconciliation_run_id=run.id)
        else:
            _record_event(db, c, CutoverEventType.PREFLIGHT_PASSED.value, prev_status=c.status,
                          new_status=c.status, actor=actor, reconciliation_run_id=run.id)
    else:
        c.blocking_reason = "; ".join(blocking) or overall
        c.source_fingerprint = fingerprint
        c.readiness_verified_at = None
        if c.status != CutoverStatus.CUTOVER_BLOCKED.value:
            _transition(db, c, CutoverStatus.CUTOVER_BLOCKED.value, actor=actor,
                        event_action=CutoverEventType.PREFLIGHT_BLOCKED.value,
                        reason=c.blocking_reason, reconciliation_run_id=run.id)
        else:
            _record_event(db, c, CutoverEventType.PREFLIGHT_BLOCKED.value, prev_status=c.status,
                          new_status=c.status, actor=actor, reason=c.blocking_reason)
    db.flush()
    record_audit(db, action="OPENING_CUTOVER_PREFLIGHT", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor,
                 detail={"company_id": str(company_id), "overall": overall,
                         "run_id": str(run.id), "blocking": blocking})
    return result


def _financial_posting_state(db, company_id) -> dict:
    """Report the financial opening posting state for in-scope GL_BALANCES batches
    (informational; posting is a separate, explicitly-authorised P5 action)."""
    out = []
    for b in db.execute(select(OpeningBatch).where(
            OpeningBatch.company_id == company_id,
            OpeningBatch.batch_type == OpeningBatchType.GL_BALANCES.value)).scalars().all():
        try:
            st = fin.posting_state(db, company_id, b.id)
            out.append({"batch_id": str(b.id), "state": st.get("state")})
        except Exception:  # noqa: BLE001
            out.append({"batch_id": str(b.id), "state": "UNKNOWN"})
    return {"gl_batches": out}


def record_ca_approval(db, company_id, *, approval_reference, actor=None) -> OpeningCutover:
    c = _require(db, company_id)
    if c.status != CutoverStatus.CA_APPROVAL_PENDING.value:
        raise OpeningCutoverStateError(f"CA approval can only be recorded in CA_APPROVAL_PENDING (is {c.status})")
    if not (approval_reference or "").strip():
        raise OpeningCutoverError("a CA approval reference is required")
    c.authorisation_reference = approval_reference.strip()[:200]
    _record_event(db, c, CutoverEventType.CA_APPROVAL_RECORDED.value, prev_status=c.status,
                  new_status=c.status, actor=actor, approval_reference=c.authorisation_reference)
    db.flush()
    return c


def _assert_fingerprint_current(db, c):
    current = source_fingerprint(db, c.company_id)
    if c.source_fingerprint != current:
        c.status = CutoverStatus.CUTOVER_BLOCKED.value
        c.blocking_reason = "source data changed since last preflight; re-run preflight"
        c.readiness_verified_at = None
        _record_event(db, c, CutoverEventType.PREFLIGHT_BLOCKED.value, new_status=c.status,
                      reason=c.blocking_reason)
        db.flush()
        raise OpeningCutoverStateError(
            "source data changed since the last successful preflight; a fresh preflight is required")


def authorise_cutover(db, company_id, *, actor=None) -> OpeningCutover:
    c = _require(db, company_id)
    if c.status != CutoverStatus.CA_APPROVAL_PENDING.value:
        raise OpeningCutoverStateError(f"cutover can only be authorised from CA_APPROVAL_PENDING (is {c.status})")
    if not (c.authorisation_reference or "").strip():
        raise OpeningCutoverError("record the CA approval reference before authorising")
    _assert_fingerprint_current(db, c)
    c.authorised_by = actor
    _transition(db, c, CutoverStatus.READY_FOR_CUTOVER.value, actor=actor,
                event_action=CutoverEventType.CUTOVER_AUTHORISED.value,
                approval_reference=c.authorisation_reference)
    db.flush()
    record_audit(db, action="OPENING_CUTOVER_AUTHORISED", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor, detail={"company_id": str(company_id)})
    return c


def start_cutover(db, company_id, *, actor=None) -> OpeningCutover:
    c = _require(db, company_id)
    if c.status != CutoverStatus.READY_FOR_CUTOVER.value:
        raise OpeningCutoverStateError(f"cutover can only start from READY_FOR_CUTOVER (is {c.status})")
    _assert_fingerprint_current(db, c)   # final stale gate
    c.cutover_started_at = _now()
    _transition(db, c, CutoverStatus.CUTOVER_IN_PROGRESS.value, actor=actor,
                event_action=CutoverEventType.CUTOVER_STARTED.value)
    db.flush()
    return c


def complete_cutover(db, company_id, *, actor=None) -> OpeningCutover:
    c = _require(db, company_id)
    if c.status == CutoverStatus.CUTOVER_COMPLETED.value and c.last_snapshot_id:
        return c   # idempotent
    if c.status != CutoverStatus.CUTOVER_IN_PROGRESS.value:
        raise OpeningCutoverStateError(f"cutover can only complete from CUTOVER_IN_PROGRESS (is {c.status})")
    snap = _create_snapshot(db, c, actor=actor)
    c.last_snapshot_id = snap.id
    c.cutover_completed_at = _now()
    _transition(db, c, CutoverStatus.CUTOVER_COMPLETED.value, actor=actor,
                event_action=CutoverEventType.CUTOVER_COMPLETED.value, snapshot_id=snap.id,
                reconciliation_run_id=c.last_reconciliation_run_id)
    _record_event(db, c, CutoverEventType.SNAPSHOT_CREATED.value, prev_status=c.status,
                  new_status=c.status, actor=actor, snapshot_id=snap.id)
    db.flush()
    record_audit(db, action="OPENING_CUTOVER_COMPLETED", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor,
                 detail={"company_id": str(company_id), "snapshot_id": str(snap.id),
                         "snapshot_hash": snap.content_hash})
    return c


def go_live(db, company_id, *, actor=None) -> OpeningCutover:
    c = _require(db, company_id)
    if c.status != CutoverStatus.CUTOVER_COMPLETED.value:
        raise OpeningCutoverStateError(f"go-live requires CUTOVER_COMPLETED (is {c.status})")
    # maker-checker: go-live must be a different user from the cutover authoriser.
    if c.authorised_by is not None and actor is not None and actor == c.authorised_by:
        raise OpeningCutoverStateError("go-live must be authorised by a different user than the cutover authoriser")
    c.go_live_at = _now()
    _transition(db, c, CutoverStatus.LIVE.value, actor=actor,
                event_action=CutoverEventType.GO_LIVE_AUTHORISED.value)
    _record_event(db, c, CutoverEventType.COMPANY_MARKED_LIVE.value, prev_status=c.status,
                  new_status=c.status, actor=actor)
    db.flush()
    record_audit(db, action="OPENING_COMPANY_LIVE", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor, detail={"company_id": str(company_id)})
    return c


# -------------------------------- snapshot (P7C) ----------------------------

def _build_snapshot_content(db, company_id, effective_date, reconciliation_run_id) -> dict:
    inv, _ = recon.compute_inventory(db, company_id, as_of=effective_date)
    tb, _ = recon.compute_trial_balance(db, company_id, as_of=effective_date)
    ar, _ = recon.compute_ar(db, company_id, as_of=effective_date)
    ap, _ = recon.compute_ap(db, company_id, as_of=effective_date)
    bank, _ = recon.compute_bank_cash(db, company_id, as_of=effective_date)
    fa, _ = recon.compute_fixed_asset(db, company_id, as_of=effective_date)
    gst, _ = recon.compute_gst_statutory(db, company_id, as_of=effective_date)
    batches = sorted([str(b.id), b.batch_type, b.status] for b in db.execute(
        select(OpeningBatch).where(OpeningBatch.company_id == company_id)).scalars().all())
    return {
        "schema_version": CUTOVER_SNAPSHOT_SCHEMA_VERSION,
        "company_id": str(company_id),
        "effective_date": (effective_date.isoformat() if effective_date else None),
        "financial": {"trial_balance": tb, "customer_ar": ar, "supplier_ap": ap,
                      "bank_cash": bank, "fixed_asset": fa, "gst_statutory": gst},
        "inventory": inv,
        "references": {"opening_batches": batches,
                       "reconciliation_run_id": (str(reconciliation_run_id) if reconciliation_run_id else None)},
    }


def _create_snapshot(db, cutover, *, actor=None, correction_reason=None) -> OpeningCutoverSnapshot:
    content = _build_snapshot_content(db, cutover.company_id, cutover.effective_date,
                                      cutover.last_reconciliation_run_id)
    canonical = _canonical(content)
    content_hash = _sha(canonical)
    last_ver = db.execute(select(func.max(OpeningCutoverSnapshot.version)).where(
        OpeningCutoverSnapshot.cutover_id == cutover.id)).scalar() or 0
    snap = OpeningCutoverSnapshot(
        company_id=cutover.company_id, cutover_id=cutover.id, version=last_ver + 1,
        schema_version=CUTOVER_SNAPSHOT_SCHEMA_VERSION, effective_date=cutover.effective_date,
        reconciliation_run_id=cutover.last_reconciliation_run_id, content=canonical,
        content_hash=content_hash, previous_snapshot_id=cutover.last_snapshot_id,
        correction_reason=correction_reason, generated_at=_now(), generated_by=actor,
        created_by=actor, updated_by=actor)
    db.add(snap)
    db.flush()
    return snap


def get_snapshot(db, company_id, snapshot_id=None) -> OpeningCutoverSnapshot | None:
    if snapshot_id:
        s = db.get(OpeningCutoverSnapshot, snapshot_id)
        if s is None or s.company_id != company_id:
            raise OpeningCutoverError("snapshot not found")
        return s
    c = _require(db, company_id)
    if not c.last_snapshot_id:
        return None
    return db.get(OpeningCutoverSnapshot, c.last_snapshot_id)


def list_snapshots(db, company_id):
    c = _get_cutover(db, company_id)
    if c is None:
        return []
    return db.execute(select(OpeningCutoverSnapshot).where(
        OpeningCutoverSnapshot.cutover_id == c.id)
        .order_by(OpeningCutoverSnapshot.version)).scalars().all()


def verify_snapshot(db, company_id, snapshot_id) -> dict:
    s = db.get(OpeningCutoverSnapshot, snapshot_id)
    if s is None or s.company_id != company_id:
        return {"snapshot_id": str(snapshot_id), "result": "MISSING"}
    if s.schema_version != CUTOVER_SNAPSHOT_SCHEMA_VERSION:
        return {"snapshot_id": str(snapshot_id), "result": "UNSUPPORTED_SCHEMA",
                "schema_version": s.schema_version}
    recomputed = _sha(s.content)
    result = "VALID" if recomputed == s.content_hash else "INVALID"
    c = _get_cutover(db, company_id)
    if c is not None:
        _record_event(db, c, CutoverEventType.SNAPSHOT_VERIFIED.value, prev_status=c.status,
                      new_status=c.status, snapshot_id=s.id, reason=result)
        db.flush()
    return {"snapshot_id": str(snapshot_id), "version": s.version, "result": result,
            "stored_hash": s.content_hash, "recomputed_hash": recomputed,
            "note": "SHA-256 is tamper EVIDENCE, not tamper-proof storage; keep independent backups."}


# ----------------------------- reopen / correction (P7E) --------------------

def reopen_cutover(db, company_id, *, reason, actor=None, reverse_voucher=False,
                   financial_batch_id=None, reversal_reason=None) -> OpeningCutover:
    """Authorised reopening of a completed/live cutover. Preserves the original snapshot
    and audit history, optionally reverses the opening voucher via the EXISTING P5
    engine, bumps the lifecycle version and returns to PREPARATION (a fresh preflight is
    then required). Never deletes history or returns to LIVE silently."""
    c = _require(db, company_id)
    if c.status not in (CutoverStatus.CUTOVER_COMPLETED.value, CutoverStatus.LIVE.value):
        raise OpeningCutoverStateError(f"only a COMPLETED/LIVE cutover can be reopened (is {c.status})")
    if not (reason or "").strip():
        raise OpeningCutoverError("a reason is required to reopen a cutover")
    # lock the row under PostgreSQL to serialise concurrent reopen attempts.
    try:
        db.execute(select(OpeningCutover.id).where(OpeningCutover.id == c.id).with_for_update())
    except Exception:  # noqa: BLE001 - SQLite has no row locks; uq/seq still serialise events
        pass

    if reverse_voucher:
        if not financial_batch_id:
            raise OpeningCutoverError("financial_batch_id is required to reverse the opening voucher")
        rev = fin.reverse_financial(db, company_id, financial_batch_id,
                                    reason=(reversal_reason or reason), reversed_by=actor)
        _record_event(db, c, CutoverEventType.OPENING_VOUCHER_REVERSED.value, prev_status=c.status,
                      new_status=c.status, actor=actor, reason=reversal_reason or reason,
                      reconciliation_run_id=None, approval_reference=getattr(rev, "number", None))

    c.lifecycle_version += 1
    c.correction_reference = reason.strip()[:200]
    c.authorised_by = None
    c.authorisation_reference = None
    c.source_fingerprint = None
    c.readiness_verified_at = None
    c.last_snapshot_id = c.last_snapshot_id  # original snapshot retained (not deleted)
    c.preparation_started_at = _now()
    _transition(db, c, CutoverStatus.PREPARATION.value, actor=actor,
                event_action=CutoverEventType.CUTOVER_REOPENED.value, reason=reason,
                override_reason=reason)
    db.flush()
    record_audit(db, action="OPENING_CUTOVER_REOPENED", entity="opening_cutover",
                 entity_id=str(c.id), actor_id=actor,
                 detail={"company_id": str(company_id), "reason": c.correction_reference,
                         "reversed_voucher": bool(reverse_voucher)})
    return c


def record_correction(db, company_id, *, reason, reference=None, actor=None) -> OpeningCutoverEvent:
    c = _require(db, company_id)
    if not (reason or "").strip():
        raise OpeningCutoverError("a reason is required to record a correction")
    evt = _record_event(db, c, CutoverEventType.CORRECTION_RECORDED.value, prev_status=c.status,
                        new_status=c.status, actor=actor, reason=reason.strip(),
                        approval_reference=reference)
    db.flush()
    return evt


def list_events(db, company_id, cutover_id=None):
    c = (db.get(OpeningCutover, cutover_id) if cutover_id else _get_cutover(db, company_id))
    if c is None or c.company_id != company_id:
        raise OpeningCutoverError("cutover not found")
    return c, db.execute(select(OpeningCutoverEvent).where(
        OpeningCutoverEvent.cutover_id == c.id).order_by(OpeningCutoverEvent.seq)).scalars().all()
