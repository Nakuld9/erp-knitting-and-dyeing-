# Stage 16 — PostgreSQL Verification Report

**Branch:** feat/multi-company-production-ready · **Base commit:** a6e9d32 · **Date:** 2026-12-24
**PostgreSQL version:** **PostgreSQL 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)** · **Migration head:**
`0042_multi_gstin_workflows` · **DSN:** `postgresql+psycopg2://erp:***@localhost:5432/erp_test`.

A real PostgreSQL 16 cluster was available, so the new Stage 16 tests were **executed on PostgreSQL**,
not only SQLite. SQLite results are reported separately and are **not** presented as PG evidence.

## 1. Commands (reproducible)

```bash
sudo pg_ctlcluster 16 main start
export DATABASE_URL="postgresql+psycopg2://erp:erp@localhost:5432/erp_test"
cd backend
.venv/bin/python -m pytest -p no:warnings tests/test_posting_gate_coverage_s16.py -q
```

## 2. Results

| Check | Status |
|-------|--------|
| 10 Stage 16 gate-OFF workflow tests on PostgreSQL 16.16 | **PASS (10/10)** |
| Transaction rollback (no committed partial write after a blocked post) | **PASS** — each test asserts a company snapshot unchanged after `rollback` on real PG MVCC |
| Company isolation | **PASS** — `test_isolation_company_b_unaffected` on PG |

## 3. Critical-test repetition on PostgreSQL (carried forward)

The core gate controls were already exercised on PostgreSQL in Stage 15 and remain valid:
- Gate-OFF no committed partial write via a **second connection**, concurrent posting vs disable,
  reversal, GSTIN uniqueness/lifecycle, cross-company isolation, concurrent GSTIN selection, snapshot
  persistence — all PASS (`STAGE15_POSTGRESQL_VERIFICATION_REPORT.md`). Stage 16 adds **10 more
  workflow entry points** verified on PG.

## 4. Not run on PostgreSQL

The **NOT RUN** / **BLOCKED** workflows in the coverage matrix (trading returns, year-end, job-work,
overhead, quality, GST ITC/utilisation, intercompany) have **no dedicated test on either engine** yet,
so they are not claimed as PG-verified. Intercompany is **BLOCKED** by the single-DB harness.

## 5. Environment limitations

- Local disposable PG 16 (not production topology); single database with fresh-schema-per-test
  (standard PG test mode for this repo). Multi-node / replica behaviour not exercised.
- `test_posting_gate_coverage_s16.py` runs on whichever engine `DATABASE_URL` selects; it is not
  SQLite-only and does not self-skip.

## 6. Safety

No GL mapping / policy / tax / opening-balance change; A-1 gate unchanged; all real-company gates OFF;
no company enabled; no real postings. Not a production-readiness claim.
