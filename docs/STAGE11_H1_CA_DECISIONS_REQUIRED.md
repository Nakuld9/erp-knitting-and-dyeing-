# Stage 11 — Exact CA Decisions Required Before H1 Implementation

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Date:** 2026-12-23

H1 implementation (clearing account 2020, avoiding double-count with payroll 6010) is an
**accounting-policy change** and must not proceed without **written CA approval**. The decisions below
are the exact blockers. Engineering will implement **only** the approved options and record the
approval reference + policy version in code and docs. **No CA approval is on file** as of this commit
(`docs/CFO_FINANCIAL_READINESS_REPORT.md`: CA approval "NOT PROVIDED"; `docs/CA_COVER_NOTE.md`
unsigned). This supersedes nothing — it restates the H1 CA Decision Paper decisions mapped to the H1-1…H1-6 build.

| ID | Decision | Options | Blocks | Status |
|----|----------|---------|--------|--------|
| **D1** | Capitalise internal conversion into inventory, or expense as incurred? | A: capitalise + clear 2020 against labour/overhead · B: do not capitalise (stop crediting 2020; change GREY_PRODUCTION/DYEING_PRODUCTION mapping) · C: hybrid (standard rate capitalised, rest expensed) | H1-2, H1-6 | ☐ unanswered |
| **D2** | **Exact account that clears 2020** | A: reclassify to 6010 Salaries or a new "Conversion Absorbed" contra (name it) · B: 1020 Bank (cash settle — only if external, not already 2010) · C: per true-up | H1-2 | ☐ unanswered |
| **D3** | Scope: which flows / cost elements | knitting conversion ☐ · internal dyeing charges ☐ · chemical cost capitalise/expense ☐ · confirm external job-work (2010) unchanged ☐ | H1-1 | ☐ unanswered |
| **D4** | Accrued-vs-actual variance treatment + **variance account** | A: capitalise actual, variance to a named P&L variance account · B: standard rate, variance per period · C: no variance tracking | H1-6 | ☐ unanswered |
| **D5** | Clearing granularity & linkage | per order/job vs period aggregate; linked to payroll run / supplier payment vs manual approved journal | H1-3 | ☐ unanswered |
| **D6** | Authorisation + duplicate-control confirmation | who may post/reverse a clearing (`voucher.post`/`voucher.reverse` or a dedicated permission); confirm idempotent clearing; confirm A-1 gate governs clearing | H1-4 | ☐ unanswered |

## Also requiring confirmation (not blocking H1-1/H1-5, which only make 2020 visible/reconcilable)

- Treatment of the **existing accumulated 2020 balance** (phantom liability) at go-live: clear via the
  approved mechanism, or adjust on opening cutover (C3) — **CA decision**.
- Whether **salary disbursement** should have an automated posting that clears **2030** (there is no
  `SALARY_PAYMENT` event today) — related control, **CA decision**, out of H1 core scope.

## What engineering will do

- **If returned signed with explicit options (D1–D6):** implement only the approved treatment via
  H1-1…H1-6 (`STAGE11_H1_CLEARING_WORKFLOW.md`), test per `STAGE11_H1_TEST_PLAN.md`, keep the A-1 gate
  default-OFF, enable no real company, create no real postings, and record the approval reference +
  policy version.
- **If not returned, or returned without explicit options:** no accounting change is made. H1-1
  (register) and H1-5 (reconciliation report) may still be built first since they **post nothing** and
  only make account 2020 visible and reconcilable — but even these wait for D3 (scope) to avoid
  implying a policy.

**All decisions D1–D6 are UNANSWERED.** Until they are approved in writing, H1 remains documentation
and assessment only.
