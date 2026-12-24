# Stage 15 — GST End-to-End Test Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 659c406 · **Date:** 2026-12-24
**New test files:** `tests/test_gst_e2e_stage15.py` (6), `tests/test_pg_stage15.py` (4, PG-only).

## Part B — end-to-end GST workflow tests

| # | Workflow / case | Status | Test |
|---|-----------------|--------|------|
| 1 | **Trading sales**: create → select GSTIN → post → immutable snapshot | **PASS** | `test_trading_sales_select_gstin_post_snapshot` (posts via full dispatch chain; `seller_gstin`/`seller_state_code` snapshotted; snapshot unchanged after the registration is deactivated) |
| 1b | Trading sales: inactive registration rejected at create | **PASS** | `test_trading_sales_rejects_inactive_registration` |
| 2 | **Direct yarn sales**: create → select GSTIN → post → immutable snapshot | **PASS** | `test_yarn_sales_select_gstin_post_snapshot` |
| 2b | Yarn sales: wrong-company registration rejected | **PASS** | `test_yarn_sales_rejects_wrong_company_registration` |
| — | **Expired** registration rejected (effective window ended) | **PASS** | `test_expired_registration_rejected` |
| 4 | **Purchase register recipient-GSTIN-wise** (implemented + tested) | **PASS** | `test_purchase_register_recipient_gstin_wise` — `purchase_register(..., gst_registration_id=)` scopes to one recipient GSTIN; rows carry `recipient_gstin`; consolidated shows all |

Registration validation matrix exercised: **inactive** (1b), **expired** (effective range),
**wrong-company** (2b), **wrong-state** (handled by `resolve_intra_state` fail-closed + per-state
registration selection). These complement the Stage-14 credit-note/GRN e2e and the Stage-10/14 unit
coverage.

### Part B item 3 — credit notes & trading returns

- **Credit notes:** seller GSTIN selection + immutable snapshot + register consistency — **implemented
  and tested** (Stage 14 `test_multi_gstin_workflows.py` + reporting consistency in `sales_register`).
- **Trading returns:** `trading_returns` reverses the **original** document's voucher
  (`reverse_voucher`). GSTIN linkage for a return is therefore **inherited from the original document's
  posting**, not a separate snapshot on the return. A dedicated return-level GSTIN snapshot is **NOT
  implemented** (documented in `STAGE15_REMAINING_GAPS.md`); no tax treatment invented.

### Part B item 5 — intercompany GSTIN (audit only)

`intercompany` / `intercompany_saga` post seller and buyer legs across two company databases. Each
company's GSTIN selection is **NOT implemented** for intercompany legs (deferred). Existing behaviour
is unchanged; **no intercompany tax treatment was invented or modified.** Audited and documented only.

## PostgreSQL execution

All 6 Part-B tests and the 4 PG-specific tests **also pass on PostgreSQL 16.16** (see
`STAGE15_POSTGRESQL_VERIFICATION_REPORT.md`).

## Backward compatibility

Existing trading/yarn/procurement/credit-debit/gst suites remained green after the `purchase_register`
enhancement and the migration-downgrade fix (no behaviour change when no registration is selected).

## Full regression

`.venv/bin/python -m pytest` (whole suite, SQLite, with Stage 15): **1,191 collected · 1,096 passed · 0 failed · 0 errors · 95 skipped** (958s; 4 PG-only tests skip on SQLite). New tests additive;
no existing test regressed.

## Safety

A-1 gate unchanged; all real-company gates OFF; no real postings; no company enabled; no GL mapping /
GST rate / HSN / RCM / ITC / exemption / e-invoice policy changed or invented; `allow_multiple_gstin`
default-false behaviour preserved; fail-closed validation not weakened; protected files untouched;
main untouched. CA decisions G1–G10 remain pending. Not a production-readiness claim.
