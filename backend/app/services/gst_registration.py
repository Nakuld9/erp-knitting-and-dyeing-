"""Stage 10 — Multi-GSTIN registration resolution, validation and lifecycle.

A company may hold **several active** GST registrations (one per state/branch). This service is the
single, reusable place that:

* lists the registrations applicable on a given date (``active_registrations``);
* validates a transaction's chosen registration — **fail-closed**: an unknown, other-company,
  inactive or out-of-effective-window registration is rejected (``validate_selection``);
* resolves the selling registration for a given state (``resolve_for_state``);
* manages the lifecycle — create / activate / deactivate / set effective dates — each **audited**;
* mints GSTIN-scoped, financial-year document numbers (``gst_doc_number``) so invoice numbers are
  unique within a registration + series.

It makes **no** tax-policy decision (rates, place-of-supply beyond the existing same-state rule, RCM,
ITC, e-invoice applicability). It only decides *which GSTIN* applies and whether a selection is valid,
preserving strict company/factory isolation.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tenancy import GSTRegistration
from app.services.audit import record_audit
from app.services.sequences import next_document_number


class GstRegistrationError(Exception):
    """Invalid, inactive, out-of-window, or non-owned GST registration selection."""


def _applicable(reg: GSTRegistration, as_of: date | None) -> bool:
    if not reg.is_active:
        return False
    if as_of is not None:
        if reg.effective_from is not None and as_of < reg.effective_from:
            return False
        if reg.effective_to is not None and as_of > reg.effective_to:
            return False
    return True


def active_registrations(db: Session, company_id: uuid.UUID,
                         as_of: date | None = None) -> list[GSTRegistration]:
    """All registrations for the company that are active and (if ``as_of`` given) within their
    effective window. Company-scoped — never returns another company's registrations."""
    rows = db.execute(
        select(GSTRegistration).where(GSTRegistration.company_id == company_id)
        .order_by(GSTRegistration.gstin)
    ).scalars().all()
    return [r for r in rows if _applicable(r, as_of)]


def validate_selection(db: Session, company_id: uuid.UUID, registration_id: uuid.UUID,
                       as_of: date | None = None) -> GSTRegistration:
    """Return the registration iff it belongs to ``company_id`` and is applicable on ``as_of``.
    Fail-closed: raises :class:`GstRegistrationError` otherwise. Prevents using an inactive, expired
    or another company's GSTIN on a transaction."""
    reg = db.get(GSTRegistration, registration_id)
    if reg is None:
        raise GstRegistrationError("GST registration not found.")
    if reg.company_id != company_id:
        raise GstRegistrationError("GST registration belongs to a different company.")
    if not reg.is_active:
        raise GstRegistrationError(f"GST registration {reg.gstin} is inactive.")
    if as_of is not None and not _applicable(reg, as_of):
        raise GstRegistrationError(
            f"GST registration {reg.gstin} is not effective on {as_of.isoformat()}.")
    return reg


def resolve_own_state(db: Session, company_id: uuid.UUID, registration_id: uuid.UUID | None, *,
                      as_of: date | None, default_state: str | None) -> tuple:
    """Stage 14 shared helper for document GSTIN selection. Returns
    ``(own_state, gstin_snapshot, state_snapshot)``.

    * No registration selected → ``(default_state, None, None)`` — backward compatible: the document
      falls back to the company's single state and snapshots nothing.
    * A registration selected → validated fail-closed (ownership + active + effective on ``as_of``)
      and its ``(state_code, gstin, state_code)`` returned, to be snapshotted immutably on the doc.
    """
    if registration_id is None:
        return default_state, None, None
    reg = validate_selection(db, company_id, registration_id, as_of=as_of)
    return reg.state_code, reg.gstin, reg.state_code


def primary_registration(db: Session, company_id: uuid.UUID,
                         as_of: date | None = None) -> GSTRegistration | None:
    for r in active_registrations(db, company_id, as_of):
        if r.is_primary:
            return r
    return None


def resolve_for_state(db: Session, company_id: uuid.UUID, state_code: str,
                      as_of: date | None = None) -> GSTRegistration:
    """The applicable registration whose state matches ``state_code`` (the seller's place of
    business for that supply). Fail-closed if none or several match."""
    want = (state_code or "").strip()
    if not want:
        raise GstRegistrationError("A state code is required to resolve a GST registration.")
    matches = [r for r in active_registrations(db, company_id, as_of)
               if (r.state_code or "").strip() == want]
    if not matches:
        raise GstRegistrationError(
            f"No active GST registration for state {want} on "
            f"{as_of.isoformat() if as_of else 'today'}.")
    if len(matches) > 1:
        raise GstRegistrationError(
            f"Ambiguous: {len(matches)} active GST registrations for state {want}. "
            "Select one explicitly.")
    return matches[0]


# --------------------------- lifecycle (audited) ----------------------------

def _audit(db, action, reg, actor_id, extra=None):
    detail = {"company_id": str(reg.company_id), "gstin": reg.gstin, "is_active": reg.is_active,
              "is_primary": reg.is_primary,
              "effective_from": reg.effective_from.isoformat() if reg.effective_from else None,
              "effective_to": reg.effective_to.isoformat() if reg.effective_to else None}
    if extra:
        detail.update(extra)
    record_audit(db, action=action, entity="gst_registration", entity_id=str(reg.id),
                 actor_id=actor_id, company_id=reg.company_id, detail=detail)


def set_active(db: Session, registration_id: uuid.UUID, *, active: bool,
               actor_id: uuid.UUID | None) -> GSTRegistration:
    reg = db.get(GSTRegistration, registration_id)
    if reg is None:
        raise GstRegistrationError("GST registration not found.")
    reg.is_active = active
    reg.updated_by = actor_id
    db.flush()
    _audit(db, "GST_REGISTRATION_ACTIVATED" if active else "GST_REGISTRATION_DEACTIVATED",
           reg, actor_id)
    return reg


def set_effective(db: Session, registration_id: uuid.UUID, *, effective_from: date | None,
                  effective_to: date | None, actor_id: uuid.UUID | None) -> GSTRegistration:
    reg = db.get(GSTRegistration, registration_id)
    if reg is None:
        raise GstRegistrationError("GST registration not found.")
    if effective_from is not None and effective_to is not None and effective_from > effective_to:
        raise GstRegistrationError("effective_from must be on or before effective_to.")
    reg.effective_from = effective_from
    reg.effective_to = effective_to
    reg.updated_by = actor_id
    db.flush()
    _audit(db, "GST_REGISTRATION_EFFECTIVE_UPDATED", reg, actor_id)
    return reg


def set_primary(db: Session, registration_id: uuid.UUID, *, actor_id: uuid.UUID | None
                ) -> GSTRegistration:
    reg = db.get(GSTRegistration, registration_id)
    if reg is None:
        raise GstRegistrationError("GST registration not found.")
    for other in db.execute(select(GSTRegistration).where(
            GSTRegistration.company_id == reg.company_id,
            GSTRegistration.is_primary.is_(True))).scalars().all():
        if other.id != reg.id:
            other.is_primary = False
    reg.is_primary = True
    reg.updated_by = actor_id
    db.flush()
    _audit(db, "GST_REGISTRATION_SET_PRIMARY", reg, actor_id)
    return reg


# --------------------------- GSTIN-scoped numbering -------------------------

def gst_doc_number(db: Session, *, company_id: uuid.UUID, gstin: str, doc_type: str,
                   fiscal_year: str, prefix: str = "", padding: int = 5) -> str:
    """A financial-year document number whose sequence is **scoped to the GSTIN**, so numbers are
    unique within a registration + doc-type + FY series (reuses the concurrency-safe
    ``next_document_number`` by qualifying ``doc_type`` with the GSTIN)."""
    scoped = f"{doc_type}:{(gstin or '').strip().upper()}"
    return next_document_number(db, company_id=company_id, doc_type=scoped,
                                fiscal_year=fiscal_year, prefix=prefix, padding=padding)
