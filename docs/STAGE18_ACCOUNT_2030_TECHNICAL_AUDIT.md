# Stage 18 — Account 2030 (Salary Payable) Technical Audit (READ-ONLY)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Date:** 2026-12-24
**Status:** Read-only. **No payroll/accounting code, mapping, policy, posting or historical voucher is
altered.** Re-verified on the current branch; unchanged since Stage 12.

## 1. Payroll account mappings (`DEFAULT_RULES["PAYROLL"]`, posting_rules.py)

`salary_expense 6010 · employer_pf 6011 · employer_esi 6012 · salary_payable 2030 · pf_payable 2031 ·
esi_payable 2032 · pt_payable 2033 · tds_payable 2050`.

## 2. Payroll posting — the only structured 2030 credit

`payroll.py::run_payroll` (post at line ~159):
```
Dr 6010 Salaries (gross) [+ 6011 Employer PF, 6012 Employer ESI]
Cr 2030 Salary Payable (net)
Cr 2031/2032/2033/2050 (PF / ESI / PT / TDS)
```
- Voucher attribution: type `PRV`; `posting_reference = PAY:{company_id}:{period:%Y-%m}` (also the
  **idempotency key** — re-running a period returns the existing run, no second posting);
  `source_module="payroll"`; `source_id = payroll_run.id`; `company_id`; `voucher_date = run_date`.
- **No `branch_id`/factory** on the payroll voucher (`PayrollRun` and `Employee` have no factory_id;
  `Employee` has a nullable `department_id` only) → 2030 credits are attributed to **company + run +
  period**, not factory.

## 3. Account 2030 credits — exhaustive

A code search of `app/` for `2030` / `salary_payable` returns exactly: the seed chart, the PAYROLL
mapping, and the single credit at `payroll.py:~147`. **No service, API or event debits 2030.** There
is **no `SALARY_PAYMENT` posting event** (absent from `DEFAULT_RULES`).

## 4. Salary payment workflows — NONE (structured)

- There is **no salary-payment service**. Salary payment can only be recorded through a **generic
  journal**: `POST /api/vouchers` (`vouchers.create_voucher`) or `accounting_ops.manual_adjustment`,
  both requiring permission `voucher.post`, with arbitrary account lines (`Dr 2030 / Cr 1020 Bank`).
- These carry **no payroll-run linkage, no employee-level traceability, no period attribution, no
  partial-payment structure, no duplicate guard**.

## 5. Bank / cash payment workflows

`banking.py`: `customer_receipt` (Dr bank / Cr AR), `supplier_payment` (`Dr 2010 / Cr bank`, requires a
supplier), `contra`, `bank_charge`. **None debit 2030.** No bank/cash workflow targets salary payable.

## 6. Employee advances & deductions

- Advance/loan models exist for **job-work and trading** only; there is **no salary-advance / loan
  model** and **no recovery against net pay** in payroll. Advances/loan recovery are **not modelled**.
- Employee deductions (PF/ESI/PT/TDS) are computed in `compute_payslip` and posted to **2031/2032/
  2033/2050** (separate from 2030 net) — correct, but their payment has no structured clearing either.

## 7. Statutory deductions & payments

- Statutory liabilities (2031/2032/2033/2050) are **credited** at payroll posting. There is **no
  statutory-payment / challan workflow** that debits them (only a generic journal could). TDS_PAYABLE
  (2050) appears as a constant in `jobwork_billing` for TDS on job-work bills — unrelated to payroll
  statutory remittance.

## 8. Payroll reversals

- There is **no payroll reversal/cancel service** (`PayrollRun` status is `DRAFT`/`POSTED` only — no
  PAID, no REVERSED). Reversing a payroll run = **manual** A-1-gated `reverse_voucher` via the vouchers
  API, which reverses the **whole** `PRV` voucher (Dr 2030 back + all legs). A reversal after a manual
  partial 2030 payment can leave 2030 inconsistent (negative or orphaned payment) — no guard.

## 9. Historical account 2030 balances

Reconstructable read-only from source (no posting):
```
2030 balance (company) =
    Σ (credits on posted PRV vouchers, ref 'PAY:{company}:%', line.account_code='2030')
  − Σ (debits from manual journals / reversals touching 2030)
```
- **Attribution available on credits:** company_id, `source_module='payroll'`, `source_id`=run,
  period (from the reference), amount, date. **Employee-level split is NOT stored on the GL** — it is
  derivable from the run's `Payslip.net_pay` rows (per employee) but is not linked to any payment.
- **Debits (payments)** are untraceable to runs/employees (generic journals) — the core control gap.

## 10. Permissions & posting-gate enforcement

- Payroll endpoints require `payroll.manage`; a salary payment via the generic path requires
  `voucher.post`. There is **no dedicated salary-payment permission**.
- **A-1 posting gate** governs every 2030 posting (credit at payroll run, and any debit via the
  generic voucher/adjustment), since all route through `post_voucher` — verified gated (Stage 12
  payroll gate-OFF test; Stage 16 credit/debit-note + manual-journal coverage).

## 11. Summary of verified behaviour

1. 2030 has exactly **one structured posting path** (credit at `run_payroll`); **zero** structured
   debit path; **no `SALARY_PAYMENT` event**.
2. Salary payment is **possible but uncontrolled** (generic journal) — no employee/period/partial/
   duplicate controls.
3. **No factory attribution** (company/run/period only); **no advances/loan**; **no statutory-payment
   workflow**; **no payroll reversal service**.
4. Idempotency protects **posting a period twice**, not **paying it twice**.
5. No historical voucher or balance is altered by this audit.
