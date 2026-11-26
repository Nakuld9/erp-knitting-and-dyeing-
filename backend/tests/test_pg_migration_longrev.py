"""Stage 7A — Alembic version column must hold long revision ids on PostgreSQL.

Revision ids like ``0036_opening_reconciliation_foundation`` (38 chars) exceed Alembic's
default ``alembic_version.version_num VARCHAR(32)``. On PostgreSQL a fresh
``alembic upgrade head`` would fail with ``StringDataRightTruncation``; the env hook
widens the column first. These tests guard that fix.

The PostgreSQL parts run only when ``PG_TEST_URL`` points at a real server (so they are
skipped in the default SQLite run); the length-invariant test runs everywhere.
"""
from __future__ import annotations

import os
import pathlib

import pytest
from sqlalchemy import create_engine, inspect, text

from app.core.alembic_support import VERSION_NUM_LENGTH, ensure_wide_version_column

PG_URL = os.environ.get("PG_TEST_URL")
_pg = pytest.mark.skipif(not PG_URL, reason="PG_TEST_URL not set (needs a real PostgreSQL)")


def _revision_ids():
    versions = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions"
    ids = []
    for f in versions.glob("*.py"):
        for line in f.read_text().splitlines():
            s = line.strip()
            if s.startswith("revision ="):
                ids.append(s.split("=", 1)[1].strip().strip("'\""))
                break
    return ids


def test_every_revision_id_fits_version_column():
    """No revision id may exceed the width we size the version column to."""
    ids = _revision_ids()
    assert ids, "expected to find Alembic revision ids"
    longest = max(ids, key=len)
    assert len(longest) <= VERSION_NUM_LENGTH, f"{longest} ({len(longest)}) exceeds {VERSION_NUM_LENGTH}"
    # Regression guard: the specific id that broke PostgreSQL is present and > 32 chars.
    assert any(len(i) > 32 for i in ids)


@_pg
def test_widen_creates_table_when_absent():
    eng = create_engine(PG_URL, future=True)
    with eng.connect() as c:
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))
        c.commit()
        ensure_wide_version_column(c)
        c.commit()
        cols = {col["name"]: col for col in inspect(c).get_columns("alembic_version")}
        assert cols["version_num"]["type"].length == VERSION_NUM_LENGTH
        # a 38-char id now inserts without truncation
        c.execute(text("INSERT INTO alembic_version (version_num) VALUES "
                       "('0036_opening_reconciliation_foundation')"))
        c.commit()
        c.execute(text("DROP TABLE alembic_version"))
        c.commit()
    eng.dispose()


@_pg
def test_widen_alters_existing_narrow_column():
    eng = create_engine(PG_URL, future=True)
    with eng.connect() as c:
        c.execute(text("DROP TABLE IF EXISTS alembic_version"))
        c.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL, "
                       "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"))
        c.commit()
        assert inspect(c).get_columns("alembic_version")[0]["type"].length == 32
        ensure_wide_version_column(c)
        c.commit()
        assert inspect(c).get_columns("alembic_version")[0]["type"].length == VERSION_NUM_LENGTH
        c.execute(text("DROP TABLE alembic_version"))
        c.commit()
    eng.dispose()
