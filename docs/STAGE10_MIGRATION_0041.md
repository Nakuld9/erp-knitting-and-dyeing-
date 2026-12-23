# Stage 10 — Migration 0041 (multi-GSTIN) Documentation

**Revision:** `0041_multi_gstin` · **Down-revision:** `0040_posting_gate` · **Single head:** yes.
File: `backend/alembic/versions/0041_multi_gstin.py`.

## What it does (additive, reversible)

**`companies`** — adds:
- `allow_multiple_gstin` BOOLEAN NOT NULL DEFAULT false — opt-in flag for multiple active GSTINs.
  Existing rows default to false (server_default), preserving the single-active-GSTIN behaviour.

**`gst_registrations`** — adds:
- `effective_from` DATE NULL
- `effective_to` DATE NULL

**`sales_invoices`** — adds:
- `gst_registration_id` UUID NULL (FK → `gst_registrations.id`, named on PostgreSQL; indexed
  `ix_sales_invoices_gst_registration_id`)
- `seller_gstin` VARCHAR(15) NULL
- `seller_state_code` VARCHAR(2) NULL

All columns are **nullable with no backfill** — existing rows are unaffected and keep working (they
fall back to `Company.state_code`). No existing column, index, constraint, row, GL mapping or balance
is modified. The former "one active GSTIN per company" rule was an **API** rule, not a DB constraint,
so lifting it needs no migration.

## Guards & dialect handling

- `upgrade()` checks existing columns (`inspect().get_columns`) before adding — safe to re-run.
- The named FK on `sales_invoices` is created only on non-SQLite dialects (SQLite cannot `ALTER` to
  add a named FK); the column + index are created everywhere.
- `downgrade()` uses `op.batch_alter_table(...)` so **SQLite** rebuilds the table cleanly (it cannot
  `DROP COLUMN` in place, and a dropped indexed/FK column otherwise breaks the rebuild). Index and FK
  are dropped inside the batch before the columns.

## Verification performed (SQLite)

```
alembic upgrade head      -> 0041_multi_gstin   (up=0)
alembic downgrade -1      -> 0040_posting_gate  (down=0, no error)
alembic upgrade head      -> 0041_multi_gstin   (reup=0)
alembic heads             -> 0041_multi_gstin (head)   # single head
```

## PostgreSQL

The migration is written to be PG-safe (named FK created on PG; `batch_alter_table` is a no-op
wrapper on PG where plain `ALTER ... DROP COLUMN` works). A live PostgreSQL cluster was **not**
available in this environment, so the up/down/re-up proof above is **SQLite-only**; a PG rerun is a
recorded limitation (see delivery report). No data migration is involved, so risk is low.

## Rollback

`alembic downgrade 0040_posting_gate` removes all five added columns and the index/FK. Because the
columns are additive and unreferenced by existing logic when empty, rollback is clean and loses only
Stage-10 selection/snapshot data (which does not exist for pre-Stage-10 rows).
