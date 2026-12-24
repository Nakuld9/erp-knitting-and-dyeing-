# Stage 22 — Account 2030 Technical Preparation (read-only)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
**Scope:** read-only historical analysis, reconciliation specifications, a paper data-model for a
salary-payment batch, requirement definitions, and a bank-reconciliation template for **account 2030
"Salary Payable"**. **No salary-payment posting functionality created; payroll GL mappings unchanged.**
Implementation is blocked on decisions **M1–M8** (`STAGE22_M1_M8_DECISION_REGISTER.md`). Builds on
Stage 12 and Stage 18 (which this does not supersede).

---

## 1. Read-only historical 2030 balance analysis

**Account:** `2030` "Salary Payable" — liability. **Payroll mappings (unchanged):** salary_expense
6010, employer_pf 6011, employer_esi 6012, **salary_payable 2030**, pf_payable 2031, esi_payable 2032,
pt_payable 2033, tds_payable 2050.

### 1.1 Where 2030 moves

| Direction | Path | Attribution |
|-----------|------|-------------|
| **Credit (only path)** | `payroll.run_payroll` → `PRV` voucher, ref `PAY:{company}:{period}` (idempotent per period), `source_module='payroll'`, `source_id=run.id`; `Cr 2030 = net pay` | company, run, period. **No factory.** Employee is derivable from the run's payslips, **not** on the voucher. |
| **Debit (settlement)** | **None structured.** No `SALARY_PAYMENT` event; no service debits 2030. A payment is only possible via a **generic journal** (`voucher.post`) with no employee/period/partial/duplicate controls. | — |

> **Consequence:** like 2020, **2030 is accrue-only** through structured code. Its balance is the sum
> of net pay across all posted runs, reduced only by ad-hoc manual journals (if any).

### 1.2 Reconstruction query (read-only)

```sql
SELECT v.company_id, date_trunc('month', v.voucher_date) AS period,
       v.posting_reference, SUM(jl.credit - jl.debit) AS net_payable_2030
FROM journal_lines jl
JOIN vouchers v ON v.id = jl.voucher_id
JOIN chart_of_accounts a ON a.id = jl.account_id
WHERE a.code = '2030' AND v.company_id = :cid
GROUP BY 1,2,3 ORDER BY period;
```

Employee-wise reconstruction joins `payslips` (net_pay per employee per run) to the run behind each
`PAY:{company}:{period}` reference. **Payment→run linkage is not available** (no structured payment).

---

## 2. Reconciliation specifications

| Spec | Reconcile | Key | Available today | Gap |
|------|-----------|-----|-----------------|-----|
| R22-1 | Company 2030 GL vs Σ run net pay | company_id | ✅ | none |
| R22-2 | **Payroll-period** ↔ accrual | `PAY:{company}:{period}` | ✅ idempotent per period | none |
| R22-3 | **Employee-wise** payable | payslip.employee_id × run | ⚠️ derivable from payslips; not on the 2030 voucher | needs payment allocation to settle per employee |
| R22-4 | **Factory** attribution | factory_id | ❌ none on payroll today | **M3** |
| R22-5 | Payment ↔ payable (settlement) | — | ❌ no structured payment | **M1/M5** |
| R22-6 | Statutory (2031/2032/2033/2050) clearing | challan/payment | ❌ no statutory-payment workflow | **M8** |

---

## 3. Proposed salary-payment data model (on paper — not implemented)

Design only; selects **no** GL account or treatment. Shapes depend on **M5** (granularity) and **M1**
(event vs structured voucher).

```
salary_payment_batch
  id, company_id, factory_id?(M3), period(YYYY-MM), payroll_run_id?,
  payment_date, paying_bank_account_id,              -- GL account of bank is a mapping, pending M1
  mode(FULL/PARTIAL/CONSOLIDATED)(M5), status(DRAFT/SUBMITTED/APPROVED/POSTED/REVERSED),
  total_amount, maker_id, checker_id,                -- maker-checker pending M2
  idempotency_key UNIQUE,                             -- duplicate-batch prevention
  created_at, posted_voucher_id?

salary_payment_allocation
  id, batch_id FK, employee_id, payslip_id?,
  gross_net_pay, advance_recovery(M4), other_deduction, paid_amount,
  UNIQUE(batch_id, employee_id),
  CHECK paid_amount <= outstanding_for(employee, period)   -- overpayment prevention

-- Augment payslip (read model), not the payroll GL:
payslip.paid_amount (derived/maintained)              -- unpaid = net_pay - Σ allocations
```

**Proposed posting (illustrative, pending M1/M7):** `Dr 2030 (per allocation) / Cr <paying bank>` —
**account not selected here.** Reversal mirrors it. Everything routes through the single posting engine
(A-1 gated), maker-checker (M2), idempotent on `idempotency_key`.

---

## 4. Requirement definitions

| Req | Definition | Control |
|-----|------------|---------|
| Partial payment | pay < outstanding for an employee/period; residual retained and aged | allocation.paid_amount < outstanding |
| Duplicate prevention | same batch (period/run/key) cannot post twice | `idempotency_key UNIQUE` + A-1 idempotency |
| Overpayment prevention | Σ allocations for an employee/period ≤ net payable | `CHECK paid_amount <= outstanding` |
| Failed payment | a bank-failed line is not marked paid; batch can be re-submitted | status + allocation state; no partial commit (engine atomic) |
| Reversal | reverse a posted batch → restore 2030, net zero | `reverse_voucher` + batch REVERSED |
| Ageing | unpaid salary by employee/period buckets (0-30/31-60/61-90/90+) | read-only report over outstanding |

Each becomes a test case (T22-1…T22-6) once M1/M2/M5 are approved. They cannot be written as real
tests before the payment engine exists.

---

## 5. Payroll / bank reconciliation template

See `STAGE22_ACCOUNT_2030_BANK_RECON_TEMPLATE.csv`. Finance reconciles each (employee, period) net
payable against actual bank disbursements so the (future, approved) payment engine has authoritative
inputs. **Collecting this changes no accounting.**

---

## 6. Unresolved decisions

**M1–M8 — all PENDING.** See `STAGE22_M1_M8_DECISION_REGISTER.md`. The payment engine needs at least
**M1** (event vs voucher) + **M2** (authorisation) in writing; **M5** fixes the model shape;
**M3/M4/M8** scope it; **M7** confirms the mapping is untouched; **M6** governs history.

## 7. Safety

Read-only. No salary-payment posting functionality created; no payroll GL mapping changed; no posting
executed; A-1 gates OFF; main untouched. Not a production-readiness claim.
