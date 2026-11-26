# Trading Returns & Operational Reports — Frontend Status & Integration Spec (Stage 7B)

## 1. Outcome (honest)

**A safe, consistent in-app UI for Trading returns and the 12 operational reports could
not be delivered in Stage 7 without modifying protected frontend files.** These workflows
remain **API-verified, not full-UI-verified.**

### Why

The web UI is a single self-contained React SPA:

- `frontend/index.html` (not protected) only mounts `#root` and loads `frontend/app.js`.
- `frontend/app.js` is **auto-generated** from `frontend/app.src.jsx` by `frontend/build-ui.sh`.
- **Both `app.js` and `app.src.jsx` are on the protected list** and must not be opened or edited.

All navigation, client-side routing, the authentication/token context, and every screen live
**inside those two protected files**. There is **no plugin system, no page registry, and no
documented extension seam** (`build-ui.sh` confirms a monolithic compile; `index.html` adds
nothing but the script tag).

Consequently:
- Adding Returns / Reports screens **into** the existing app (its nav, its auth/token context,
  its company/factory switch) requires editing `app.src.jsx` + rebuilding `app.js` — **protected.**
- A **separate** standalone page would need its **own** login (the token-storage key and auth flow
  are defined inside the protected `app.js`, so a new page cannot silently reuse the session) and
  its **own** navigation — i.e. inconsistent authentication and navigation, which the Stage 7B
  brief explicitly forbids ("Do not introduce a parallel frontend that creates inconsistent
  navigation or authentication").

Per the brief ("If a safe integration cannot be delivered without modifying protected frontend
files, report the exact limitation and leave those screens API-accessible … Do not force a risky
frontend architecture merely to claim completion"), no parallel frontend was built.

## 2. How these workflows are usable today (no new code, no risk)

- **REST API** (all server-side permission-checked, company/factory-isolated): the endpoints in
  §4 below.
- **Interactive API console:** FastAPI's built-in Swagger UI at **`/docs`** (and `/redoc`) already
  exposes every returns and report endpoint with an authenticated "Bearer token" try-it console —
  usable by power users during UAT with the same credentials/permissions as the app.
- **Excel / PDF exports:** the report endpoints return `.xlsx` and `.pdf` directly (§4.3).

## 3. The correct path to real screens (when authorized)

The screens should be added to the existing SPA by whoever is authorized to modify
`frontend/app.src.jsx` (then run `frontend/build-ui.sh` to regenerate `app.js`). That keeps one
navigation, one authentication/token context and one company/factory switch. This document is the
drop-in spec for that work; the backend already enforces all permissions and isolation, so the UI
layer only renders + calls the endpoints below. No backend change is required to add the screens.

## 4. API → UI integration spec (ready to wire)

Base path `/api/trading`. All requests send `Authorization: Bearer <token>`; all are
company-scoped server-side; factory scoping via the usual `X-Factory-Id` where applicable.

### 4.1 Purchase Returns  (permission: create/submit/cancel = `purchase.manage`; approve = `voucher.post`; reverse = `voucher.reverse`)

| UI action | Call | Notes for the screen |
|---|---|---|
| New return against approved GRN | `POST /purchase-returns` `{return_number, grn_id, return_date, reason?, factory_id?, lines:[{grn_line_id, quantity, reason_code?, remarks?}]}` | Multi-line; partial/full. Over-return rejected (409). Duplicate number → 409. |
| List | `GET /purchase-returns?status_filter=&grn_id=&limit=&offset=` | Show status, references, totals. |
| Detail | `GET /purchase-returns/{id}` | Shows lines, original GRN/supplier refs, cost_reversed. |
| Submit (maker) | `POST /purchase-returns/{id}/submit` | Draft → Submitted. |
| Approve (checker) | `POST /purchase-returns/{id}/approve` | Maker ≠ checker enforced (409). **CA gate:** 409 with "mapping" message when GL mappings absent — surface this to the user as "posting blocked: GL mappings pending CA". |
| Cancel | `POST /purchase-returns/{id}/cancel` `{reason?}` | Draft/Submitted only. |
| Reverse | `POST /purchase-returns/{id}/reverse` `{reason}` | Approved → Reversed (controlled). |

Required UI fields/states: GRN reference, partial/full qty with validation, reason codes,
maker-checker status, approval/reversal status, original purchase/GRN references, and a visible
CA-posting-gate state.

### 4.2 Sales Returns  (permission: create/submit/cancel = `sales.manage`; approve = `voucher.post`; reverse = `voucher.reverse`)

| UI action | Call | Notes |
|---|---|---|
| New return against approved dispatch | `POST /sales-returns` `{return_number, dispatch_id, return_date, reason?, factory_id?, lines:[{dispatch_line_id, quantity, unit_price?, disposition?, tax_code_id?, remarks?}]}` | `disposition` ∈ RESTOCK / DAMAGED / REJECTED. Damaged/rejected are **not** restocked. |
| List / Detail | `GET /sales-returns…`, `GET /sales-returns/{id}` | Show disposition, restock status, original dispatch/customer refs. |
| Submit / Approve / Cancel / Reverse | `…/{id}/submit`,`/approve`,`/cancel`,`/reverse` | Maker-checker + CA gate identical to §4.1. |

Required UI fields/states: dispatch reference, partial/full qty, disposition selector with a clear
"damaged/rejected is not restocked" indicator, inspection/restock status, maker-checker approval,
original sales/dispatch references, CA-posting-gate state.

### 4.3 Operational Reports  (permission: `report.read`)

- Catalog: `GET /reports` → 12 keys: `stock, purchase, grn, purchase_return, sales_order,
  dispatch, sales_invoice, sales_return, stock_movement, fifo_valuation, outstanding_purchase,
  outstanding_sales`.
- Data: `GET /reports/{key}?format=json|excel|pdf` with filters
  `factory_id, warehouse_id, date_from, date_to, item_id, supplier_id, customer_id, status_filter`.
- `format=json` → `{title, columns, rows}` (render as a table); `excel` → `.xlsx`; `pdf` → `.pdf`.
- Unknown key → 404; bad format → 422.

UI: a report picker + the shared filter bar + a table + Excel/PDF download buttons. No
manufactured-roll fields appear (trading fabric is aggregate); never sum incompatible UOMs
(the backend already returns per item+UOM rows).

## 5. Guarantees the future UI inherits (already enforced server-side)

- All create/approve/reverse actions are permission-checked in the backend (not just the UI).
- Company/factory isolation is authoritative server-side.
- Posting is fail-closed on missing CA GL mappings (409) — the UI only needs to display it.
- Returns reuse the existing return services + posting engine; no GL mappings are invented.
- No manufactured roll / YarnLot / FabricRoll identity is introduced into Trading Fabric.
