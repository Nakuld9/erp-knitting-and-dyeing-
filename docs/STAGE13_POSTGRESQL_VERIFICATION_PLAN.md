# Stage 13 — PostgreSQL Verification Plan (Posting Gate)

**Branch:** feat/multi-company-production-ready · **Base commit:** 393ade4 · **Date:** 2026-12-23
**Status of execution:** **NOT RUN in this environment** — no PostgreSQL cluster is available here. The
Stage 13 gate tests ran on **SQLite only**. This document is the plan + rationale for a PG run.

## 1. Why PG matters for the gate

The gate check sits inside `post_voucher` / `reverse_voucher` and is engine-agnostic (a Python read of
a gate row). The PG-specific concerns are **transactional** and **concurrency** behaviour around a
*rejected* posting:

- **Transaction rollback:** when the gate raises mid-service, the service has often already created
  non-posting rows (stock layer, document, payroll run). On PG these are real row writes in the
  transaction; the test must prove the caller's `ROLLBACK` discards them so **nothing commits**.
  (SQLite proves this logically; PG proves it under real MVCC.)
- **Row-level locking:** the gate read + any `SELECT … FOR UPDATE` in posting/numbering behave
  differently on PG vs SQLite (SQLite ignores `FOR UPDATE`). A concurrent enable/disable racing a post
  must not let a disabled company post.

## 2. How this project already runs PG tests

The repo has a PG-gated concurrency suite (`tests/*_pg_concurrency.py`) that runs only when a
PostgreSQL URL is configured (skipped otherwise). The same harness is used here: set the PG
`DATABASE_URL`, run, and the PG-marked tests execute.

## 3. Planned PG checks for the gate

| # | Check | Method |
|---|-------|--------|
| PG1 | Gate-OFF rejection + **true rollback** leaves zero committed rows | Run the S13 + C2 gate tests against PG; after each `PostingDisabledError`, open a **second connection** and assert the committed voucher/stock/balance counts are unchanged (not just same-session) |
| PG2 | Concurrent **disable vs post** race | Two sessions: A posts while B disables the company; assert no post succeeds once disabled, no partial commit |
| PG3 | Concurrent posts under a just-enabled company | Confirm the gate read sees the committed enable; no phantom rejection/acceptance |
| PG4 | Idempotency under concurrency with gate ON then OFF | Re-post same reference across sessions; exactly one voucher; gate OFF blocks a *new* reference |
| PG5 | Reversal gate under PG | `reverse_voucher` path (e.g. `production.cancel_order`) rejected when OFF; rollback clean |

## 4. Harness notes

- Use the existing `*_pg_concurrency.py` pattern (separate real connections, not the shared in-memory
  session) so PG1's "second connection" assertion is meaningful.
- The suite-wide gate auto-enable fixture must be bypassed (the `real_posting_gate` marker already does
  this) so the real gate runs on PG too.
- Migrations: `0040_posting_gate` and `0041_multi_gstin` are written PG-safe (named FK on PG;
  `batch_alter_table` no-ops on PG). A PG `upgrade → downgrade → upgrade` should be run as part of PG5
  setup.

## 5. Current status

- **SQLite:** Stage 13 gate tests **pass** (rollback-based no-side-effect proof).
- **PostgreSQL:** **not executed** (no cluster). This is a **recorded limitation**, not a failure. The
  gate logic is engine-agnostic and the rollback proof holds logically on SQLite; PG1–PG5 remain to be
  run where a cluster is available before any production claim.
