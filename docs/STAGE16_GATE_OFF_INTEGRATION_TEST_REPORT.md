# Stage 16 — Gate-OFF Integration Test Report

**Branch:** feat/multi-company-production-ready · **Base commit:** a6e9d32 · **Date:** 2026-12-24
**New test file:** `backend/tests/test_posting_gate_coverage_s16.py` (10 tests, marker
`real_posting_gate` → the genuine fail-closed gate runs). **Tests-only change; no production code,
GL mapping, policy, migration or posting behaviour modified.**

## 1. Method

Each test drives the **real service entry point** (not a mock, not a direct `post_voucher`), reaching
the posting step with the gate OFF, and asserts: `PostingDisabledError` raised; and a company-scoped
snapshot (voucher count, journal-line count, valuation layers, inventory transactions, trial-balance
totals + balanced flag) is **unchanged after rollback**. Setup that is itself non-posting (trading
items, warehouses, `inventory.receive` stock, sales orders, dispatch submission) runs with the gate
OFF; where realistic stock requires a prior posting (chemical GRN, opening stock), the gate is
enabled only to seed, then **disabled** before the workflow under test.

## 2. Results

| # | Test | Workflow | Result |
|---|------|----------|--------|
| 1 | `test_trading_purchase_grn_approval_blocked` | Trading purchase (GRN approval posts inventory + input GST + payable) | **PASS** |
| 2 | `test_trading_dispatch_cogs_approval_blocked` | Trading dispatch approval (COGS) | **PASS** |
| 3 | `test_yarn_dispatch_cogs_approval_blocked` | Direct yarn dispatch approval (COGS) | **PASS** |
| 4 | `test_chemical_grn_posting_blocked` | Chemical GRN posting | **PASS** |
| 5 | `test_credit_note_posting_blocked` | Sales credit note | **PASS** |
| 6 | `test_debit_note_posting_blocked` | Purchase debit note (after real received stock) | **PASS** |
| 7 | `test_stock_count_adjustment_blocked` | Stock-count shrinkage adjustment | **PASS** |
| 8 | `test_stores_receive_blocked` | Stores receipt | **PASS** |
| 9 | `test_fixed_asset_capitalize_blocked` | Fixed-asset capitalisation | **PASS** |
| 10 | `test_isolation_company_b_unaffected` | Company isolation | **PASS** |

**All 10 passed.** For each blocked workflow: ✅ gate error raised · ✅ no voucher · ✅ no journal lines
· ✅ no stock movement (valuation layers + inventory transactions unchanged) · ✅ no balance change
(trial-balance totals unchanged) · ✅ no partial transaction after rollback · ✅ isolation.

## 3. Side effects / defects

**None.** No workflow mutated stock, inventory valuation, balances or any financial record before the
gate rejected the posting. No posting-engine or workflow defect was found; **no code fix required or
made.**

## 4. PostgreSQL

All 10 tests **also pass on PostgreSQL 16.16** (`STAGE16_POSTGRESQL_VERIFICATION_REPORT.md`).

## 5. Not covered by a dedicated test this stage

Trading returns, year-end, job-work, overhead, quality, GST ITC/utilisation (A-1), intercompany — all
gated by the same choke point; status in `STAGE16_POSTING_GATE_COVERAGE_MATRIX.md` and
`STAGE16_REMAINING_CONTROL_GAPS.md`. None are NOT IMPLEMENTED — they exist.

## 6. Full regression

`.venv/bin/python -m pytest` (whole suite, SQLite, with Stage 16): **1,201 collected · 1,106 passed · 0 failed · 0 errors · 95 skipped** (883s). New tests additive;
no existing test regressed.

## 7. Safety

A-1 gate unchanged; all real-company gates OFF; no company enabled; no real postings; no GL mapping /
GST / policy / opening-balance / inventory-valuation change; protected files untouched; main untouched.
Not a production-readiness claim.
