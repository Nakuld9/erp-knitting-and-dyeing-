# Stage 12 — Salary Payment & Control Design (Proposal)

**Branch:** feat/multi-company-production-ready · **Base commit:** 85e15c5 · **Status:** Design only —
**not implemented.** No salary-payment event, table, posting, mapping or balance is created. Every
posting path below would route through `posting_engine.post_voucher` and the **A-1 posting gate**
(default OFF; no real company enabled). Implementation is gated on
`STAGE12_CA_AND_MANAGEMENT_DECISIONS.md`.

Goal: record salary payments against the payroll liability (account **2030**) with employee-level
traceability, period attribution, partial-payment support, duplicate-payment prevention, and
maker-checker — reusing existing patterns (posting engine, document sequences, approval flow, audit).

## 1. Proposed structured flow

```
PayrollRun (POSTED)  →  SalaryPaymentBatch (DRAFT → APPROVED → PAID)  →  GL: Dr 2030 / Cr 1020 Bank
        │                         │
        └── Payslip (net)         └── SalaryPaymentAllocation (per employee / per run)
```

## 2. Proposed data model (additive, not built)

### 2.1 `salary_payment_batch`
| Column | Notes |
|--------|-------|
| id, company_id, factory_id | isolation (factory optional — see Decision M3) |
| payroll_run_id | FK → payroll_runs (period attribution via the run) |
| bank_account_id | the paying bank |
| payment_date | value date |
| status | DRAFT / SUBMITTED / APPROVED / PAID / REVERSED (maker-checker) |
| total_amount | sum of allocations |
| reference (unique per company) | idempotency key |
| voucher_id | the Dr 2030 / Cr bank voucher (set on PAID) |
| maker_id / checker_id / timestamps | maker-checker + audit |

### 2.2 `salary_payment_allocation`
| Column | Notes |
|--------|-------|
| id, batch_id | |
| payslip_id / employee_id | **employee-level traceability** |
| amount | ≤ outstanding net for that payslip |
| status | PAID / REVERSED |

### 2.3 Payslip augmentation (additive)
Add `paid_amount` (default 0) + derived `payment_status` (UNPAID / PARTIAL / PAID). `outstanding = net_pay − paid_amount`.

## 3. Posting (policy-dependent account; no new mapping invented)
```
On batch → PAID:
    Dr 2030 Salary Payable     total_amount
    Cr <paying bank 1020/…>    total_amount
```
Uses the **existing** 2030 account; the bank account resolves from `bank_account_id` (existing
`banking._bank_coa_code`). **Whether this is a new `SALARY_PAYMENT` event or reuses the generic
voucher is a CA/management decision (M1)** — this design does not introduce the event.

## 4. Controls

- **Partial payments:** allocation amount ≤ payslip outstanding; batch total = Σ allocations; a
  payslip may be paid across multiple batches until `paid_amount == net_pay`.
- **Duplicate-payment prevention:** (a) allocation guard `amount ≤ outstanding` (cannot over-pay a
  payslip); (b) batch `reference` unique per company + engine idempotency on the voucher's
  `posting_reference`; (c) a payslip cannot be allocated beyond its net across batches (sum check
  under row lock).
- **Maker-checker:** batch flows DRAFT → SUBMITTED → APPROVED (checker ≠ maker) → PAID. Reuse the
  existing voucher/approval permission model (`voucher.post` / `voucher.approve`) or a dedicated
  payroll-payment permission (Decision M2).
- **Advances & deductions:** salary advances and loan recoveries are **out of the 2030 net path** and
  must be modelled explicitly (Decision M4) — the design flags, but does not assume, how advances net
  against net pay.
- **Reversal:** reversing a PAID batch posts the engine reversal (A-1-gated), restores `paid_amount`
  and sets allocations REVERSED; a reversed `reference` cannot be reused.
- **Isolation:** every row company-scoped (+ factory where Decision M3 requires); one company's
  batches never touch another's 2030.
- **Audit:** maker/checker/payment events recorded append-only (Stage 7C attribution); plus the
  engine's POST/REVERSE audit on the voucher.

## 5. Reuse (no parallel engine)

- GL posting: `posting_engine.post_voucher` / `reverse_voucher` (A-1-gated).
- Numbering: `sequences.next_document_number` for batch numbers (FY series).
- Approval: the existing voucher-approval flow (`vouchers.submit_voucher_approval`) or a payroll-
  payment variant.
- Bank account → GL code: `banking._bank_coa_code`.

## 6. Not implemented

No event, table, service, endpoint, migration or posting is created by Stage 12. This is the proposal;
execution waits for the decisions in `STAGE12_CA_AND_MANAGEMENT_DECISIONS.md`.
