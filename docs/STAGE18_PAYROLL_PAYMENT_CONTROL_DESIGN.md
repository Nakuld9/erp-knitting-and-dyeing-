# Stage 18 — Payroll Payment & 2030 Control Design (SPEC, not implemented)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Status:** Design only —
**not implemented** (no M1–M8 approval; see `STAGE18_CA_MANAGEMENT_DECISION_REGISTER.md`). Supersedes
nothing; this is the implementation-ready, **decision-parameterised** design. **No GL account or
accounting treatment is selected here** — those are the CA/management decisions.

## 1. Principles

Additive · reversible · A-1-gated (default OFF) · company/factory-isolated · append-only audit ·
policy-parameterised (the paying bank/clearing account comes from the request/approved config) · zero
change to the existing payroll posting.

## 2. Proposed structured flow (M1)

```
PayrollRun (POSTED) → SalaryPaymentBatch (DRAFT→SUBMITTED→APPROVED→PAID→[REVERSED])
                            │                    └─ GL: Dr 2030 / Cr <paying bank>
                            └─ SalaryPaymentAllocation (per employee / per run)
```

## 3. Data model (additive, not built)

### `salary_payment_batch`
company_id · **factory_id** (M3) · payroll_run_id (period linkage, M5) · bank_account_id · payment_date
· status · total_amount · **reference (unique per company — idempotency key)** · voucher_id · maker_id
· checker_id · timestamps.

### `salary_payment_allocation`
batch_id · payslip_id · employee_id (**employee-wise traceability**) · amount · status (PAID/REVERSED).

### `Payslip` augmentation (additive)
`paid_amount` (default 0) + derived `payment_status` (UNPAID/PARTIAL/PAID); `outstanding = net_pay − paid_amount`.

## 4. Controls (Part B)

| Control | Mechanism |
|---------|-----------|
| **Employee-wise salary payable** | allocation per `payslip_id`/`employee_id`; outstanding per payslip |
| **Payroll-period linkage** | batch → `payroll_run_id` → `period_month` |
| **Factory attribution (M3)** | `factory_id` on batch (and optionally run) — *pending M3* |
| **Full & partial payments (M5)** | allocation `amount ≤ payslip.outstanding`; multiple batches until paid |
| **Duplicate-payment prevention** | `reference` unique per company (idempotent no-op) + engine idempotency on the voucher `posting_reference` |
| **Overpayment prevention** | over-pay guard: reject `Σ allocations(payslip) > net_pay` under row lock |
| **Unpaid salary ageing** | ageing of `payslip.outstanding` by the run's due date (0-7/8-15/16-30/30+) |
| **Advances & loan deductions (M4)** | *pending M4* — net-of-advance vs separate recovery journal; design flags, does not assume |
| **Statutory liability (M8)** | *pending M8* — same batch mechanism for 2031/2032/2033/2050 or separate; design flags |
| **Reversal & correction** | reverse a PAID batch → engine reversal (A-1-gated) → restore `paid_amount`, mark allocations REVERSED; reversed reference not reusable |
| **2030 → GL reconciliation** | `Σ (run.total_net) − Σ (salary payments to 2030) == GL 2030 balance`; exceptions list for ad-hoc 2030 journals |

## 5. Posting (M1/M2 — the only policy-dependent line)

```
On batch → PAID:
    Dr 2030 Salary Payable     total_amount
    Cr <paying bank account>   total_amount   # resolved from bank_account_id; NOT a new mapping chosen here
```
Whether this is a dedicated `SALARY_PAYMENT` event or a structured service over the generic engine is
**M1**; the paying/clearing account resolution and any new mapping are **M1/M7** — not decided here.

## 6. Maker-checker (M2)

DRAFT → SUBMITTED → APPROVED (checker ≠ maker) → PAID, reusing the voucher-approval model
(`voucher.post`/`voucher.approve`) or a dedicated `payroll.payment.*` permission (M2). Every
transition audited (actor, company, reference, amount).

## 7. Reconciliation reports (read-only, posts nothing)

`salary_payable_reconciliation(company, as_of)` (tie-out `Σ outstanding == GL 2030`); unpaid-salary
ageing; employee salary-payment ledger (per employee: net, payments, outstanding). Ad-hoc 2030
journals surface as exceptions.

## 8. Out of scope until approved

M1 (event vs voucher), M2 (authorisation), M3 (factory), M4 (advances), M5 (granularity), M6
(historical 2030 handling), M7 (payroll-mapping confirmation), M8 (statutory scope); enabling any
company; creating any real posting.
