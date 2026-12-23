# Stage 13 — Gate-OFF Integration Test Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 393ade4 · **Date:** 2026-12-23
**New test file:** `backend/tests/test_posting_gate_coverage.py` (6 tests, module marker
`real_posting_gate` → the genuine fail-closed gate runs). No production code changed.

## 1. What each test proves

Pattern per workflow: enable the gate → seed masters/stock and build the chain to just before the
target posting (opening postings happen **under approval**) → commit a baseline → **disable the gate**
→ attempt the posting → assert it raises `PostingDisabledError` → `rollback` → assert the company
snapshot (voucher count, journal-line count, valuation layers, inventory transactions, trial-balance
totals + balanced flag) **equals the baseline**.

| # | Test | Workflow / service | Result |
|---|------|--------------------|--------|
| 1 | `test_dyeing_completion_blocked_no_side_effects` | `dyeing.complete_job` (DYED_PRODUCE) | **PASS** |
| 2 | `test_cogs_dispatch_delivery_blocked_no_side_effects` | `order_lifecycle.create_delivery` (COGS) | **PASS** |
| 3 | `test_customer_receipt_blocked_no_side_effects` | `banking.customer_receipt` | **PASS** |
| 4 | `test_supplier_payment_blocked_no_side_effects` | `banking.supplier_payment` | **PASS** |
| 5 | `test_order_cancellation_reversal_blocked_no_side_effects` | `production.cancel_order` → `reverse_voucher` | **PASS** |
| 6 | `test_isolation_second_company_unaffected` | company isolation at this layer | **PASS** |

**All 6 passed.** For each blocked workflow the assertions confirm: ✅ gate error raised · ✅ no voucher
created · ✅ no journal lines created · ✅ no stock movement (valuation layers + inventory transactions
unchanged) · ✅ no inventory-valuation / balance change (trial-balance totals unchanged) · ✅ no partial
transaction after rollback · ✅ company isolation.

## 2. Side effects found

**None.** No workflow mutated stock, inventory valuation, balances or any financial record before the
gate rejected the posting (verified by the before/after snapshot being identical after rollback).

## 3. Defects found

**None.** No posting-engine or workflow defect was found; no code fix was required or made. (Per the
task, a fix would have been stopped-and-reported separately.)

## 4. Full regression

`.venv/bin/python -m pytest` (whole suite, with Stage 13): **1,170 collected · 1,079 passed · 0 failed · 0 errors · 91 skipped** (750s). The 6 new tests are additive;
no existing test regressed.

## 5. Scope boundary

- **Tested (dedicated, this stage):** dyeing completion, COGS/dispatch delivery, customer receipt,
  supplier payment, order-cancellation reversal, isolation — in addition to the C2 five
  (manufacturing, GRN/purchase, sales invoice, GST RCM, payroll) and the A-1 direct engine tests.
- **Not re-tested here:** trading, yarn-sales, intercompany, year-end, assets, and other workflows —
  gated by the same choke point but without a dedicated test yet (see
  `STAGE13_REMAINING_CONTROL_GAPS.md`), and PostgreSQL concurrency/rollback
  (`STAGE13_POSTGRESQL_VERIFICATION_PLAN.md`).

## 6. Safety

A-1 gate unchanged; no real company enabled; no real postings; no GL mapping / policy / opening
balance / inventory valuation changed; tests-only change; protected files untouched; main untouched.
Not a production-readiness claim.
