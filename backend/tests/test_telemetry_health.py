"""Stage 7E — stale-telemetry detection (read-only monitoring, no side-effects)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.models.accounting import Voucher
from app.models.inventory import StockLayer
from app.services import hardware


def _health(db, cid, **kw):
    return {r["machine"]: r for r in hardware.telemetry_health(db, cid, **kw)}


def test_no_data_when_machine_never_reported(db, demo):
    cid = demo["company_id"]
    h = _health(db, cid)
    assert h["K-01"]["status"] == "NO_DATA" and h["K-01"]["last_log_time"] is None


def test_fresh_after_recent_log(db, demo):
    cid = demo["company_id"]
    hardware.ingest_knitting_logs(db, cid, [hardware.KnittingLogMsg(
        external_log_id="K-01:fresh", machine_code="K-01", produced_kg=Decimal("20"),
        run_minutes=50, log_time=datetime.now(timezone.utc))])
    db.flush()
    h = _health(db, cid, stale_after_minutes=30)
    assert h["K-01"]["status"] == "FRESH" and h["K-01"]["minutes_since"] < 30


def test_stale_when_last_log_is_old(db, demo):
    cid = demo["company_id"]
    old = datetime.now(timezone.utc) - timedelta(hours=2)
    hardware.ingest_knitting_logs(db, cid, [hardware.KnittingLogMsg(
        external_log_id="K-01:old", machine_code="K-01", produced_kg=Decimal("20"),
        run_minutes=50, log_time=old)])
    db.flush()
    h = _health(db, cid, stale_after_minutes=30)
    assert h["K-01"]["status"] == "STALE" and h["K-01"]["minutes_since"] > 30


def test_telemetry_health_has_no_side_effects(db, demo):
    cid = demo["company_id"]
    v0 = db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar()
    s0 = db.execute(select(func.count()).select_from(StockLayer).where(StockLayer.company_id == cid)).scalar()
    hardware.ingest_knitting_logs(db, cid, [hardware.KnittingLogMsg(
        external_log_id="K-01:ne", machine_code="K-01", produced_kg=Decimal("99"),
        run_minutes=55, log_time=datetime.now(timezone.utc))])
    db.flush()
    hardware.telemetry_health(db, cid)
    # telemetry is monitoring evidence only: no voucher, no stock layer created
    assert db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar() == v0
    assert db.execute(select(func.count()).select_from(StockLayer).where(StockLayer.company_id == cid)).scalar() == s0
