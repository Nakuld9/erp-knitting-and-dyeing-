"""Final cutover controls API (Stage 6F-P7).

Company-scoped cutover lifecycle, fresh-reconciliation preflight, immutable snapshot,
hash-chained audit events and authorised reopen/correction. Permissions:
``opening.cutover_read`` for views; ``opening.cutover_manage`` for prepare/preflight/
ca-approval/start/complete; ``opening.cutover_authorize`` to authorise; ``opening.
cutover_go_live`` to mark LIVE (separate, maker-checker); ``opening.cutover_reopen`` to
reopen/correct. Backend RBAC + company scoping are authoritative. Preflight and snapshot
post nothing; only the separately-authorised reopen reversal touches the opening voucher
(via the existing P5 engine).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.deps import get_company_db, require_permission
from app.models.core import User
from app.services import opening_cutover as cut

router = APIRouter(prefix="/api/opening/cutover", tags=["opening-cutover"])


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _raise(exc: Exception):
    msg = str(exc)
    if isinstance(exc, cut.OpeningCutoverStateError):
        raise HTTPException(status.HTTP_409_CONFLICT, msg)
    if msg.strip().lower().endswith("not found"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, msg)
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, msg)


def _row(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        if col.name == "content":   # snapshot content returned only on explicit fetch
            continue
        v = getattr(obj, col.name)
        if v is None:
            out[col.name] = None
        elif isinstance(v, uuid.UUID):
            out[col.name] = str(v)
        elif isinstance(v, (date, datetime)):
            out[col.name] = v.isoformat()
        else:
            out[col.name] = str(v) if type(v).__name__ == "Decimal" else v
    return out


@router.post("", status_code=status.HTTP_201_CREATED)
def create(db: Session = Depends(get_company_db),
           user: User = Depends(require_permission("opening.cutover_manage"))):
    c = cut.get_or_create(db, user.company_id, actor=user.id)
    db.commit()
    return _row(c)


@router.get("")
def get(db: Session = Depends(get_company_db),
        user: User = Depends(require_permission("opening.cutover_read"))):
    c = cut._get_cutover(db, user.company_id)
    return _row(c) if c is not None else {"cutover": None}


@router.post("/prepare")
def prepare(db: Session = Depends(get_company_db),
            user: User = Depends(require_permission("opening.cutover_manage"))):
    try:
        c = cut.start_preparation(db, user.company_id, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


class PreflightIn(_Strict):
    effective_date: date | None = None


@router.post("/preflight")
def preflight(payload: PreflightIn | None = None, db: Session = Depends(get_company_db),
              user: User = Depends(require_permission("opening.cutover_manage"))):
    ed = payload.effective_date if payload else None
    try:
        res = cut.run_preflight(db, user.company_id, effective_date=ed, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return res


class ApprovalIn(_Strict):
    approval_reference: str


@router.post("/ca-approval")
def ca_approval(payload: ApprovalIn, db: Session = Depends(get_company_db),
                user: User = Depends(require_permission("opening.cutover_manage"))):
    try:
        c = cut.record_ca_approval(db, user.company_id,
                                   approval_reference=payload.approval_reference, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


@router.post("/authorise")
def authorise(db: Session = Depends(get_company_db),
              user: User = Depends(require_permission("opening.cutover_authorize"))):
    try:
        c = cut.authorise_cutover(db, user.company_id, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


@router.post("/start")
def start(db: Session = Depends(get_company_db),
          user: User = Depends(require_permission("opening.cutover_manage"))):
    try:
        c = cut.start_cutover(db, user.company_id, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


@router.post("/complete")
def complete(db: Session = Depends(get_company_db),
             user: User = Depends(require_permission("opening.cutover_manage"))):
    try:
        c = cut.complete_cutover(db, user.company_id, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


@router.post("/go-live")
def go_live(db: Session = Depends(get_company_db),
            user: User = Depends(require_permission("opening.cutover_go_live"))):
    try:
        c = cut.go_live(db, user.company_id, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


@router.get("/mappings")
def mappings(db: Session = Depends(get_company_db),
             user: User = Depends(require_permission("opening.cutover_read"))):
    return {"blockers": cut.validate_mappings(db, user.company_id)}


@router.get("/snapshots")
def snapshots(db: Session = Depends(get_company_db),
              user: User = Depends(require_permission("opening.cutover_read"))):
    return {"items": [_row(s) for s in cut.list_snapshots(db, user.company_id)]}


@router.get("/snapshot")
def snapshot(snapshot_id: uuid.UUID | None = None, include_content: bool = False,
             db: Session = Depends(get_company_db),
             user: User = Depends(require_permission("opening.cutover_read"))):
    try:
        s = cut.get_snapshot(db, user.company_id, snapshot_id)
    except cut.OpeningCutoverError as exc:
        _raise(exc)
    if s is None:
        return {"snapshot": None}
    out = _row(s)
    if include_content:
        out["content"] = s.content
    return out


@router.get("/snapshot/verify")
def snapshot_verify(snapshot_id: uuid.UUID, db: Session = Depends(get_company_db),
                    user: User = Depends(require_permission("opening.cutover_read"))):
    res = cut.verify_snapshot(db, user.company_id, snapshot_id)
    db.commit()
    return res


@router.get("/events")
def events(db: Session = Depends(get_company_db),
           user: User = Depends(require_permission("opening.cutover_read"))):
    try:
        c, rows = cut.list_events(db, user.company_id)
    except cut.OpeningCutoverError as exc:
        _raise(exc)
    return {"cutover_id": str(c.id), "items": [_row(e) for e in rows]}


@router.get("/events/verify")
def events_verify(db: Session = Depends(get_company_db),
                  user: User = Depends(require_permission("opening.cutover_read"))):
    c = cut._get_cutover(db, user.company_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "cutover not found")
    return cut.verify_event_chain(db, user.company_id, c.id)


class ReopenIn(_Strict):
    reason: str
    reverse_voucher: bool = False
    financial_batch_id: uuid.UUID | None = None
    reversal_reason: str | None = None


@router.post("/reopen")
def reopen(payload: ReopenIn, db: Session = Depends(get_company_db),
           user: User = Depends(require_permission("opening.cutover_reopen"))):
    try:
        c = cut.reopen_cutover(db, user.company_id, reason=payload.reason,
                               reverse_voucher=payload.reverse_voucher,
                               financial_batch_id=payload.financial_batch_id,
                               reversal_reason=payload.reversal_reason, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(c)


class CorrectionIn(_Strict):
    reason: str
    reference: str | None = None


@router.post("/correction")
def correction(payload: CorrectionIn, db: Session = Depends(get_company_db),
               user: User = Depends(require_permission("opening.cutover_reopen"))):
    try:
        evt = cut.record_correction(db, user.company_id, reason=payload.reason,
                                    reference=payload.reference, actor=user.id)
        db.commit()
    except cut.OpeningCutoverError as exc:
        db.rollback(); _raise(exc)
    return _row(evt)
