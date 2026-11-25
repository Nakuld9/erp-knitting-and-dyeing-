"""Final cutover controls: lifecycle + snapshot + hash-chained events (Stage 6F-P7).

Adds three company-scoped tables: ``opening_cutovers`` (one per company),
``opening_cutover_snapshots`` (immutable, hashed, versioned) and
``opening_cutover_events`` (tamper-evident hash chain). Purely additive — no existing
table is changed, no backfill. Preflight and snapshot are read/compute-only; only the
separately authorised P5 posting/reversal engine ever touches the opening voucher.

Revision ID: 0037_opening_cutover
Revises: 0036_opening_reconciliation_foundation
Create Date: 2026-11-25
"""
import sqlalchemy as sa
from alembic import op

revision = "0037_opening_cutover"
down_revision = "0036_opening_reconciliation_foundation"
branch_labels = None
depends_on = None

_TABLES = ("opening_cutover_events", "opening_cutover_snapshots", "opening_cutovers")


def _has_table(bind, name):
    return sa.inspect(bind).has_table(name)


def _audit():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
    ]


def upgrade() -> None:
    bind = op.get_bind()

    if not _has_table(bind, "opening_cutovers"):
        op.create_table(
            "opening_cutovers",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="NOT_READY"),
            sa.Column("lifecycle_version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("preparation_started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("readiness_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("cutover_started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("cutover_completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("go_live_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("effective_date", sa.Date(), nullable=True),
            sa.Column("last_reconciliation_run_id", sa.Uuid(), nullable=True),
            sa.Column("last_snapshot_id", sa.Uuid(), nullable=True),
            sa.Column("source_fingerprint", sa.String(length=64), nullable=True),
            sa.Column("blocking_reason", sa.Text(), nullable=True),
            sa.Column("authorisation_reference", sa.String(length=200), nullable=True),
            sa.Column("correction_reference", sa.String(length=200), nullable=True),
            sa.Column("authorised_by", sa.Uuid(), nullable=True),
            *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.UniqueConstraint("company_id", name="uq_opening_cutover_company"),
        )
        op.create_index("ix_opening_cutover_company", "opening_cutovers", ["company_id"])
        op.create_index("ix_opening_cutover_status", "opening_cutovers", ["status"])

    if not _has_table(bind, "opening_cutover_snapshots"):
        op.create_table(
            "opening_cutover_snapshots",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("cutover_id", sa.Uuid(), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("schema_version", sa.String(length=8), nullable=False, server_default="1"),
            sa.Column("effective_date", sa.Date(), nullable=True),
            sa.Column("reconciliation_run_id", sa.Uuid(), nullable=True),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("content_hash", sa.String(length=64), nullable=False),
            sa.Column("previous_snapshot_id", sa.Uuid(), nullable=True),
            sa.Column("correction_reason", sa.Text(), nullable=True),
            sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("generated_by", sa.Uuid(), nullable=True),
            *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["cutover_id"], ["opening_cutovers.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("cutover_id", "version", name="uq_opening_cutover_snapshot_version"),
        )
        op.create_index("ix_opening_cutover_snap_company", "opening_cutover_snapshots", ["company_id"])
        op.create_index("ix_opening_cutover_snap_cutover", "opening_cutover_snapshots", ["cutover_id"])
        op.create_index("ix_opening_cutover_snap_hash", "opening_cutover_snapshots", ["content_hash"])

    if not _has_table(bind, "opening_cutover_events"):
        op.create_table(
            "opening_cutover_events",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("company_id", sa.Uuid(), nullable=False),
            sa.Column("factory_id", sa.Uuid(), nullable=True),
            sa.Column("cutover_id", sa.Uuid(), nullable=False),
            sa.Column("seq", sa.Integer(), nullable=False),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("previous_status", sa.String(length=24), nullable=True),
            sa.Column("new_status", sa.String(length=24), nullable=True),
            sa.Column("at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("actor_id", sa.Uuid(), nullable=True),
            sa.Column("reconciliation_run_id", sa.Uuid(), nullable=True),
            sa.Column("snapshot_id", sa.Uuid(), nullable=True),
            sa.Column("opening_batch_refs", sa.Text(), nullable=True),
            sa.Column("approval_reference", sa.String(length=200), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("override_reason", sa.Text(), nullable=True),
            sa.Column("correlation_id", sa.String(length=80), nullable=True),
            sa.Column("payload", sa.Text(), nullable=False),
            sa.Column("prev_hash", sa.String(length=64), nullable=True),
            sa.Column("event_hash", sa.String(length=64), nullable=False),
            *_audit(),
            sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
            sa.ForeignKeyConstraint(["cutover_id"], ["opening_cutovers.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("cutover_id", "seq", name="uq_opening_cutover_event_seq"),
        )
        op.create_index("ix_opening_cutover_evt_company", "opening_cutover_events", ["company_id"])
        op.create_index("ix_opening_cutover_evt_cutover", "opening_cutover_events", ["cutover_id"])
        op.create_index("ix_opening_cutover_evt_action", "opening_cutover_events", ["action"])
        op.create_index("ix_opening_cutover_evt_hash", "opening_cutover_events", ["event_hash"])


def downgrade() -> None:
    bind = op.get_bind()
    for tbl in _TABLES:
        if _has_table(bind, tbl):
            op.drop_table(tbl)
