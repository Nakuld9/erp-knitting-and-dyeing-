"""Accounting posting gate (CFO control A-1) — enforcement + audited enable/disable.

A company may post accounting vouchers only when it has an ``enabled`` gate row. No row, or
``enabled = False``, means **DISABLED** (fail-closed), the default for every company. This is a
purely restrictive control: it never changes a GL mapping, policy, balance or historical voucher,
and it cannot be bypassed from the API or by ordinary/developer requests — the posting engine calls
``require_posting_enabled`` on every post and reversal.

Enable/disable is an audited admin action (append-only ``audit_logs`` row via ``record_audit``).
Enabling requires an actor and a reason; this module never enables a company on its own.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.posting_gate import AccountingPostingGate
from app.services.audit import record_audit


class PostingDisabledError(Exception):
    """Raised when a company's accounting posting gate is OFF (fail-closed)."""


def _row(db: Session, company_id: uuid.UUID) -> AccountingPostingGate | None:
    return db.execute(
        select(AccountingPostingGate).where(AccountingPostingGate.company_id == company_id)
    ).scalar_one_or_none()


def is_posting_enabled(db: Session, company_id: uuid.UUID | None) -> bool:
    """True only if the company has an explicit ``enabled`` gate row. Fail-closed otherwise
    (missing company context, missing row, or disabled row all return False)."""
    if company_id is None:
        return False
    row = _row(db, company_id)
    return bool(row and row.enabled)


def require_posting_enabled(db: Session, company_id: uuid.UUID | None) -> None:
    """Gate check for the posting engine. Raises :class:`PostingDisabledError` when posting is
    not explicitly enabled for ``company_id``."""
    if not is_posting_enabled(db, company_id):
        raise PostingDisabledError(
            "Accounting posting is disabled for this company. An authorised administrator must "
            "enable the company's posting gate (after the required approvals) before any voucher "
            "can be posted or reversed."
        )


def gate_status(db: Session, company_id: uuid.UUID) -> dict:
    """Read-only status for display/audit. Never mutates."""
    row = _row(db, company_id)
    if row is None:
        return {"company_id": str(company_id), "enabled": False, "configured": False,
                "reason": None, "enabled_by": None, "enabled_at": None,
                "disabled_by": None, "disabled_at": None}
    return {
        "company_id": str(company_id), "enabled": bool(row.enabled), "configured": True,
        "reason": row.reason,
        "enabled_by": str(row.enabled_by) if row.enabled_by else None,
        "enabled_at": row.enabled_at.isoformat() if row.enabled_at else None,
        "disabled_by": str(row.disabled_by) if row.disabled_by else None,
        "disabled_at": row.disabled_at.isoformat() if row.disabled_at else None,
    }


def _upsert(db: Session, company_id: uuid.UUID, actor_id: uuid.UUID | None) -> AccountingPostingGate:
    row = _row(db, company_id)
    if row is None:
        row = AccountingPostingGate(company_id=company_id, enabled=False,
                                    created_by=actor_id, updated_by=actor_id)
        db.add(row)
        db.flush()
    return row


def enable_posting(db: Session, company_id: uuid.UUID, *, actor_id: uuid.UUID | None,
                   reason: str) -> AccountingPostingGate:
    """Enable posting for a company. Requires a reason; records an audit row. The caller
    (API layer) is responsible for permission enforcement."""
    if not (reason or "").strip():
        raise ValueError("A reason is required to enable posting.")
    now = datetime.now(timezone.utc)
    row = _upsert(db, company_id, actor_id)
    row.enabled = True
    row.reason = reason.strip()
    row.enabled_by, row.enabled_at = actor_id, now
    row.updated_by = actor_id
    db.flush()
    record_audit(db, action="POSTING_GATE_ENABLED", entity="accounting_posting_gate",
                 entity_id=str(row.id), actor_id=actor_id, company_id=company_id,
                 detail={"company_id": str(company_id), "enabled": True, "reason": row.reason})
    return row


def disable_posting(db: Session, company_id: uuid.UUID, *, actor_id: uuid.UUID | None,
                    reason: str | None = None) -> AccountingPostingGate:
    """Disable posting for a company (re-arm the fail-closed control). Records an audit row."""
    now = datetime.now(timezone.utc)
    row = _upsert(db, company_id, actor_id)
    row.enabled = False
    row.reason = (reason or "").strip() or row.reason
    row.disabled_by, row.disabled_at = actor_id, now
    row.updated_by = actor_id
    db.flush()
    record_audit(db, action="POSTING_GATE_DISABLED", entity="accounting_posting_gate",
                 entity_id=str(row.id), actor_id=actor_id, company_id=company_id,
                 detail={"company_id": str(company_id), "enabled": False,
                         "reason": (reason or "").strip() or None})
    return row
