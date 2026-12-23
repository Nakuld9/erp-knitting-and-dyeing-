"""Accounting posting-gate administration (CFO control A-1).

A privileged, audited enable/disable for the acting company's posting gate. Enabling requires
``admin.manage`` and a reason; it is never enabled implicitly. Company-scoped: an administrator
acts only on their acting company (``user.company_id``), preserving company isolation.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.deps import get_company_db, require_permission
from app.models.core import User
from app.services.accounting import posting_gate as gate

router = APIRouter(prefix="/api/accounting/posting-gate", tags=["accounting-posting-gate"])


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EnableIn(_Strict):
    reason: str


class DisableIn(_Strict):
    reason: str | None = None


@router.get("")
def status_(db: Session = Depends(get_company_db),
            user: User = Depends(require_permission("admin.manage"))):
    """Current posting-gate status for the acting company."""
    return gate.gate_status(db, user.company_id)


@router.post("/enable")
def enable(payload: EnableIn, db: Session = Depends(get_company_db),
           user: User = Depends(require_permission("admin.manage"))):
    """Enable accounting posting for the acting company (audited). Requires a reason."""
    try:
        row = gate.enable_posting(db, user.company_id, actor_id=user.id, reason=payload.reason)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    return gate.gate_status(db, row.company_id)


@router.post("/disable")
def disable(payload: DisableIn | None = None, db: Session = Depends(get_company_db),
            user: User = Depends(require_permission("admin.manage"))):
    """Disable accounting posting for the acting company (re-arm the fail-closed control)."""
    gate.disable_posting(db, user.company_id, actor_id=user.id,
                         reason=(payload.reason if payload else None))
    db.commit()
    return gate.gate_status(db, user.company_id)
