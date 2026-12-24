# Stage 19 — Gate-OFF Test Report

**Branch:** feat/multi-company-production-ready · **Base commit:** bb6abac · **Date:** 2026-12-24
**New test files:** `tests/test_posting_gate_coverage_s19.py` (4), `tests/test_intercompany_gate_s19.py`
(4). **Tests-only; no production code, GL mapping, policy or posting behaviour changed.**

## Method

Each test drives the **real service entry point** (no mocks bypassing the posting engine), reaches the
posting step with the A-1 gate OFF, and asserts the documented refusal + a company-scoped snapshot
(voucher count, journal lines, valuation layers, inventory transactions, trial-balance totals)
unchanged after rollback. Where realistic state needs a prior posting, the gate is enabled only to
seed, then **disabled** before the workflow under test.

## Part A — remaining workflows

| # | Test | Workflow | Result |
|---|------|----------|--------|
| 1 | `test_year_end_close_blocked` | `year_end.close_year` (after a posted P&L expense) | **PASS** |
| 2 | `test_jobwork_billing_blocked` | `jobwork.bill` | **PASS** |
| 3 | `test_overhead_allocation_blocked` | `overhead.allocate_overhead` (after posted production) | **PASS** |
| 4 | `test_isolation_company_b_unaffected` | company isolation | **PASS** |
| — | Trading returns | `trading_returns.approve_*_return` | **NOT RUN** (deferred; reproducible setup in remaining-gaps) |
| — | Quality finishing | `quality.record_finishing` | **NOT RUN** (bare roll posts nothing; needs a costed roll from the full grey chain) |
| — | GST ITC / utilisation | `gst_portal/utilisation.post_cross_adjustment` | **NOT RUN (A-1)** (ITC-ledger import setup heavy; existing CA-gate test + A-1 choke point) |

## Part B — intercompany saga harness

| # | Test | Result |
|---|------|--------|
| 1 | `test_seller_gate_off_saga_fails_no_commit` — gate OFF in seller → saga **FAILED**, no seller/buyer voucher | **PASS** |
| 2 | `test_buyer_gate_off_compensates_seller` — gate OFF in buyer → seller leg posts then **COMPENSATED** (reversed), no buyer voucher, net zero | **PASS** |
| 3 | `test_both_enabled_completes_and_idempotent` — both enabled → **COMPLETED**; retry same key → same saga (duplicate prevention) | **PASS** |
| 4 | `test_gate_isolation_between_companies` — enabling A does not enable B | **PASS** |

**All 8 new tests pass.** For each blocked workflow: ✅ refusal raised · ✅ no voucher/journal lines (or
compensated to net zero) · ✅ no stock/valuation change · ✅ no partial commit after rollback · ✅
isolation. Intercompany also exercises **failure during first vs second leg, compensation, idempotency,
duplicate prevention, and both-ledger reconciliation**.

## Side effects / defects

**None.** No defect found; **no code fix made**.

## PostgreSQL

All 8 tests **also pass on PostgreSQL 16.16** (`STAGE19_POSTGRESQL_VERIFICATION_REPORT.md`).

## Full regression

`.venv/bin/python -m pytest` (whole suite, SQLite, with Stage 19): **1,209 collected · 1,114 passed · 0 failed · 0 errors · 95 skipped** (899s). New tests additive;
no existing test regressed.

## Safety

A-1 gate unchanged; all real-company gates OFF; no company enabled; no real postings; no GL mapping /
policy / tax change; no CA decision (D/M/G) implemented; protected files untouched; main untouched.
Not a production-readiness claim.
