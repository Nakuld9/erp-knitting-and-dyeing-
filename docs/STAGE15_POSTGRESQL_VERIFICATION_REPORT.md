# Stage 15 — PostgreSQL Verification Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 659c406 · **Date:** 2026-12-24
**PostgreSQL version:** **PostgreSQL 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)** · **Migration head:**
`0042_multi_gstin_workflows` · **Driver:** psycopg2 · **DSN:** `postgresql+psycopg2://erp:***@localhost:5432/erp_test`.

A real PostgreSQL 16 cluster **was available** in this environment, so the Stage 13/14 PG plans were
**executed**. Every check below is labelled PASS / FAIL / NOT RUN / BLOCKED and distinguishes code vs
test evidence.

## 0. Defect found & fixed (migration downgrade)

Running the PG migration down-revision surfaced a **real defect** in the Stage-10/14 migration
**downgrades** (not the posting engine, not the upgrades): `batch_alter_table` defers operations to
context exit, so the `try/except` guard around `drop_constraint` never caught PostgreSQL's
"constraint does not exist", breaking `alembic downgrade` on PG. **Fix (minimal, documented):**
`0041` and `0042` downgrades are now dialect-aware — PostgreSQL drops FK/index/columns with
`IF EXISTS`; SQLite keeps `batch_alter_table`. Upgrades unchanged; no GL mapping/policy/schema-at-head
change. Re-verified on both engines.

## 1. Commands (reproducible)

```bash
sudo pg_ctlcluster 16 main start
sudo -u postgres psql -c "CREATE ROLE erp LOGIN PASSWORD 'erp' SUPERUSER;" -c "CREATE DATABASE erp_test OWNER erp;"
export DATABASE_URL="postgresql+psycopg2://erp:erp@localhost:5432/erp_test"
cd backend
# migration round-trip (0042 -> 0039 exercises 0042,0041,0040 down)
.venv/bin/alembic upgrade head
.venv/bin/alembic downgrade 0039_audit_tenant_attribution
.venv/bin/alembic upgrade head
# suites on PG
.venv/bin/python -m pytest -p no:warnings tests/test_multi_gstin.py tests/test_multi_gstin_workflows.py \
  tests/test_posting_gate.py tests/test_posting_gate_workflows.py tests/test_posting_gate_coverage.py -q
.venv/bin/python -m pytest -p no:warnings tests/test_pg_stage15.py tests/test_gst_e2e_stage15.py -q
```

## 2. Results

| # | Check | Status | Evidence |
|---|-------|--------|----------|
| A1 | Migration upgrade / downgrade / re-upgrade incl. 0040, 0041, 0042 | **PASS** | `up=0`, `down=0` to 0039, `reup=0`; head `0042_multi_gstin_workflows` (after the downgrade fix) |
| A2 | Posting-gate OFF: no committed partial write (second connection) | **PASS** | `test_pg_stage15.py::test_gate_off_no_committed_write_second_connection` — blocked post; a second `SessionLocal()` connection sees unchanged committed voucher count |
| A3 | Concurrent posting vs gate disable | **PASS** | `test_disable_committed_in_other_session_blocks_post` — a disable committed on another connection blocks the post (READ COMMITTED) |
| A4 | Reversal under PostgreSQL | **PASS** | `test_posting_gate.py` (direct `reverse_voucher`) + `test_posting_gate_coverage.py::test_order_cancellation_reversal_blocked_no_side_effects` ran green on PG |
| A5 | GST registration uniqueness + lifecycle constraints | **PASS** | `test_multi_gstin.py` (create/activate/deactivate/effective, unique `(company,gstin)`) green on PG |
| A6 | Cross-company isolation | **PASS** | `test_multi_gstin*.py` isolation cases + `test_cross_company_registration_rejected` green on PG |
| A7 | Concurrent GSTIN selection + posting | **PASS** | `test_pg_stage15.py::test_concurrent_gstin_selection_two_sessions` — two connections post under different GSTINs; a third sees both distinct snapshots committed |
| A8 | GSTIN snapshot persistence | **PASS** | `test_pg_stage15.py::test_gstin_snapshot_persists_across_connections` — snapshot intact on a second connection after the registration is deactivated |

**PG suites executed:** GST + gate suites **46 passed**; Stage-15 PG-specific **4 passed**; Stage-15
Part-B e2e **6 passed** — all on PostgreSQL 16.16.

## 3. Environment limitations

- The cluster is a local, disposable PG 16 started for this session (not the production topology).
  The app's default runtime is DB-per-company; this verification used a single PG database with the
  test harness's fresh-schema-per-test (`create_all`), which is the standard PG test mode for this
  repo. True multi-node / replica behaviour was not exercised.
- Concurrency checks A3/A7 use **deterministic ordering across real connections** rather than
  wall-clock races; this proves the committed-visibility and isolation semantics without flakiness.
- `test_pg_stage15.py` **auto-skips on SQLite** (second-connection MVCC is meaningless there), so it
  runs only when `DATABASE_URL` points at PostgreSQL.

## 4. Safety

No GL mapping, GST rate, policy, opening balance or inventory valuation changed; A-1 gate unchanged
and all real-company gates OFF; no real postings; no company enabled. Only migration **downgrades**
were corrected (defect above). Not a production-readiness claim.
