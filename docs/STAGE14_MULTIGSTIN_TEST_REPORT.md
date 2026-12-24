# Stage 14 — Multi-GSTIN Workflow Test Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 646b127 · **Date:** 2026-12-24
**New test file:** `backend/tests/test_multi_gstin_workflows.py` (11 tests).

## 1. Stage 14 tests (all PASS)

| # | Test | Proves |
|---|------|--------|
| 1 | `test_credit_note_snapshot_and_intra_inter` | credit note: seller GSTIN snapshot + INTRA (seller 27 vs cust 27) / INTER (seller 24 vs cust 27) from the selected registration; register reflects it |
| 2 | `test_credit_note_validation_fail_closed` | inactive registration → `GstRegistrationError`, no post |
| 3 | `test_credit_note_backward_compatible_without_registration` | no registration → posts via company state; `seller_gstin` None |
| 4 | `test_credit_note_snapshot_immutable_after_deactivate` | deactivating the registration does not change a posted note's GSTIN |
| 5 | `test_chemical_grn_recipient_snapshot` | purchase GRN: recipient GSTIN + state snapshotted from the selected registration |
| 6 | `test_chemical_grn_validation_fail_closed` | inactive registration on GRN → rejected |
| 7 | `test_debit_note_recipient_snapshot` | purchase debit note: recipient GSTIN snapshot |
| 8 | `test_trading_invoice_create_rejects_invalid_registration` | trading sales: inactive registration rejected at create |
| 9 | `test_yarn_invoice_create_rejects_invalid_registration` | yarn sales: another company's registration rejected (isolation) |
| 10 | `test_resolve_own_state_helper` | shared helper: no-reg fallback; valid → snapshot tuple; inactive → raises |
| 11 | `test_cross_company_registration_rejected` | company A cannot post a credit note under company B's registration |

**All 11 passed.** Coverage of the task's validation matrix: **company ownership** (9, 11),
**active status** (2, 6, 10), **effective date range** (via `validate_selection`, exercised in
`test_multi_gstin.py`), **required state** (`resolve_intra_state` fail-closed), **snapshot
immutability** (4), **backward compatibility** (3), **isolation** (9, 11), **reporting consistency**
(1).

## 2. Backward-compatibility regression (existing suites)

`tests/test_trading_invoice.py`, `test_yarn_sales.py`, `test_trading_purchase.py`,
`test_credit_debit_notes.py`, `test_gst_itc.py` → **105 passed** after the wiring (no behaviour change
when no registration is selected).

## 3. Migration

`0042_multi_gstin_workflows`: `upgrade → downgrade → re-upgrade` clean on SQLite; single head.

## 4. Full regression

`.venv/bin/python -m pytest` (whole suite, with Stage 14): **1,181 collected · 1,090 passed · 0 failed · 0 errors · 91 skipped** (902s). The new tests are additive;
no existing test regressed.

## 5. PostgreSQL

Not run here (no cluster) — see `STAGE14_POSTGRESQL_VERIFICATION_REPORT.md` for the exact PG tests and
reproducible commands.

## 6. Safety

A-1 gate unchanged; all real-company gates OFF; no real postings; no company enabled; no GL mapping /
GST rate / policy / opening balance / inventory valuation changed; protected files untouched; main
untouched. Not a statutory-compliance or production-readiness claim.
