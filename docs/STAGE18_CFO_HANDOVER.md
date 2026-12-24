# Stage 18 — CFO Handover (Payroll Liability 2030 & Salary-Payment Control)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.** No code, GL mapping, payroll accounting, posting
behaviour, opening balance or voucher was changed by Stage 18. **Not a production-readiness claim.**
Each item is labelled **verified code behaviour**, **proposed design**, or **pending approval**.

## 1. Decision outcome

**No written CA/management approval exists for M1–M8** (Stage 12: "all UNANSWERED"). Per the mandate,
Stage 18 **implemented nothing** and prepared the read-only audit, control design, historical-balance
reconciliation requirements, decision register, and acceptance plan.

## 2. Verified code behaviour (not asserted — traced)

- Payroll `run_payroll` credits **2030 Salary Payable (net)** + statutory (2031/2032/2033/2050),
  debits **6010 (+6011/6012)**; voucher type `PRV`, ref `PAY:{company}:{period}` (idempotent per
  period), `source_module='payroll'`, no factory.
- **No structured salary-payment workflow and no `SALARY_PAYMENT` event.** Salary payment is possible
  only via a **generic journal** (`voucher.post`) with no employee/period/partial/duplicate controls.
- **No payroll reversal service** (run status DRAFT/POSTED only); reversal is a manual A-1-gated
  generic reversal of the whole PRV voucher.
- **No salary-advance/loan model**, **no statutory-payment workflow**, **no factory attribution** on
  payroll.
- The **A-1 posting gate governs every 2030 posting** (verified gated in Stage 12/16).
- Full trace + attribution + reconstruction method: `STAGE18_ACCOUNT_2030_TECHNICAL_AUDIT.md`,
  `STAGE18_HISTORICAL_BALANCE_RECONCILIATION.md`.

## 3. The control exposure

Salary payments, if recorded, are **uncontrolled** generic journals: no employee-level traceability,
no period linkage, no partial/overpayment/duplicate guards, no 2030-vs-payroll reconciliation. 2030
accumulates net pay with no structured settlement. A period can be **paid twice** without a guard
(posting idempotency protects *posting*, not *paying*).

## 4. Decisions blocking implementation (pending)

| ID | Decision | Status |
|----|----------|--------|
| M1 | Dedicated `SALARY_PAYMENT` event vs structured voucher | **PENDING** |
| M2 | Maker-checker roles / authorisation | **PENDING** |
| M3 | Factory attribution | **PENDING** |
| M4 | Advances & loan recovery | **PENDING** |
| M5 | Payment granularity | **PENDING** |
| M6 | Historical 2030 balance handling | **PENDING** |
| M7 | Payroll mapping confirmation | **PENDING** |
| M8 | Statutory payment scope | **PENDING** |

The payment engine needs at least **M1 + M2** in writing before any build; the reconciliation reports
(post nothing) need only **M5** but wait so no treatment is implied before sign-off.

## 5. Ready the moment M1–M8 are signed (proposed design)

`STAGE18_PAYROLL_PAYMENT_CONTROL_DESIGN.md` (salary-payment batch + allocation, employee-wise payable,
period linkage, partial/overpayment/duplicate prevention, maker-checker, ageing, reversal,
reconciliation) and `STAGE18_PAYROLL_ACCEPTANCE_TEST_PLAN.md` (20-test matrix + acceptance gate incl.
`Σ run net − Σ payments == GL 2030`, on SQLite + PostgreSQL). No historical data is missing.

## 6. Recommended next actions

1. **Management + CA:** return the decision register with explicit M1–M8 choices (and a dedicated
   permission / factory decision), plus approval reference + policy version.
2. **Finance:** classify historical manual 2030 payments (M6) ahead of go-live.
3. **Engineering (post-approval only):** implement the approved control + reconciliation per the
   design/test plan; A-1 gate default-OFF; no real company enabled; no real postings.
4. Until then, treat each manual 2030 payment as a controlled journal with external evidence; do **not**
   enable a real company's posting gate.

## 7. Safety confirmations

Main untouched (`d1bbde5`); no GL mapping / payroll-accounting / posting change; no approval invented;
no real-company posting gate enabled; no company enabled; no real accounting entries; no opening-balance
change; protected files untouched; no deploy.
