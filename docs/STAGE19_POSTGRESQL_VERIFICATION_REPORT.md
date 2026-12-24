# Stage 19 — PostgreSQL Verification Report

**Branch:** feat/multi-company-production-ready · **Base commit:** bb6abac · **Date:** 2026-12-24
**PostgreSQL version:** **PostgreSQL 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)** · **Migration head:**
`0042_multi_gstin_workflows` · **DSN:** `postgresql+psycopg2://erp:***@localhost:5432/erp_test`.

A real PostgreSQL 16 cluster was available, so the new Stage 19 tests were **executed on PostgreSQL**.
SQLite results are reported separately and are **not** presented as PG evidence.

## 1. Commands (reproducible)

```bash
sudo pg_ctlcluster 16 main start
export DATABASE_URL="postgresql+psycopg2://erp:erp@localhost:5432/erp_test"
cd backend
.venv/bin/python -m pytest -p no:warnings \
  tests/test_posting_gate_coverage_s19.py tests/test_intercompany_gate_s19.py -q
```

## 2. Results

| Check | Status |
|-------|--------|
| Part A gate-OFF (year-end, job-work, overhead, isolation) on PostgreSQL | **PASS (4/4)** |
| Part B intercompany saga harness on PostgreSQL | **PASS (4/4)** |
| Transaction rollback (no committed partial write after a blocked post / compensated leg) | **PASS** — snapshots unchanged after rollback; compensation nets to zero on real PG MVCC |
| Company / cross-company isolation | **PASS** |

## 3. Multi-node verification

**NOT RUN.** This environment provides a single local PostgreSQL 16 node, not a multi-node (primary +
replica / failover) topology. Multi-node behaviour is therefore not claimed.

Reproducible instructions for a genuine multi-node run:
```bash
# Primary + streaming replica (example, two nodes)
#  1. Start a primary PG 16, create the erp DB, run: alembic upgrade head
#  2. pg_basebackup the primary into a standby data dir; set primary_conninfo; start the standby
#  3. Point DATABASE_URL at the primary for writes; verify replica receives the gate/voucher rows
#  4. Re-run the Stage 19 suites against the primary; confirm replica lag + read-after-write
# For DB-per-company (true two-database intercompany): create two databases, configure the company
# router to each, and run the saga so the seller leg writes DB-A and the buyer leg DB-B; verify
# cross-database compensation timing. This requires the multi-database router config, not available
# in this single-DB test environment.
```

## 4. Not run on PostgreSQL

The **NOT RUN** workflows (trading returns, quality finishing, GST ITC/utilisation) have no dedicated
test on either engine yet, so they are not claimed PG-verified. True two-physical-database intercompany
and multi-node PG are **NOT RUN** (single-node, single-DB environment).

## 5. Environment limitations

Local disposable PG 16, single node, single database with fresh-schema-per-test (standard PG test mode
for this repo). Replica/failover and DB-per-company routing not exercised.

## 6. Safety

No GL mapping / policy / tax change; A-1 gate unchanged; all real-company gates OFF; no company
enabled; no real postings. Not a production-readiness claim.
