# Stage 21 — Account 2020 CA Decision Register (D1–D6)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
Carries forward the Stage 17 register unchanged. **No decision may be assumed or invented.**

| # | Decision | Owner | Options to choose | Status | Unblocks |
|---|----------|-------|-------------------|--------|----------|
| **D1** | Capitalise internal conversion into inventory, or expense as incurred? | CA | A = capitalise + clear 2020; B = expense (stop crediting 2020); C = hybrid | **PENDING** | clearing engine + mapping |
| **D2** | **Exact account that clears 2020** | CA | name the clearing/contra account (reclass to 6010 / a "Conversion Absorbed" contra / cash / true-up) | **PENDING** | clearing posting |
| **D3** | Scope (knitting / internal dyeing / chemical element; confirm job-work 2010 unchanged) + **factory attribution** | CA + mgmt | tick each in-scope flow; decide company-level vs factory-level | **PENDING** | accrual register scope; R21-5 |
| **D4** | Accrued-vs-actual variance treatment + **variance account** | CA | choose policy + name the variance P&L account | **PENDING** | variance posting; T21-5 |
| **D5** | Clearing granularity & linkage (per order/job vs period; payroll/payment-linked vs manual journal) | CA + finance | choose | **PENDING** | linkage + reconciliation |
| **D6** | Authorisation + duplicate-clearing control confirmation | CA + mgmt | confirm maker-checker + idempotency + A-1 gate | **PENDING** | controls; T21-3 |

**Blocking summary:** the clearing engine needs at least **D1 + D2** in writing; the accrual/
reconciliation register (posts nothing) could follow **D3**; variance posting needs **D4**; linkage
needs **D5**; controls need **D6**. Until then Stage 21 is read-only analysis, specs and templates.

**On approval**, engineering implements **only** the approved options: a clearing event/service through
the single posting engine (A-1 gated, maker-checker, idempotent), the reconciliation reports, and the
test cases T21-2…T21-7. No treatment is implied by this document.
