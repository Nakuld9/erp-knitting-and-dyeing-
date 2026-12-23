# Stage 10 — Multi-GSTIN & Statutory-Compliance Readiness (Implementation)

**Branch:** feat/multi-company-production-ready · **Base commit:** 6e9a45a · **Date:** 2026-12-23
**Scope delivered:** multiple **active** GST registrations per company; GSTIN↔branch/state
association; GSTIN **selection** on sales invoices; seller-state → intra/inter determination from the
selected registration; GSTIN-scoped financial-year numbering; GSTIN-wise + consolidated reporting;
registration **activation / deactivation / effective-date** lifecycle (audited). Reuses the existing
GST engine (`resolve_intra_state`, `compute_gst`, `next_document_number`) — no parallel engine.

**Safety:** A-1 posting gate preserved and unchanged; all real-company gates remain **OFF**; no real
postings; no company enabled; no GST rate / HSN / place-of-supply rule / RCM / ITC / e-invoice policy
invented (see CA decision register). Additive, reversible migration. Protected files untouched.

---

## 1. Problem fixed

The `GSTRegistration` model always supported many registrations, but the admin API enforced
**"exactly one active GSTIN per company"** (`tenancy.py`, old lines 297–307), and the entire GST
engine took the **seller state from `Company.state_code`** (a single value). A company with GSTINs in
several states therefore could not raise correct CGST/SGST-vs-IGST invoices per registration.

## 2. What changed (AS-IS → NOW)

| Area | Before | Now |
|------|--------|-----|
| Active GSTINs / company | Exactly one (API 409) | **Opt-in**: default still one active; set `company.allow_multiple_gstin` to allow **many active** |
| Registration dates | is_active only | + `effective_from` / `effective_to` window |
| Seller state for a sale | Always `Company.state_code` | **Selected registration's state** (fallback = company state) |
| GSTIN on an invoice | None | `gst_registration_id` + **snapshot** `seller_gstin` / `seller_state_code` (history-safe) |
| Numbering | Per (company, doc_type, FY) | + **GSTIN-scoped** series via `gst_doc_number` |
| GST reporting | Company-wide only | + **per-GSTIN** register + **consolidated** `gstin_summary` |
| Lifecycle | create only | create / **activate** / **deactivate** / **set-effective** / **set-primary**, all audited |

## 3. Data-model changes (migration 0041, additive)

`companies` (`app/models/core.py`):
- `allow_multiple_gstin: Boolean` (server_default false) — **opt-in** flag. Default (false) keeps the
  original single-active-GSTIN rule; existing companies are unchanged until explicitly enabled.

`gst_registrations` (`app/models/tenancy.py`):
- `effective_from: Date | None`, `effective_to: Date | None` — applicability window.

`sales_invoices` (`app/models/commercial.py`):
- `gst_registration_id: Uuid | None` (FK → gst_registrations, indexed) — the selling registration.
- `seller_gstin: String(15) | None`, `seller_state_code: String(2) | None` — **snapshot** so a
  historical invoice keeps the GSTIN it was raised under even if the registration later changes.

All nullable; legacy/manufactured rows that select nothing fall back to `Company.state_code`
(backward compatible). No existing column, mapping, balance or posting changed.

## 4. Service layer — `app/services/gst_registration.py` (new, reusable)

- `active_registrations(db, company_id, as_of=None)` — active + within effective window; company-scoped.
- `validate_selection(db, company_id, registration_id, as_of=None)` — **fail-closed**: unknown,
  other-company, inactive or out-of-window → `GstRegistrationError`. Prevents using an invalid/inactive
  GSTIN or another company's GSTIN on a transaction.
- `resolve_for_state(db, company_id, state_code, as_of)` — the registration for a state (fail-closed on
  none/ambiguous).
- `primary_registration(...)`.
- Lifecycle (audited): `set_active`, `set_effective` (validates from ≤ to), `set_primary`.
- `gst_doc_number(db, company_id, gstin, doc_type, fiscal_year, …)` — FY document number whose
  sequence is **scoped to the GSTIN** (reuses the concurrency-safe `next_document_number` by
  qualifying `doc_type` with the GSTIN), so numbers are unique within a registration + series.

Every lifecycle change writes an append-only `audit_logs` row (`GST_REGISTRATION_CREATED /
ACTIVATED / DEACTIVATED / EFFECTIVE_UPDATED / SET_PRIMARY`) with actor + company (Stage 7C attribution).

## 5. Transaction integration (sales invoice — reference path)

`sales.post_sales_invoice` (`app/services/sales.py`): if the invoice carries a
`gst_registration_id`, the service **validates** it (`validate_selection`, as-of invoice date),
**snapshots** `seller_gstin`/`seller_state_code`, and uses the **registration's state** as the seller
state for `resolve_intra_state`. Otherwise it uses `Company.state_code` exactly as before. The
intra/inter **rule** and GST rates are unchanged — only *which registration* is the seller changed.

API: `POST /api/operations/sales/invoices` accepts optional `gst_registration_id` (ownership-validated).

## 6. Reporting (`app/services/accounting/gst.py`)

- `sales_register(..., gst_registration_id=None)` — GSTIN-scoped when an id is given (GSTIN-wise
  reporting), company-wide consolidated otherwise. Seller state per row uses the invoice's stored
  `seller_state_code` snapshot (multi-GSTIN) or the company state (legacy). Rows now carry `seller_gstin`.
- `gstin_summary(...)` — per-GSTIN output-tax groups + an **UNASSIGNED** group (legacy invoices) + a
  **company consolidated** total.

## 7. API surface (new / changed)

| Method | Path | Permission | Purpose |
|--------|------|-----------|---------|
| POST | `/api/admin/companies/{id}/allow-multiple-gstin` | `admin.manage` | **Opt a company in/out of multiple active GSTINs** (default off; audited) |
| POST | `/api/admin/gst-registrations` | `admin.manage` | Create (multiple active only when the company opted in; takes effective dates) |
| GET | `/api/admin/gst-registrations?company_id=` | `master.read` | List (now returns effective dates) |
| POST | `/api/admin/gst-registrations/{id}/activate` | `admin.manage` | Activate (audited) |
| POST | `/api/admin/gst-registrations/{id}/deactivate` | `admin.manage` | Deactivate (audited) |
| PATCH | `/api/admin/gst-registrations/{id}/effective` | `admin.manage` | Set effective window (validated, audited) |
| POST | `/api/admin/gst-registrations/{id}/primary` | `admin.manage` | Set primary (audited) |
| POST | `/api/operations/sales/invoices` | `sales.manage` | Now accepts `gst_registration_id` |

All admin endpoints enforce `admin.manage`; lifecycle endpoints additionally enforce per-company
authorisation (empty authorised-set = superuser = any), preserving tenant isolation.

## 8. Test evidence (`tests/test_multi_gstin.py`, 13 tests)

Multiple active registrations per company; **isolation** between companies (B never sees A; selecting
A's reg under B fails); fail-closed `validate_selection` (unknown/inactive); **effective-date window**;
`resolve_for_state`; **GSTIN-scoped numbering** (independent series, FY embedded); **intra vs inter by
registration** (seller 27 vs cust 27 → CGST+SGST; seller 24 vs cust 27 → IGST); **GSTIN snapshot +
history retention** (deactivating a reg does not rewrite a posted invoice's GSTIN); inactive reg
cannot be selected for a new invoice; **GSTIN-wise + consolidated reporting** (consolidated == sum of
groups); API multiple-active create; API activate/deactivate/effective (+ invalid window 422); API
authorisation (401 unauth, 403 without `admin.manage`). **All 13 pass.**

Full regression with Stage 10: see `STAGE10` entry in the delivery report (0 failures target).
Migration 0041 up/down/re-up verified on SQLite; single head `0041_multi_gstin`.

## 9. Deferred (same pattern, next increment) — see CA decision register

Purchase/GRN recipient-GSTIN selection; trading & yarn sales GSTIN selection; credit/debit-note
GSTIN linkage (currently consolidated-only in the register); e-invoice/e-way-bill GSTIN plumbing
(models already carry supplier/seller GSTIN strings — IRN/e-way *applicability* is a CA/statutory
decision, not implemented). All reuse `gst_registration.validate_selection` + snapshot + the
numbering helper exactly as the sales path does.

## 10. Safety confirmations

A-1 posting gate unchanged and still default-OFF; no real company enabled; no real postings; no GST
rate / HSN / place-of-supply / RCM / ITC / e-invoice policy decided; H1 conversion-cost policy
untouched; C3 opening balances untouched; no A-3; main untouched; protected files untouched; migration
additive + reversible.
