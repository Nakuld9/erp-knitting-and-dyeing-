"""Audit-trail helper."""
from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def _coerce_uuid(value: Any) -> uuid.UUID | None:
    if value is None or isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None


def record_audit(
    db: Session,
    *,
    action: str,
    entity: str,
    entity_id: str | None = None,
    actor_id: uuid.UUID | None = None,
    actor_name: str | None = None,
    company_id: uuid.UUID | None = None,
    factory_id: uuid.UUID | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    """Append one immutable audit row.

    ``company_id`` / ``factory_id`` are first-class tenant attribution (Stage 7C). When
    ``company_id`` is not passed explicitly it falls back to a ``company_id`` the caller
    already placed in ``detail`` (its own value — not inferred). ``factory_id`` is set
    only when passed explicitly; it is never guessed from context.
    """
    if company_id is None and detail:
        company_id = _coerce_uuid(detail.get("company_id"))
    if factory_id is None and detail:
        factory_id = _coerce_uuid(detail.get("factory_id"))
    log = AuditLog(
        action=action,
        entity=entity,
        entity_id=entity_id,
        actor_id=actor_id,
        actor_name=actor_name,
        company_id=company_id,
        factory_id=factory_id,
        detail=json.dumps(detail, default=str) if detail else None,
    )
    db.add(log)
    return log
