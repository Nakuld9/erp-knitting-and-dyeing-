# Stage 17 — H1 Test & Acceptance Plan (to run after CA approval)

**Branch:** feat/multi-company-production-ready · **Base commit:** 680c969 · **Status:** Plan only —
**no tests implemented** (no CA approval). All future tests use isolated test companies + in-memory/PG
DB, enable the A-1 gate only for the isolated test company, and **never** enable a real company or
weaken the gate. Maps each test to the CA decision it depends on.

## Acceptance gate (must all hold before go-live of H1)

A1. `Σ conversion_accrual.open_amount (company) == GL 2020 credit balance (company)` at all times.
A2. Clearing reduces GL 2020 and accrual open in lock-step; reversal restores both.
A3. `trial_balance` balanced and `production_ledger_reconciliation` reconciled after every operation.
A4. No existing finance/costing test regressed; full regression green on SQLite **and** PostgreSQL.

## Test matrix

| # | Test | Depends on | Expected |
|---|------|-----------|----------|
| T1 | Grey valuation creates an OPEN accrual == 2020 credit | D3 | one row; amounts tie |
| T2 | Internal dyeing completion creates an OPEN accrual == 2020 credit | D3 | one row; amounts tie |
| T3 | Backfill reconstructs accruals for pre-existing 2020 vouchers | D3 | A1 holds; posts nothing |
| T4 | **Full clearing** to the approved account | D1,D2 | 2020 open→0; status CLEARED; balanced voucher |
| T5 | **Partial clearing** | D1,D2,D5 | cleared<accrued; status PARTIAL; open=accrued−cleared |
| T6 | Clearing credit leg == CA-approved account (config-driven) | D2 | correct account used |
| T7 | Unpaid accrual (no clearing) | D3 | open==accrued; appears in outstanding report |
| T8 | **Idempotency**: duplicate clearing_reference | D6 | no-op; no 2nd voucher; amounts unchanged |
| T9 | **Over-clear** (amount>open) | D6 | rejected; no posting; state unchanged |
| T10 | Clear a CLEARED/REVERSED accrual | D6 | rejected |
| T11 | **Concurrency** (two clearings on one accrual, PG) | D6 | row-locked; no over-clear |
| T12 | **Reversal** of a clearing restores open; reversed ref not reusable | D6 | open restored; reject reuse |
| T13 | Reversal of an accrual voucher marks row REVERSED; A1 holds | D3 | consistent |
| T14 | **Payroll/payment linkage** recorded + drill-down resolves | D5 | source_link set |
| T15 | **Accrued-vs-actual variance** to the CA variance account (over/under) | D4 | sign correct; posts to named account |
| T16 | **Month-end reconciliation** tie-out (A1) + ageing buckets | — | is_reconciled true; ages correct |
| T17 | **Maker-checker**: maker≠checker required; pay-without-approval rejected | D6 | enforced |
| T18 | **Company/factory isolation** | — | A's clearing leaves B's accruals/2020 untouched |
| T19 | **A-1 gate**: clearing while gate OFF → PostingDisabledError, no side effects | — | blocked, clean |
| T20 | Migration (new tables) up/down/re-up on SQLite **and** PostgreSQL | — | single head; clean |

## Not executed

No H1 test is implemented in Stage 17. This is the acceptance contract for the implementation that
follows written CA approval of D1–D6. Until then it remains a plan; the A-1 gate stays default-OFF and
no real company is enabled.
