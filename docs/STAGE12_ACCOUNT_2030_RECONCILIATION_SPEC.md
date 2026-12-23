# Stage 12 — Account 2030 (Salary Payable) Reconciliation & Ageing Specification

**Branch:** feat/multi-company-production-ready · **Base commit:** 85e15c5 · **Status:** Specification
only — **not implemented.** Read-only once built; posts nothing. Complements `trial_balance` and
`banking.reconcile`, which do **not** cover 2030 vs payroll/payments.

Purpose: at month-end, prove that account **2030 Salary Payable** ties to the payroll liability
raised (per run) net of salary payments recorded, and show **outstanding (unpaid) salary** by period,
employee and age. Depends on the Stage 12 payment model
(`STAGE12_SALARY_PAYMENT_CONTROL_DESIGN.md`); until that exists, only the GL-side balance is visible.

## 1. Reconciliation identities (target)

- **R-2030-A (sub-ledger ↔ GL):** `Σ (payroll_run.total_net) − Σ (salary payments to 2030)` for a
  company **== GL 2030 credit balance** (company, as_of).
- **R-2030-B (per run):** `run.total_net − Σ allocations(run) == run outstanding`; `CLEARED` when 0.
- **R-2030-C (per employee):** `payslip.net_pay − payslip.paid_amount == payslip outstanding ≥ 0`.
- **R-2030-D (payments ↔ bank):** `Σ salary payment batch amounts == Σ GL debits to 2030 from salary
  batches == bank credits for those batches`.

**Today (no payment model):** R-2030-A degenerates to `Σ run.total_net − Σ(ad-hoc 2030 debits via
generic journals) == GL 2030`, with the ad-hoc debits untraceable to runs/employees — which is exactly
the control gap this spec exists to close.

## 2. Reports

### 2.1 Salary-payable reconciliation (tie-out)
`salary_payable_reconciliation(db, company_id, as_of)` → per run: period, total_net, paid, outstanding,
status; totals; **tie-out** `Σ outstanding == GL 2030` → `is_reconciled`. Lists unreconciled vouchers
(e.g. ad-hoc 2030 journals not linked to a run) as exceptions.

### 2.2 Unpaid-salary ageing
Outstanding payslips/runs bucketed by age from the run's payment-due date
(0–7 / 8–15 / 16–30 / 30+ days), grouped by period and (optionally) factory/department. Surfaces
overdue unpaid salaries — a statutory and employee-relations risk.

### 2.3 Employee salary-payment ledger
Per employee: each run's net, payments (batch + date + bank), running outstanding. Provides the
**employee-level traceability** absent today.

## 3. Acceptance criteria

- R-2030-A holds for a reconciled company; a payment reduces GL 2030 debit and run/payslip outstanding
  in lock-step; a reversal restores both.
- A company with all salaries paid reports `total_outstanding == 0`, `is_reconciled == true`.
- Ageing buckets are correct and attributed to the right period.
- **Isolation:** company A's report never includes company B's runs/2030.
- The report **posts nothing**.

## 4. Edge cases to reflect

- **Partial payment:** run/payslip shows PARTIAL with correct outstanding.
- **Advance recovery / deductions:** if advances net against net pay (Decision M4), the reconciliation
  must show net-of-advance outstanding; until decided, advances are **flagged**, not assumed.
- **Ad-hoc 2030 journals:** any 2030 debit not from a salary batch appears as an **exception** (cannot
  be attributed), making uncontrolled payments visible.
- **Reversed run:** a reversed payroll run nets its 2030 credit to 0; any prior payment against it is
  an exception requiring correction.

## 5. Not implemented

No report, query or endpoint is created by Stage 12. This is the specification for the future
implementation; all real-company posting gates remain OFF.
