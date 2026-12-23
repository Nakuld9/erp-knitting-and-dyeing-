# Stage 10 — GSTIN Configuration & Usage Guide

**Branch:** feat/multi-company-production-ready · **Base commit:** 6e9a45a

How to configure and use multiple GST registrations (GSTINs) for a company. This is an operational
guide; it does **not** decide any tax policy (rates, place-of-supply, RCM, ITC, e-invoice
applicability) — those remain CA decisions (`STAGE10_GST_CA_DECISION_REGISTER.md`).

## 0. Enable multiple GSTINs for a company (opt-in)

Multi-GSTIN is **off by default** — a company keeps the single-active-GSTIN rule until you opt in:
```
POST /api/admin/companies/{company_id}/allow-multiple-gstin   { "allow": true }
```
(permission `admin.manage`, audited). With it off, registering a second active GSTIN returns 409.
Set `allow:false` to revert to single-active for new registrations.

## 1. Register a GSTIN

`POST /api/admin/gst-registrations` (permission `admin.manage`):
```json
{
  "company_id": "<uuid>",
  "gstin": "27AAAAA0000A1Z5",
  "state_code": "27",
  "legal_name": "ACME Textiles (Maharashtra)",
  "branch_id": "<uuid-or-null>",
  "is_primary": true,
  "effective_from": "2026-04-01",
  "effective_to": null
}
```
- `gstin` is format-validated (15-char). It must be unique per company.
- `state_code` should match the GSTIN's first two digits (the state). **The system does not invent
  or verify the state-code↔GSTIN mapping as a statutory rule** — enter the correct values.
- **Multiple active registrations per company are allowed** (one per state/branch).
- At most one registration is `is_primary` (setting a new primary clears the old).

## 2. Associate with a branch / factory / state

Set `branch_id` to tie a registration to a factory (branch). `state_code` is the place of business
for that GSTIN. A sale picks the registration whose state is the seller's place of supply.

## 3. Lifecycle

| Action | Endpoint |
|--------|----------|
| Deactivate (stop using for new transactions) | `POST /api/admin/gst-registrations/{id}/deactivate` |
| Re-activate | `POST /api/admin/gst-registrations/{id}/activate` |
| Set effective window | `PATCH /api/admin/gst-registrations/{id}/effective` `{ "effective_from": "...", "effective_to": "..." }` |
| Set primary | `POST /api/admin/gst-registrations/{id}/primary` |

A registration applies to a transaction dated **D** only if it is active **and** `effective_from ≤ D`
(if set) **and** `D ≤ effective_to` (if set). Every change is written to the audit log.

## 4. Select a GSTIN on a sales invoice

`POST /api/operations/sales/invoices` (permission `sales.manage`) with `gst_registration_id`:
```json
{ "customer_id": "<uuid>", "number": "SI-0001", "invoice_date": "2026-06-15",
  "gst_registration_id": "<uuid>", "lines": [ { "qty": "10", "rate": "100", "tax_code_id": "<uuid>" } ] }
```
- The registration is validated (ownership + active + effective as-of the invoice date). An invalid
  or inactive selection is rejected (422/engine error) — **you cannot post under a disabled GSTIN**.
- The invoice stores a **snapshot** of the GSTIN and its state, so the record is permanent even if the
  registration later changes.
- **Intra-state vs inter-state** (CGST+SGST vs IGST) is decided from the **selected registration's
  state** vs the customer's state, using the existing rule (same state ⇒ intra). Omitting
  `gst_registration_id` falls back to the company's single state (legacy behaviour).

## 5. GSTIN-specific numbering

Use `gst_registration.gst_doc_number(db, company_id=…, gstin=…, doc_type="SI", fiscal_year="2026-2027")`
to mint financial-year invoice numbers whose running series is **separate per GSTIN**, so numbers are
unique within a registration + doc-type + FY. (Invoice `number` is otherwise caller-supplied;
duplicate postings are additionally blocked by the posting idempotency key `SI:{number}`.)

## 6. Reporting

- **GSTIN-wise register:** `gst.sales_register(db, company_id, from, to, gst_registration_id=<id>)`.
- **Consolidated + per-GSTIN breakdown:** `gst.gstin_summary(db, company_id, from, to)` → `by_gstin`
  groups, an `unassigned` group (legacy invoices), and `company_consolidated` totals.

## 7. What is NOT automated (enter / decide correctly)

GST **rates** (tax codes), **HSN/SAC** codes, **place-of-supply** beyond the same-state rule,
**reverse charge**, **ITC eligibility**, **exemptions**, and **e-invoice/e-way-bill applicability**
are configuration/CA decisions. The system stores and applies what you configure; it does not
determine statutory policy. See the CA decision register.
