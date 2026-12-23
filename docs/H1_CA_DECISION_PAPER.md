# H1 — CA Decision Paper: Conversion-Cost Treatment & Clearing

**For:** Chartered Accountant (policy approver) · **From:** ERP financial-controls engineering
**Branch:** feat/multi-company-production-ready · **Base commit:** 8144fab · **Date:** 2026-12-23

**Purpose:** obtain written, explicit CA decisions on how internal conversion-cost accruals
(GL **2020 Expenses Payable**) should be treated and cleared. **Engineering will not implement any
change until this paper is returned signed and the chosen options are explicit.** Nothing here is a
decision made by engineering; the options are presented neutrally.

The current (AS-IS) behaviour is documented and code-referenced in
`docs/H1_CONVERSION_COST_ACCOUNTING_REVIEW.md`. Please read it first. Summary of the problem:

> Internal knitting and dyeing conversion is **capitalised into inventory** (1070/1085) and
> **accrued to 2020 Expenses Payable**, but **no posting ever clears 2020**, and payroll separately
> **expenses the same labour** to P&L (6010–6012). This risks **double-counting** internal labour and
> leaves **2020 permanently open**. External job-work (2010) is already cleared by supplier payment
> and is not in question.

---

## Decision 1 — Should internal conversion labour be capitalised into inventory at all?

| Option | Treatment | Implication |
|--------|-----------|-------------|
| 1A | **Capitalise** conversion into inventory (current behaviour) and **clear 2020** against the actual labour/overhead cost so it is not also left in P&L | Inventory carries full cost; requires a clearing mechanism (Decision 2) |
| 1B | **Do not capitalise**; expense all conversion as incurred (payroll/overhead only); stop crediting 2020 at grey/dyeing valuation | Inventory carries **yarn/material only**; grey/dyed inventory value drops; changes GREY_PRODUCTION / DYEING_PRODUCTION mappings |
| 1C | **Hybrid** — capitalise a CA-defined standard/overhead rate, expense the rest | Needs a defined absorption rate and variance policy |

**CA decision required:** choose 1A / 1B / 1C. ☐ ______  Signature/date: __________

## Decision 2 — If capitalised (1A/1C): how is 2020 Expenses Payable cleared?

| Option | Clearing entry | Notes |
|--------|----------------|-------|
| 2A | **Reclassify against payroll/overhead expense:** `Dr 2020 Expenses Payable / Cr 6010 Salaries (or a Conversion Absorbed contra account)` for the capitalised labour, so P&L is not double-charged | Prevents double-count; needs a CA-named contra/clearing account |
| 2B | **Settle as a real payable** (treat 2020 as a genuine liability paid in cash): `Dr 2020 / Cr 1020 Bank` | Only correct if conversion is paid to an external party **not** already in 2010; likely **not** applicable to own-labour |
| 2C | **Periodic true-up to actual**, clearing 2020 to actual incurred cost with a variance account | Needs Decision 4 variance policy |

**CA decision required:** choose 2A / 2B / 2C and **name the exact clearing/contra account(s)**.
☐ ______  Account code(s): __________  Signature/date: __________

## Decision 3 — Scope: which flows and which cost elements

- Knitting conversion (production.py `value_grey_output`): in scope? ☐ Yes ☐ No
- Internal dyeing charges (dyeing `complete_job`, 2020): in scope? ☐ Yes ☐ No
- Chemical cost component of dyeing: capitalise or expense? ☐ Capitalise ☐ Expense
- External job-work (2010): confirm **no change** (already clears via supplier payment)? ☐ Confirmed

## Decision 4 — Accrued vs actual (over-/under-accrual) variance handling

| Option | Treatment |
|--------|-----------|
| 4A | Capitalise **actual** entered amount; any later actual-cost difference is expensed to a **Conversion Variance** P&L account (CA to name it) |
| 4B | Capitalise a **standard** rate; variance to a named variance account each period |
| 4C | No variance tracking (entered amount is final) |

**CA decision required:** choose 4A / 4B / 4C and **name the variance account** if applicable.
☐ ______  Variance account: __________  Signature/date: __________

## Decision 5 — Clearing granularity & linkage

- Should 2020 be cleared **per production order / dyeing job** (line-level accrual register) or in
  **period-level aggregate**? ☐ Per order/job ☐ Period aggregate
- Should clearing be **linked to a payroll run / supplier payment** (traceable source) or a
  **manual month-end journal** approved by finance? ☐ Linked to source ☐ Manual approved journal

## Decision 6 — Duplicate-clearing control & authorisation

- Confirm clearing must be **idempotent** (an accrual, once cleared, cannot be cleared again):
  ☐ Confirmed
- Who may post a conversion-clearing entry? ☐ Finance (`voucher.post`) ☐ A new dedicated permission
- Confirm the **A-1 posting gate** continues to govern any new clearing posting (default OFF):
  ☐ Confirmed

---

## What engineering will do with this paper

- **If returned signed with explicit options:** implement **only** the chosen treatment, record the
  approval reference and policy version in code/docs, build the accrual register + clearing +
  reconciliation + outstanding-liability report, and test per
  `docs/H1_CONVERSION_COST_RECONCILIATION_SPEC.md`. The A-1 gate stays default-OFF; no real company
  is enabled; no real postings are created.
- **If not returned, or returned without explicit options:** no accounting change is made. The
  technical spec and test plan stand ready, and the outstanding decisions above remain the blockers.

**Outstanding decisions (blocking H1 implementation):** 1, 2, 3, 4, 5, 6 above — all **unanswered**
as of commit 8144fab. No CA approval is on file (`docs/CFO_FINANCIAL_READINESS_REPORT.md`: CA approval
"NOT PROVIDED").
