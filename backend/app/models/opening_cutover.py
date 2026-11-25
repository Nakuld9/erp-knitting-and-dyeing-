"""Final cutover controls (Stage 6F-P7).

A company-scoped, auditable cutover lifecycle built ON TOP of the P6 reconciliation
layer (its readiness input) and the P5 financial posting/reversal engine. It does NOT
authorise the actual business go-live by itself and never posts vouchers or creates
stock during preflight/snapshot.

Three models:
* ``OpeningCutover`` — ONE record per company; the cutover state machine.
* ``OpeningCutoverSnapshot`` — an immutable, SHA-256-stamped final opening-balance
  snapshot created at CUTOVER_COMPLETED (versioned; old versions retained on reopen).
* ``OpeningCutoverEvent`` — a tamper-evident, hash-chained audit event per action.

SHA-256 hashing provides tamper EVIDENCE, not tamper-proof storage: a DBA could still
alter rows and recompute hashes, so independent backups + CA/legal review remain
required. No statutory-compliance claim is made.
"""
from __future__ import annotations

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base

CUTOVER_SNAPSHOT_SCHEMA_VERSION = "1"


class CutoverStatus(str, enum.Enum):
    NOT_READY = "NOT_READY"
    PREPARATION = "PREPARATION"
    RECONCILIATION_PENDING = "RECONCILIATION_PENDING"
    CA_APPROVAL_PENDING = "CA_APPROVAL_PENDING"
    READY_FOR_CUTOVER = "READY_FOR_CUTOVER"
    CUTOVER_IN_PROGRESS = "CUTOVER_IN_PROGRESS"
    CUTOVER_COMPLETED = "CUTOVER_COMPLETED"
    LIVE = "LIVE"
    CUTOVER_BLOCKED = "CUTOVER_BLOCKED"


class CutoverEventType(str, enum.Enum):
    CUTOVER_CREATED = "CUTOVER_CREATED"
    PREPARATION_STARTED = "PREPARATION_STARTED"
    PREFLIGHT_STARTED = "PREFLIGHT_STARTED"
    PREFLIGHT_PASSED = "PREFLIGHT_PASSED"
    PREFLIGHT_BLOCKED = "PREFLIGHT_BLOCKED"
    CA_APPROVAL_RECORDED = "CA_APPROVAL_RECORDED"
    CUTOVER_AUTHORISED = "CUTOVER_AUTHORISED"
    CUTOVER_STARTED = "CUTOVER_STARTED"
    CUTOVER_COMPLETED = "CUTOVER_COMPLETED"
    SNAPSHOT_CREATED = "SNAPSHOT_CREATED"
    SNAPSHOT_VERIFIED = "SNAPSHOT_VERIFIED"
    GO_LIVE_AUTHORISED = "GO_LIVE_AUTHORISED"
    COMPANY_MARKED_LIVE = "COMPANY_MARKED_LIVE"
    CUTOVER_BLOCKED = "CUTOVER_BLOCKED"
    CUTOVER_REOPENED = "CUTOVER_REOPENED"
    OPENING_VOUCHER_REVERSED = "OPENING_VOUCHER_REVERSED"
    CORRECTION_RECORDED = "CORRECTION_RECORDED"


# Permitted lifecycle transitions (enforced by the service).
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    CutoverStatus.NOT_READY.value: {CutoverStatus.PREPARATION.value},
    CutoverStatus.PREPARATION.value: {
        CutoverStatus.RECONCILIATION_PENDING.value, CutoverStatus.CUTOVER_BLOCKED.value},
    CutoverStatus.RECONCILIATION_PENDING.value: {
        CutoverStatus.CA_APPROVAL_PENDING.value, CutoverStatus.CUTOVER_BLOCKED.value},
    CutoverStatus.CA_APPROVAL_PENDING.value: {
        CutoverStatus.READY_FOR_CUTOVER.value, CutoverStatus.CUTOVER_BLOCKED.value},
    CutoverStatus.READY_FOR_CUTOVER.value: {
        CutoverStatus.CUTOVER_IN_PROGRESS.value, CutoverStatus.CUTOVER_BLOCKED.value},
    CutoverStatus.CUTOVER_IN_PROGRESS.value: {
        CutoverStatus.CUTOVER_COMPLETED.value, CutoverStatus.CUTOVER_BLOCKED.value},
    # go-live is a separate, explicit, authorised action.
    CutoverStatus.CUTOVER_COMPLETED.value: {
        CutoverStatus.LIVE.value, CutoverStatus.PREPARATION.value},   # PREPARATION = reopen
    CutoverStatus.LIVE.value: {CutoverStatus.PREPARATION.value},       # reopen only
    CutoverStatus.CUTOVER_BLOCKED.value: {
        CutoverStatus.PREPARATION.value, CutoverStatus.RECONCILIATION_PENDING.value},
}


class OpeningCutover(AuditMixin, Base):
    __tablename__ = "opening_cutovers"
    __table_args__ = (UniqueConstraint("company_id", name="uq_opening_cutover_company"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    status: Mapped[str] = mapped_column(
        String(24), default=CutoverStatus.NOT_READY.value, index=True)
    lifecycle_version: Mapped[int] = mapped_column(Integer, default=1)
    preparation_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    readiness_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cutover_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cutover_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    go_live_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_reconciliation_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    last_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    source_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    blocking_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    authorisation_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    correction_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # actor who authorised the cutover (maker-checker: go-live must be a different user)
    authorised_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class OpeningCutoverSnapshot(AuditMixin, Base):
    __tablename__ = "opening_cutover_snapshots"
    __table_args__ = (
        UniqueConstraint("cutover_id", "version", name="uq_opening_cutover_snapshot_version"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    cutover_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("opening_cutovers.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    schema_version: Mapped[str] = mapped_column(String(8), default=CUTOVER_SNAPSHOT_SCHEMA_VERSION)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    reconciliation_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    content: Mapped[str] = mapped_column(Text)                 # canonical JSON (immutable)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    previous_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    generated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class OpeningCutoverEvent(AuditMixin, Base):
    __tablename__ = "opening_cutover_events"
    __table_args__ = (
        UniqueConstraint("cutover_id", "seq", name="uq_opening_cutover_event_seq"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    factory_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    cutover_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("opening_cutovers.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)                  # per-cutover chain ordinal
    action: Mapped[str] = mapped_column(String(32), index=True)
    previous_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reconciliation_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    opening_batch_refs: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payload: Mapped[str] = mapped_column(Text)                 # canonical JSON of the event
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(64), index=True)
