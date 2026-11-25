"""Stage 6F-P7 — PostgreSQL concurrency acceptance for the cutover controls.

Needs a real PostgreSQL server; runs only when PG_TEST_URL is set, e.g.:

    PG_TEST_URL='postgresql+psycopg2://erp@/erp_test?host=/tmp/pgtest_p7/sock&port=54377' \
        pytest tests/test_opening_cutover_pg_concurrency.py

Barrier-synchronised workers in their own sessions/transactions; wall-clock overlap
asserted. The company-scoped unique constraints are the concurrency authority:
``uq_opening_cutover_company`` (one cutover per company), ``uq_opening_cutover_event_seq``
(no two events share a chain ordinal → the hash chain cannot fork) and
``uq_opening_cutover_snapshot_version`` (no duplicate snapshot for one completion).
Company isolation: two companies run concurrently and stay independent. Not executed in
the standard SQLite suite.
"""
from __future__ import annotations

import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

PG_URL = os.environ.get("PG_TEST_URL")
pytestmark = pytest.mark.skipif(not PG_URL, reason="PG_TEST_URL not set (needs a real PostgreSQL)")

REPS = int(os.environ.get("PG_RACE_REPS", "5"))
ED = date(2026, 11, 15)


def _engine_session():
    from app.models import Base
    engine = create_engine(PG_URL, future=True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, future=True)


def _company(Session, code):
    from app.models.core import Company
    s = Session()
    c = Company(code=code, name=code)
    s.add(c); s.commit()
    cid = c.id
    s.close()
    return cid


def _barrier_run(n, work):
    barrier = threading.Barrier(n)
    starts, results = [0.0] * n, [None] * n

    def runner(i):
        barrier.wait()
        starts[i] = time.monotonic()
        results[i] = work(i)

    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(runner, range(n)))
    return results, max(starts) - min(starts)


@pytest.mark.parametrize("rep", range(REPS))
def test_concurrent_create_one_record(rep):
    from app.services import opening_cutover as cut
    from app.models.opening_cutover import OpeningCutover
    engine, Session = _engine_session()
    cid = _company(Session, f"C{rep}")

    def work(i):
        s = Session()
        try:
            cut.get_or_create(s, cid, actor=uuid.uuid4())
            s.commit(); return "ok"
        except IntegrityError:
            s.rollback(); return "rejected"
        finally:
            s.close()

    results, overlap = _barrier_run(2, work)
    assert overlap < 0.5
    chk = Session()
    n = chk.execute(select(func.count()).select_from(OpeningCutover).where(
        OpeningCutover.company_id == cid)).scalar()
    chk.close()
    assert n == 1
    engine.dispose()


@pytest.mark.parametrize("rep", range(REPS))
def test_concurrent_events_no_chain_fork(rep):
    from app.services import opening_cutover as cut
    from app.models.opening_cutover import CutoverEventType, OpeningCutover, OpeningCutoverEvent
    engine, Session = _engine_session()
    cid = _company(Session, f"E{rep}")
    s = Session()
    c = cut.get_or_create(s, cid, actor=uuid.uuid4())   # seq 1 = CUTOVER_CREATED
    s.commit()
    cutover_id = c.id
    s.close()

    def work(i):
        s = Session()
        try:
            c = s.get(OpeningCutover, cutover_id)
            cut._record_event(s, c, CutoverEventType.PREFLIGHT_STARTED.value, actor=uuid.uuid4())
            s.commit(); return "ok"
        except IntegrityError:
            s.rollback(); return "rejected"
        finally:
            s.close()

    results, overlap = _barrier_run(2, work)
    assert overlap < 0.5
    # At least one appends; a seq collision (if timing aligns) rejects the loser via
    # uq_opening_cutover_event_seq. Either way the invariant holds: unique ordinals and
    # a valid, unforked chain.
    assert "ok" in results
    chk = Session()
    seqs = [e.seq for e in chk.execute(select(OpeningCutoverEvent).where(
        OpeningCutoverEvent.cutover_id == cutover_id)).scalars().all()]
    res = cut.verify_event_chain(chk, cid, cutover_id)
    chk.close()
    assert len(seqs) == len(set(seqs))      # no duplicate ordinal -> chain cannot fork
    assert res["valid"] is True
    engine.dispose()


@pytest.mark.parametrize("rep", range(REPS))
def test_concurrent_complete_single_snapshot(rep):
    from app.services import opening_cutover as cut
    from app.models.opening_cutover import CutoverStatus, OpeningCutover, OpeningCutoverSnapshot
    engine, Session = _engine_session()
    cid = _company(Session, f"S{rep}")
    s = Session()
    c = cut.get_or_create(s, cid, actor=uuid.uuid4())
    c.status = CutoverStatus.CUTOVER_IN_PROGRESS.value
    c.effective_date = ED
    s.commit()
    s.close()

    def work(i):
        s = Session()
        try:
            cut.complete_cutover(s, cid, actor=uuid.uuid4())
            s.commit(); return "ok"
        except (IntegrityError, cut.OpeningCutoverStateError):
            s.rollback(); return "rejected"
        finally:
            s.close()

    results, overlap = _barrier_run(2, work)
    assert overlap < 0.5
    chk = Session()
    n = chk.execute(select(func.count()).select_from(OpeningCutoverSnapshot).where(
        OpeningCutoverSnapshot.company_id == cid)).scalar()
    chk.close()
    assert n == 1          # exactly one snapshot for the completion
    engine.dispose()


def test_company_isolation_concurrent():
    from app.services import opening_cutover as cut
    from app.models.opening_cutover import OpeningCutover
    engine, Session = _engine_session()
    c1 = _company(Session, "ISO1")
    c2 = _company(Session, "ISO2")
    barrier = threading.Barrier(2)
    out = [None, None]

    def runner(cid, idx):
        barrier.wait()
        s = Session()
        try:
            cut.get_or_create(s, cid, actor=uuid.uuid4())
            s.commit(); out[idx] = "ok"
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(runner, c1, 0); f2 = ex.submit(runner, c2, 1)
        f1.result(); f2.result()
    assert out == ["ok", "ok"]
    chk = Session()
    assert chk.execute(select(func.count()).select_from(OpeningCutover).where(
        OpeningCutover.company_id == c1)).scalar() == 1
    assert chk.execute(select(func.count()).select_from(OpeningCutover).where(
        OpeningCutover.company_id == c2)).scalar() == 1
    chk.close()
    engine.dispose()
