# Stage 17 — H1 CA Decision Status (D1–D6)

**Branch:** feat/multi-company-production-ready · **Base commit:** 680c969 · **Date:** 2026-12-24

## Approval evidence search

Reviewed: `H1_CA_DECISION_PAPER.md`, `H1_CONVERSION_COST_ACCOUNTING_REVIEW.md`,
`H1_CONVERSION_COST_RECONCILIATION_SPEC.md`, `STAGE11_H1_CA_DECISIONS_REQUIRED.md`,
`CFO_FINANCIAL_READINESS_REPORT.md`, `FINAL_FINANCIAL_CONTROL_READINESS_REPORT.md`.

**Finding:** **No written CA approval exists** for any H1 decision. The CA pack
(`CA_COVER_NOTE.md`, `CA_GL_*`) is an **unsigned draft** (blank To/From/Date/sign-off); the decision
paper's checkboxes are **unticked**; `CFO_FINANCIAL_READINESS_REPORT.md` states **"No CA approval
exists."** No signature, approval reference or policy version is recorded anywhere in the repository.
No approval is assumed or invented.

## D1–D6 tracker

| ID | Decision | What is needed | Status | Blocks |
|----|----------|----------------|--------|--------|
| **D1** | Capitalise internal conversion into inventory, or expense as incurred? | CA to choose A (capitalise + clear 2020), B (expense; stop crediting 2020), or C (hybrid) | **PENDING — no approval** | Clearing engine + mapping |
| **D2** | **Exact account that clears 2020** | CA to name the clearing/contra account (e.g. reclass to 6010 / a "Conversion Absorbed" contra; or cash; or true-up) | **PENDING — no approval** | Clearing posting |
| **D3** | Scope (knitting / internal dyeing / chemical element; confirm job-work 2010 unchanged) | CA to tick each in-scope flow | **PENDING — no approval** | Accrual register scope |
| **D4** | Accrued-vs-actual variance treatment + **variance account** | CA to choose policy + name the variance P&L account | **PENDING — no approval** | Variance posting |
| **D5** | Clearing granularity & linkage (per order/job vs period; payroll/payment-linked vs manual journal) | CA/finance to choose | **PENDING — no approval** | Linkage + reconciliation |
| **D6** | Authorisation + duplicate-clearing control confirmation | CA/management to confirm maker-checker + idempotency + A-1 gate | **PENDING — no approval** | Controls |

## Consequence (Part D)

Because **D1–D6 are all PENDING**, Stage 17 performs **no accounting or GL change** and **no posting
behaviour change**. It delivers:
- The read-only account-2020 balance audit (`STAGE17_ACCOUNT_2020_BALANCE_AUDIT.md`).
- An implementation-ready technical design (`STAGE17_CONVERSION_COST_IMPLEMENTATION_DESIGN.md`).
- A test & acceptance plan (`STAGE17_H1_TEST_AND_ACCEPTANCE_PLAN.md`).
- This decision status + a CFO handover.

**Blocking decisions for implementation:** D1, D2, D3, D4, D5, D6 — every one. The clearing engine
cannot be built until at least **D1** (capitalise vs expense) and **D2** (clearing account) are
approved in writing; the register/reconciliation (which post nothing) could be built after **D3**
alone, but even those wait so that no treatment is implied before sign-off.

## What "approval supplied" would unlock (not the case today)

If a signed paper with explicit D1–D6 options were added to the repo, engineering would implement
**only** the ticked options, record the approval reference + policy version in code and docs, add a
migration only if genuinely required, keep the A-1 gate default-OFF, enable no real company, and post
no real entries — per `STAGE17_H1_TEST_AND_ACCEPTANCE_PLAN.md`.
