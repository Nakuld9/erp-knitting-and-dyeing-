# Stage 18 — Payroll Payment Acceptance & Test Plan (to run after approval)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Status:** Plan only —
**no tests implemented** (no M1–M8 approval). Future tests use isolated test companies + in-memory/PG
DB, enable the A-1 gate only for the isolated test company, and never enable a real company or weaken
the gate. Each test maps to the decision it depends on.

## Baseline (assertable now, read-only)

| # | Test | Expected |
|---|------|----------|
| B1 | `run_payroll` credits 2030 by net; balanced PRV voucher | 2030 credit == Σ net |
| B2 | `run_payroll` idempotent per period | 2nd run → already_posted; no 2nd voucher |
| B3 | No service debits 2030 (only generic journal can) | documents the gap |
| B4 | Reversing a run (manual) debits 2030 back (whole voucher) | 2030 nets to 0 |
| B5 | Salary payment while A-1 gate OFF (via any posting path) | PostingDisabledError, no side effects |

## Acceptance gate (before go-live of the control)

A1. `Σ (run.total_net) − Σ (salary payments to 2030) == GL 2030 balance (company)` at all times.
A2. A payment reduces GL 2030 and payslip/run outstanding in lock-step; a reversal restores both.
A3. `trial_balance` balanced after every operation; full regression green on SQLite **and** PostgreSQL.
A4. No existing payroll/banking/accounting test regressed.

## Future test matrix

| # | Test | Depends on | Expected |
|---|------|-----------|----------|
| T1 | Full batch payment of a run | M1,M5 | Dr 2030 / Cr bank; run PAID; outstanding→0 |
| T2 | Partial payment | M5 | run PARTIAL; outstanding = net − paid |
| T3 | Multiple batches fully pay a run | M5 | cumulative paid == net; PAID |
| T4 | Per-employee allocation | M5 | each payslip paid_amount/outstanding correct |
| T5 | **Duplicate** batch reference | — | no-op; no 2nd voucher |
| T6 | **Overpayment** (allocation > payslip outstanding) | — | rejected; no posting |
| T7 | Pay a run already fully PAID | — | rejected |
| T8 | **Concurrency** (two batches on one run, PG) | — | row-locked; no over-pay |
| T9 | **Maker-checker**: maker≠checker; pay-without-approval rejected | M2 | enforced |
| T10 | **Reversal** of a PAID batch restores paid_amount; reversed ref not reusable | — | consistent |
| T11 | **Advances/loan** recovery nets against net pay (per policy) | M4 | outstanding net-of-advance |
| T12 | Statutory deductions (2031-2050) unaffected by salary payment | M8 | separate liabilities intact |
| T13 | **Statutory payment** batch (if in scope) | M8 | 2031-2050 cleared per policy |
| T14 | **Factory attribution** scoping | M3 | correct factory/company scope |
| T15 | **Period attribution** | — | payment tied to the run's period |
| T16 | **Reconciliation** tie-out (A1) + unpaid ageing buckets | — | is_reconciled true; ages correct |
| T17 | Ad-hoc 2030 journal flagged as exception | — | appears in exception list |
| T18 | **Company isolation** | — | A's payment leaves B's 2030 untouched |
| T19 | **A-1 gate** OFF → payment refused, no side effects | — | blocked, clean |
| T20 | Migration (new tables) up/down/re-up on SQLite **and** PostgreSQL | — | single head; clean |

## Not executed

No payment test is implemented in Stage 18. This is the acceptance contract for the implementation
that follows written M1–M8 approval. Until then it remains a plan; the A-1 gate stays default-OFF and
no real company is enabled.
