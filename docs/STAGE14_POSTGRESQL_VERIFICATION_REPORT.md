# Stage 14 — PostgreSQL Verification Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 646b127 · **Date:** 2026-12-24
**Status:** **NOT RUN** — no PostgreSQL cluster is available in this environment. All Stage 14 tests
and the migration proof ran on **SQLite**. This report lists the exact PG tests to run and the
reproducible commands.

## 1. What was verified (SQLite)

- Migration `0042_multi_gstin_workflows`: `upgrade → downgrade → upgrade` clean; single head.
- 11 Stage 14 workflow tests pass; full regression green (see
  `STAGE14_MULTIGSTIN_TEST_REPORT.md`).

## 2. PG tests to run (minimum set from the task)

| # | Check | How |
|---|-------|-----|
| PG-A | Migration upgrade / downgrade / re-upgrade on PG | `alembic upgrade head`, `alembic downgrade 0041_multi_gstin`, `alembic upgrade head` against the PG URL |
| PG-B | GST registration uniqueness + lifecycle constraints | run `tests/test_multi_gstin.py` + `tests/test_multi_gstin_workflows.py` on PG (unique `(company_id, gstin)`; active/effective lifecycle) |
| PG-C | Company isolation | `test_cross_company_registration_rejected` + isolation cases on PG |
| PG-D | Concurrent registration selection + invoice posting | two real PG connections: one posts an invoice selecting a registration while another deactivates it; assert no post under a now-invalid registration, no partial commit (mirror the existing `*_pg_concurrency.py` harness) |
| PG-E | Snapshot persistence | post a document under a registration on PG, change/deactivate the registration, re-read in a **second connection**: snapshot unchanged and committed |

## 3. Reproducible commands

```bash
# Start a disposable PostgreSQL (example)
docker run -d --name erp-pg -e POSTGRES_PASSWORD=pg -e POSTGRES_DB=erp -p 5432:5432 postgres:16

export DATABASE_URL="postgresql+psycopg://postgres:pg@localhost:5432/erp"

cd backend
# PG-A: migration round-trip
.venv/bin/alembic upgrade head
.venv/bin/alembic downgrade 0041_multi_gstin
.venv/bin/alembic upgrade head

# PG-B/C/E: run the multi-GSTIN suites against PG
.venv/bin/python -m pytest -p no:warnings tests/test_multi_gstin.py tests/test_multi_gstin_workflows.py -q

# PG-D: run the PG concurrency suites (these self-skip without a PG URL)
.venv/bin/python -m pytest -p no:warnings tests/ -k pg_concurrency -q
```

## 4. Status

- **PG-A…PG-E: NOT EXECUTED** here (no cluster). The migration is written PG-safe (named FKs on PG;
  `batch_alter_table` no-ops on PG), and the selection/validation logic is engine-agnostic, so risk is
  low — but these must be run on a real cluster before any production claim. Recorded as a limitation
  in `STAGE14_REMAINING_GAPS.md`.
