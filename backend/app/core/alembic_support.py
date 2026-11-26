"""Helpers that keep Alembic migrations portable across backends.

Alembic creates ``alembic_version.version_num`` as ``VARCHAR(32)`` by default, but
some revision identifiers in this project are longer (e.g.
``0036_opening_reconciliation_foundation`` is 38 characters). On a length-enforcing
backend such as PostgreSQL, a fresh ``alembic upgrade head`` then fails when it stamps
that revision with ``StringDataRightTruncation``; SQLite does not enforce the declared
length so it is unaffected. This module widens the bookkeeping column (widen-only) so
stamping any revision id fits. It rewrites no migration history and renames no revision.
"""
from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

# Comfortably longer than any revision id this project uses (and than Alembic's 32).
VERSION_NUM_LENGTH = 255


def ensure_wide_version_column(connection: Connection, length: int = VERSION_NUM_LENGTH) -> None:
    """Ensure ``alembic_version.version_num`` can hold long revision ids.

    PostgreSQL only: widen an existing column, or pre-create the version table with a
    wide column so Alembic adopts it rather than creating a 32-char one. Non-enforcing
    backends (e.g. SQLite) need no action. Caller is responsible for committing.
    """
    if connection.dialect.name != "postgresql":
        return
    if inspect(connection).has_table("alembic_version"):
        connection.execute(text(
            f"ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR({length})"))
    else:
        connection.execute(text(
            f"CREATE TABLE alembic_version (version_num VARCHAR({length}) NOT NULL, "
            f"CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"))
