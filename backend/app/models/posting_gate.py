"""Company-level accounting posting gate (CFO control A-1).

A restrictive control: **no accounting voucher may be posted for a company unless that
company has an ``enabled`` gate row.** Absence of a row means **DISABLED** (fail-closed),
which is the default for every company — existing companies included — because nothing is
seeded here and no row is created until someone explicitly enables it.

The gate does not change any GL mapping, accounting policy, balance or historical voucher;
it only decides whether *new* postings (including reversals, which are new postings) are
permitted. Enable/disable is an audited admin action (see ``services.accounting.posting_gate``).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base


class AccountingPostingGate(AuditMixin, Base):
    """One row per company. ``enabled`` False (or no row at all) ⇒ posting disabled."""

    __tablename__ = "accounting_posting_gates"
    __table_args__ = (UniqueConstraint("company_id", name="uq_posting_gate_company"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), index=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    disabled_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
