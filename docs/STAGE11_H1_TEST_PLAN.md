# Stage 11 — H1 Test Plan (covering H1-1 … H1-6)

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Status:** Test plan
only — **no tests are implemented here** (implementation follows CA approval + H1 build). All future
tests use **isolated test companies + in-memory DB**, explicitly enable the A-1 gate only for the
isolated test company, and **never** enable a real company or weaken the gate.

Current read-only evidence (this stage): `tests/test_payroll.py`, `tests/test_production_accounting.py`,
`tests/test_e2e_grey_to_dyed_sales.py`, `tests/test_posting_gate*.py` → **34 passed**, confirming the
AS-IS flow documented in `STAGE11_H1_TECHNICAL_FLOW_AUDIT.md`.

## Mapping: each H1 item + CA decision → tests

### H1-1 — Accrual register (capture)  [CA: Scope]
| # | Test | Expected |
|---|------|----------|
| 1.1 | Grey valuation creates an OPEN accrual == 2020 credit | one row, amounts tie |
| 1.2 | Internal dyeing completion creates an OPEN accrual == 2020 credit | one row, amounts tie |
| 1.3 | Backfill reconstructs accruals for pre-existing 2020 vouchers | R-2020-A holds, posts nothing |
| 1.4 | Reversing an accrual voucher marks the row REVERSED, open→0 | status + GL consistent |

### H1-2 — Clearing engine  [CA: D1 capitalise/expense, D2 account]
| # | Test | Expected |
|---|------|----------|
| 2.1 | Full clearing to the approved account | 2020 open→0, status CLEARED, balanced voucher |
| 2.2 | Partial clearing | cleared < accrued, status PARTIAL, open = accrued−cleared |
| 2.3 | Clearing credit leg == CA-approved account (config-driven) | correct account used |
| 2.4 | Unpaid accrual (no clearing) | open == accrued; appears in outstanding report |

### H1-3 — Payroll / payment linkage  [CA: D5 granularity/linkage]
| # | Test | Expected |
|---|------|----------|
| 3.1 | Clearing linked to a payroll run records source_link | drill-down resolves |
| 3.2 | Clearing linked to a supplier payment records source_link | drill-down resolves |
| 3.3 | Manual approved journal linkage | source_link_type=MANUAL, actor recorded |

### H1-4 — Duplicate-clearing prevention  [CA: D6 authorisation]
| # | Test | Expected |
|---|------|----------|
| 4.1 (T1) | Duplicate clearing_reference | no-op, no second voucher, amounts unchanged |
| 4.2 (T2) | Over-clear (amount > open) | rejected, no posting, state unchanged |
| 4.3 (T3) | Clear a CLEARED/REVERSED accrual | rejected |
| 4.4 (T4) | Concurrent clearings on one accrual (PG) | row-locked, no over-clear |
| 4.5 (T6) | Reverse a clearing then re-clear | open restored; reversed reference cannot be reused |
| 4.6 (T7) | Clear while A-1 gate OFF | PostingDisabledError, no side effects |

### H1-5 — Month-end reconciliation + outstanding report
| # | Test | Expected |
|---|------|----------|
| 5.1 | Sub-ledger open == GL 2020 (tie-out) | is_reconciled true |
| 5.2 | Aging buckets correct | 0-30/31-60/61-90/90+ counts |
| 5.3 | No-activity company | total_open 0, reconciled true |
| 5.4 | Company isolation | A's report excludes B |

### H1-6 — Accrued-vs-actual variance  [CA: D4 variance policy/account]
| # | Test | Expected |
|---|------|----------|
| 6.1 | Over-accrual (accrued > actual) | variance to CA variance account, sign correct |
| 6.2 | Under-accrual (accrued < actual) | variance opposite sign |
| 6.3 | No variance policy approved | variance report not produced / no posting |

## Cross-cutting (every H1 item)
- **Isolation:** one company's accruals/clearings never affect another's (dedicated test).
- **A-1 gate:** every posting path refused when the gate is OFF; permitted only in the isolated test
  company when explicitly enabled.
- **Reconciliation after each op:** `trial_balance` balanced; `production_ledger_reconciliation`
  reconciled; R-2020-A holds.
- **Full regression** green; no existing finance/costing test regressed.
- **Migrations** (for H1 tables) up/down/re-up on SQLite; PG where a cluster is available.

## Not executed
No H1 test is implemented in Stage 11. This plan is the acceptance contract for the H1 build that
follows CA approval.
