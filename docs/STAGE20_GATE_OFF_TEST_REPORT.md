# Stage 20 — Gate-OFF Test Report (completing the Stage 19 NOT-RUN set)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
**New test file:** `backend/tests/test_posting_gate_coverage_s20.py` (4 tests). **Tests-only; no
production code, GL mapping, policy, migration or posting behaviour changed.**

## Method

Each test drives the **real service entry point** (no mocks bypassing the posting engine), reaches the
posting step with the A-1 gate OFF, and asserts `PostingDisabledError` + a company-scoped snapshot
(voucher count, journal lines, valuation layers, inventory transactions, trial-balance totals)
unchanged after rollback. Where realistic state needs a prior posting, the gate is enabled only to
seed, then **disabled** before the workflow under test. Marker `real_posting_gate` runs the genuine
fail-closed gate.

## Results

| # | Test | Workflow (entry point) | Result |
|---|------|------------------------|--------|
| 1 | `test_trading_purchase_return_blocked` | `trading_returns.approve_purchase_return` (posted GRN → return) | **PASS** |
| 2 | `test_trading_sales_return_blocked` | `trading_returns.approve_sales_return` (posted dispatch → return, RESTOCK) | **PASS** |
| 3 | `test_quality_finishing_blocked_on_costed_roll` | `quality.record_finishing` on a **genuinely costed** greige roll (full yarn→issue→grey→roll chain via `record_production`) | **PASS** |
| 4 | `test_gst_cross_utilisation_posting_blocked` | `gst_portal.utilisation.post_cross_adjustment` (approved policy + approved adjustment + `authorize=True`) | **PASS** |

For each: ✅ refusal raised · ✅ no voucher / journal lines · ✅ no stock or valuation change · ✅ no
partial commit after rollback (snapshot identical). Test 3 additionally asserts the roll carried real
cost (`value > 0`) before the attempt and that its `kind` mutation (GREIGE→FINISHED) **rolled back**.
Test 4 passes the independent **CA authorisation gate** (`UtilisationPostingBlocked`) first, so the
refusal observed is specifically the **A-1 posting gate** blocking the GADJ voucher.

## Stage 19 NOT-RUN items — now closed

| Stage 19 status | Stage 20 status |
|-----------------|-----------------|
| Trading returns — NOT RUN | **PASS** (purchase + sales) |
| Quality finishing — NOT RUN (needed costed roll) | **PASS** (costed roll via full grey chain) |
| GST ITC/utilisation — NOT RUN (A-1) | **PASS** |

## PostgreSQL

All 4 tests **also pass on PostgreSQL 16.16** (`DATABASE_URL=postgresql+psycopg2://erp:***@localhost:5432/erp_test`).

## Full regression (SQLite, with Stage 20)

**1,213 collected · 1,118 passed · 0 failed · 0 errors · 95 skipped** (868s). New tests additive; no existing test regressed.

## Side effects / defects

**None.** No defect found; **no code fix made**.

## Safety

A-1 gate unchanged; all real-company gates OFF; no company enabled; no real postings; no GL mapping /
policy / tax change; no CA decision (D/M/G) implemented; protected files untouched; main untouched.
Not a production-readiness claim.
