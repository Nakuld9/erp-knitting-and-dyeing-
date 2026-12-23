# Stage 12 — Payroll Liability Flow Audit (Account 2030 Salary Payable)

**Branch:** feat/multi-company-production-ready · **Base commit:** 85e15c5 · **Date:** 2026-12-23
**Status:** Audit / documentation only. **No payroll or accounting code, GL mapping, policy, posting
or balance is changed; no salary-payment event is introduced.** Read-only evidence run:
`tests/test_payroll.py`, `tests/test_accounting_ops.py`, `tests/test_banking.py` → **20 passed**.

---

## 1. Accounts (payroll)

`DEFAULT_RULES["PAYROLL"]` (`app/services/accounting/posting_rules.py:71`):
`salary_expense 6010, employer_pf 6011, employer_esi 6012, salary_payable 2030, pf_payable 2031,
esi_payable 2032, pt_payable 2033, tds_payable 2050`.

## 2. Payroll lifecycle (code-traced)

### 2.1 Calculation
`app/services/payroll.py::compute_payslip` + `upsert_salary_structure` — earnings − employee
PF/ESI/PT/TDS = net. No GL.

### 2.2 Posting (the ONLY structured 2030 credit)
`app/services/payroll.py::run_payroll` (lines 99–163):
- Idempotent per period: `ref = f"PAY:{company_id}:{period:%Y-%m}"`; `find_existing` → returns
  `already_posted` without re-posting (payroll.py:103–106).
- Creates a `PayrollRun` + `Payslip` per employee, then one balanced voucher:
```
Dr 6010 Salaries (gross)  [+ 6011 Employer PF, 6012 Employer ESI]
Cr 2030 Salary Payable (net)                      # payroll.py:147
Cr 2031/2032/2033/2050 (PF / ESI / PT / TDS)
```
- GL posting is audited via `posting_engine.post_voucher` (action POST). There is **no payroll-domain
  audit event** (no `record_audit` in `payroll.py`).

### 2.3 Salary-payable creation → **no clearing path**
A code search for every reference to `2030` / `salary_payable` across `app/` returns exactly three
sites: the seed chart, the PAYROLL mapping, and the single credit at `payroll.py:147`. **No service,
API or event ever debits 2030.** There is **no `SALARY_PAYMENT` posting event** (confirmed absent from
`DEFAULT_RULES`).

### 2.4 Bank payment / payment allocation
`app/services/banking.py` posts: `customer_receipt` (Dr bank / Cr AR), `supplier_payment`
(`Dr 2010 / Cr bank`, requires a supplier, lines 50–62), `contra`, `bank_charge`. **None debit 2030.**
`supplier_payment` has an `ap_code` parameter defaulting to `2010`, but the banking API route does not
expose it and it requires a `supplier_id`, so it is not a salary-payment path. **No payment-allocation
model ties a bank payment to a PayrollRun/Payslip.**

### 2.5 How a salary payment CAN be recorded today (unstructured)
Only through a **generic journal**:
- `POST /api/vouchers` → `vouchers.create_voucher` (perm `voucher.post`) — arbitrary account lines, so
  `Dr 2030 / Cr 1020 Bank` is possible (vouchers.py:8–47).
- `POST` manual adjustment → `accounting_ops.manual_adjustment` (perm `voucher.post`) — arbitrary
  `debit_account`/`credit_account`.
These clear 2030 but carry **no payroll linkage, no employee attribution, no period attribution to the
liability, no duplicate guard, no partial-payment structure**.

### 2.6 Reversal
`posting_engine.reverse_voucher` reverses the **whole** payroll voucher (`Dr 2030 …`). There is no
partial or payment-aware reversal; reversing a run after a manual payment cleared part of 2030 can
leave 2030 inconsistent (see risks).

### 2.7 Reconciliation
No 2030-specific reconciliation exists. `trial_balance` stays balanced (2030 is a real credit);
`banking.reconcile` reconciles bank vs book, not 2030 vs payments.

## 3. Data model gaps (traced)

- `PayrollRun` (`app/models/payroll.py`): `company_id, period_month, run_date, status
  (DRAFT/POSTED only — no PAID), totals, posting_reference`. **No `factory_id`; no payment/paid
  fields.**
- `Payslip`: full earnings/deductions/net per employee, but **no `paid` flag, no paid_amount, no
  payment reference** — the system cannot tell which employees are paid.
- `Employee` (`app/models/core.py:88`): `company_id` + nullable `department_id`; **no branch/factory**
  → payroll attribution is company (+ department) level, not factory.

## 4. Can liabilities be cleared without a salary-payment event? — YES, but unsafely

Yes — via the generic journal/manual-adjustment endpoints (§2.5). This means salary payment is
**possible but uncontrolled**: no link to the run, no employee traceability, no duplicate/partial
controls, no period tie-out. 2030's only health signal today is its raw GL balance.

## 5. Summary of findings

1. **2030 has exactly one structured posting path (credit at run_payroll); zero structured debit
   path.** No salary-payment event exists.
2. **Salary payments, if recorded, are unstructured generic journals** with no payroll linkage.
3. **No employee-level payment traceability** (Payslip has no paid state; no payment-allocation table).
4. **No factory attribution** for payroll (company/department only).
5. **No 2030 reconciliation or aging**; reversal is whole-voucher only.
6. Idempotency protects **posting** the same period twice, but **not paying** it twice.

These are the gaps the Stage 12 design (`STAGE12_SALARY_PAYMENT_CONTROL_DESIGN.md`) addresses — as a
**proposal**, pending CA/management decisions. No behaviour is changed by this audit; all real-company
posting gates remain OFF.
