# Stage 14 — Multi-GSTIN Workflow Audit (pre-implementation)

**Branch:** feat/multi-company-production-ready · **Base commit:** 646b127 · **Date:** 2026-12-24

Audit of where document workflows still took the **seller/recipient state from `Company.state_code`**
(the single-GSTIN assumption) after Stage 10, which wired only the manufactured sales invoice.

## 1. Stage 10 baseline (already done)

- `gst_registrations` holds many registrations with effective-date windows; `allow_multiple_gstin`
  (per company, default off) gates multiple active registrations.
- `gst_registration` service: `validate_selection` (fail-closed: ownership + active + effective),
  `resolve_for_state`, lifecycle, GSTIN-scoped numbering.
- `sales_invoices` carries `gst_registration_id` + `seller_gstin`/`seller_state_code` snapshot;
  `sales.post_sales_invoice` validates + snapshots + derives seller state.
- GSTIN-wise + consolidated reporting (`gst.sales_register(..., gst_registration_id=)`,
  `gstin_summary`).

## 2. Gaps found (workflows still on `company.state_code`)

| Workflow | Service | Own party | Snapshot? (before) |
|----------|---------|-----------|--------------------|
| Trading sales invoice | `trading_invoice.create_trading_invoice` + post | seller | reuses SalesInvoice cols (unset) |
| Direct yarn sales invoice | `yarn_sales_invoice.create_yarn_invoice` + post | seller | reuses SalesInvoice cols (unset) |
| Purchase GRN (chemical) | `procurement.post_chemical_grn` | recipient | **no columns** |
| Trading purchase GRN | `trading_purchase.create_trading_grn` | recipient | **no columns** |
| Sales credit note | `credit_debit_notes.post_sales_credit_note` | seller | **no columns** |
| Purchase debit note | `credit_debit_notes.post_purchase_debit_note` | recipient | **no columns** |

Each used `resolve_intra_state(company.state_code, counterparty_state)` — correct for one GSTIN,
wrong for a company with registrations in several states.

## 3. Reporting gap

`gst.sales_register` (Stage 10) used the invoice snapshot for invoices but still used
`company.state_code` for **credit notes**, making GSTIN-wise outward reporting inconsistent once
credit notes carry a seller GSTIN.

## 4. Design (implemented in Stage 14)

- Trading & yarn sales reuse the existing `SalesInvoice` snapshot columns (no migration).
- Purchase GRN, trading GRN, credit notes, debit notes get **additive** `gst_registration_id` +
  recipient/seller gstin+state snapshot columns (migration 0042).
- A shared helper `gst_registration.resolve_own_state(...)` performs the fail-closed validation and
  returns `(own_state, gstin_snapshot, state_snapshot)`; each service snapshots and uses `own_state`
  for the existing `resolve_intra_state` rule. **No tax rate, HSN, place-of-supply rule, RCM, ITC,
  exemption or e-invoice policy is introduced** — only *which registration* is the own party.
- Backward compatible: no `gst_registration_id` → `(company.state_code, None, None)` → unchanged.
- `sales_register` credit-note loop updated to use the note's seller snapshot — reporting consistency.

See `STAGE14_MULTIGSTIN_IMPLEMENTATION_REPORT.md`.
