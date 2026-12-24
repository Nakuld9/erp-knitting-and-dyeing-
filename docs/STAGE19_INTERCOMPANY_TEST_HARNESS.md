# Stage 19 — Intercompany Multi-Database Test Harness

**Branch:** feat/multi-company-production-ready · **Base commit:** bb6abac · **Date:** 2026-12-24
**File:** `backend/tests/test_intercompany_gate_s19.py` (4 tests). Closes the Stage 16 **BLOCKED** item.

## 1. What the saga does

`accounting/intercompany_saga.post_intercompany_saga(control_db, seller_company_id, buyer_company_id,
taxable, idempotency_key, …)`:
1. Records an `IntercompanyTxn` in the control DB, keyed by `idempotency_key` (duplicate guard).
2. Posts the **seller leg** in company A (`ICSAGA:{key}:SELL`) via `post_voucher`.
3. Posts the **buyer leg** in company B (`ICSAGA:{key}:BUY`) via `post_voucher`.
4. On **seller-leg failure** → status `FAILED` (nothing committed in A). On **buyer-leg failure** →
   **compensate** the seller leg (`ICSAGA:{key}:SELL-REV`) → status `COMPENSATED`. On success →
   `COMPLETED`. `require_live_flag` guards production (separate from A-1).

## 2. Harness design

- **Single control database, two company rows.** The company router falls back to the test database,
  so both legs post there — exactly as the existing `test_intercompany_saga.py` does. This exercises
  the **saga logic + the real per-company A-1 gate**; it does not spin up two physical databases.
- Setup seeds company A (DEMO) and B (`ICGB`) with chart/periods/posting-rules and reciprocal approved
  `IntercompanyAccountMapping` rows. The **A-1 gate is OFF for both by default**; each test enables it
  per company as the scenario requires. Marker `real_posting_gate` runs the genuine gate;
  `require_live_flag=False` only bypasses the intercompany production flag.

## 3. Scenarios verified (all PASS, SQLite + PostgreSQL 16.16)

| Scenario | Assertion |
|----------|-----------|
| **Gate OFF in seller** (first leg) | saga `FAILED`; no `SELL` or `BUY` voucher committed |
| **Gate OFF in buyer** (second leg) | seller `SELL` posts then `SELL-REV` compensates (net zero); status `COMPENSATED`; no `BUY` voucher — **rollback/compensation on second-leg block** |
| **Both enabled** | `COMPLETED`; exactly one `SELL` + one `BUY` |
| **Retry same key** | same `IntercompanyTxn` returned — **idempotency / duplicate prevention** |
| **Cross-company gate isolation** | enabling A does not enable B |
| **Both-ledger reconciliation** | after compensation, company A nets to zero (SELL vs SELL-REV); company B untouched |

## 4. Distributed-transaction limitations (honest)

- **Not a true two-database atomic transaction.** The saga is a **compensation-based** pattern
  (saga/SEC), not 2-phase commit: the seller leg commits, then the buyer leg is attempted; a buyer
  failure is handled by a **compensating reversal**, not an atomic rollback of both. This is by design
  (cross-database atomicity is not available), and the test verifies the compensation path.
- **The harness uses one physical database** for both companies (router fallback). A **true
  two-PostgreSQL-database** run (each company in its own DB, real cross-connection commit/rollback
  timing) is **NOT RUN** here — the DB-per-company routing requires a multi-database environment. See
  `STAGE19_POSTGRESQL_VERIFICATION_REPORT.md` for reproducible instructions.
- **Window between legs:** if the process dies after the seller commit but before buyer/compensation,
  the saga is left non-terminal (`SELLER_POSTED`); `advance_saga` drives it to a terminal state on
  retry. This recovery path is logic-tested but a crash-in-the-window test is not included.

## 5. Safety

A-1 gate unchanged; all real-company gates OFF; no company enabled; no real postings; no GL mapping or
policy change. Not a production-readiness claim.
