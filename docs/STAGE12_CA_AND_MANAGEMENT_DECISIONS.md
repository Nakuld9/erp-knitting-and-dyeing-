# Stage 12 — CA & Management Decisions Required (Salary Payment / Account 2030)

**Branch:** feat/multi-company-production-ready · **Base commit:** 85e15c5 · **Date:** 2026-12-23

A structured salary-payment workflow that clears account **2030 Salary Payable** is a new financial
control. The decisions below are the exact blockers before implementation. Engineering will implement
**only** the approved options, record the approval reference, keep the A-1 gate default-OFF, enable no
real company, and post no real entries. **All decisions below are UNANSWERED** as of this commit.

## A. CA (accounting-policy) decisions

| ID | Decision | Options | Blocks | Status |
|----|----------|---------|--------|--------|
| **M1** | Record salary payment as a **dedicated `SALARY_PAYMENT` event** (new mapping `Dr 2030 / Cr bank`) or via the **existing generic voucher** path? | A: dedicated event + mapping · B: structured service that posts via the generic engine without a new mapping | payment posting | ☐ |
| **M4** | **Advances & loan recovery** treatment: do salary advances net against net pay, and through which account? | A: advance account (e.g. existing 1050/other) recovered against net at payment · B: separate recovery journal · C: out of scope for now | allocation/reconciliation | ☐ |
| **M6** | Treatment of the **existing 2030 balance** and any historical ad-hoc 2030 journals at go-live | reconcile/attribute to runs, or adjust on C3 opening cutover | reconciliation backfill | ☐ |
| **M7** | Confirm **no change** to the payroll posting itself (6010/2030/statutory mappings unchanged) | confirm | all | ☐ |

## B. Management (process/control) decisions

| ID | Decision | Options | Blocks | Status |
|----|----------|---------|--------|--------|
| **M2** | **Authorisation / maker-checker** for salary payments | reuse `voucher.post`/`voucher.approve`, or a dedicated `payroll.payment.*` permission; who approves | maker-checker | ☐ |
| **M3** | **Factory attribution** for payroll & payments (today payroll is company/department level; `PayrollRun`/`Employee` have no factory) | add factory to runs/payments, or keep company-level | isolation/attribution | ☐ |
| **M5** | **Payment granularity**: per payroll run / per employee batch / consolidated bank file | choose; defines batch↔allocation model | design | ☐ |
| **M8** | **Statutory payment** of PF/ESI/PT/TDS (2031/2032/2033/2050) — same structured mechanism or separate? | in-scope now or later | scope | ☐ |

## C. What engineering will do

- **If approved with explicit options:** implement the salary-payment batch + allocation model,
  payment posting (M1), controls (partial, duplicate, maker-checker, reversal), reconciliation + ageing
  (`STAGE12_ACCOUNT_2030_RECONCILIATION_SPEC.md`), and tests
  (`STAGE12_PAYROLL_PAYMENT_TEST_PLAN.md`); A-1 gate default-OFF; no real company enabled.
- **If not approved:** no code change. The **risk remains**: salary payments can only be recorded via
  uncontrolled generic journals (no employee traceability, no duplicate/partial controls, no 2030
  reconciliation) — documented in `STAGE12_PAYROLL_LIABILITY_FLOW_AUDIT.md`.

## D. Interim risk note (no implementation)

Until M1–M8 are decided and built, operators clearing 2030 via `POST /api/vouchers` or
`manual_adjustment` should treat each as a **controlled manual journal** with external evidence; there
is no system guard against paying a period twice or mis-attributing employees. This is a **control
gap**, recorded here; Stage 12 does not change it.

**All decisions M1–M8 are UNANSWERED.** Until approved in writing, salary-payment control remains
documentation and assessment only.
