# Stage 14 — Multi-GSTIN Workflow Implementation Report

**Branch:** feat/multi-company-production-ready · **Base commit:** 646b127 · **Date:** 2026-12-24
**Safety:** additive + backward compatible; no GL mapping, GST rate, place-of-supply rule, RCM, ITC,
exemption or e-invoice policy changed or invented; A-1 posting gate unchanged and all real-company
gates remain OFF; no real postings; no company enabled; H1/C3 untouched; protected files untouched;
main untouched.

## 1. Shared helper (reuse, not a parallel engine)

`app/services/gst_registration.py` → `resolve_own_state(db, company_id, registration_id, *, as_of,
default_state) -> (own_state, gstin_snapshot, state_snapshot)`:
- No registration → `(default_state, None, None)` (backward compatible).
- Registration → `validate_selection` (fail-closed: **ownership + active + effective on `as_of`**)
  then returns its `(state_code, gstin, state_code)` to snapshot immutably.

## 2. Data model (migration 0042, additive, nullable)

| Table | Added |
|-------|-------|
| `goods_receipt_notes` | `gst_registration_id` (FK), `recipient_gstin`, `recipient_state_code` |
| `trading_goods_receipt_notes` | `gst_registration_id` (FK), `recipient_gstin`, `recipient_state_code` |
| `credit_notes` | `gst_registration_id` (FK), `seller_gstin`, `seller_state_code` |
| `debit_notes` | `gst_registration_id` (FK), `recipient_gstin`, `recipient_state_code` |

Trading sales & direct yarn sales **reuse the Stage-10 `sales_invoices` snapshot columns** — no new
columns. Migration 0042 verified up → down → re-up on SQLite; single head `0042_multi_gstin_workflows`.

## 3. Service wiring (6 workflows)

| Workflow | File | Change |
|----------|------|--------|
| Trading sales | `services/trading_invoice.py` | `create_trading_invoice` takes `gst_registration_id` (validated at create), stored on the SalesInvoice; posting derives seller state from it + snapshots |
| Direct yarn sales | `services/yarn_sales_invoice.py` | same pattern (`create_yarn_invoice`) |
| Purchase GRN (chemical) | `services/procurement.py` | `post_chemical_grn` reads `grn.gst_registration_id`, validates, snapshots recipient, derives recipient state |
| Trading purchase GRN | `services/trading_purchase.py` | `create_trading_grn` takes `gst_registration_id`, validates, snapshots recipient, freezes intra from it |
| Sales credit note | `services/credit_debit_notes.py` | `post_sales_credit_note` reads `note.gst_registration_id`, validates, snapshots seller |
| Purchase debit note | `services/credit_debit_notes.py` | `post_purchase_debit_note` reads `note.gst_registration_id`, validates, snapshots recipient |

Each keeps the existing `resolve_intra_state` rule (same-state ⇒ intra) — only the own-party state
source changed. Fail-closed: an invalid/inactive/other-company/expired registration raises
`GstRegistrationError` before any posting.

## 4. Reporting consistency

`services/accounting/gst.py` → `sales_register` credit-note loop now uses the note's
`seller_state_code` snapshot (fallback company state) and emits `seller_gstin`, so GSTIN-wise outward
reporting is consistent across invoices **and** credit notes. `gstin_summary` (Stage 10) rolls these
up per GSTIN + consolidated unchanged.

## 5. Validation coverage (requirement 6)

Every selected registration is validated for: **company ownership** (`reg.company_id == company_id`),
**active status**, **effective date range** (`as_of` the document date), and **required state
information** (`resolve_intra_state` fails closed if either state is missing). Enforced centrally in
`validate_selection` / `resolve_own_state`.

## 6. Backward compatibility (requirement 7 & 8)

- `allow_multiple_gstin = false`: registration creation still enforces one active GSTIN (Stage 10);
  documents that select no registration behave exactly as before (`company.state_code`).
- Historical documents retain their **immutable snapshot**: deactivating or changing a registration
  does not alter a posted document's stored GSTIN (verified by test).

## 7. Files changed

- Models: `app/models/commercial.py` (GRN, credit note, debit note), `app/models/trading.py` (trading GRN).
- Migration: `alembic/versions/0042_multi_gstin_workflows.py` (new).
- Services: `gst_registration.py` (+helper), `trading_invoice.py`, `yarn_sales_invoice.py`,
  `procurement.py`, `trading_purchase.py`, `credit_debit_notes.py`, `accounting/gst.py`.
- Tests: `tests/test_multi_gstin_workflows.py` (new, 11).

## 8. CA policy (unchanged, pending)

G1–G10 (`docs/STAGE10_GST_CA_DECISION_REGISTER.md`) remain **UNANSWERED**. Stage 14 implements
selection **mechanics** only; GSTIN-selection *policy* (manual vs auto, multi-state supply rules),
place-of-supply beyond same-state, RCM/ITC/exemption/e-invoice applicability are **CA decisions** and
are not made here. Not a statutory-compliance or production-readiness claim.
