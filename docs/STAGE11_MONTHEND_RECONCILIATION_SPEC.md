# Stage 11 — Month-End Conversion Reconciliation Report Specification

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Status:** Specification
only — **not implemented.** No report code, posting or balance is created. Read-only once built.

Purpose: at month-end, prove that account **2020 Expenses Payable** ties to the conversion accrual
sub-ledger, show the **outstanding conversion liability** by source and age, and (once a variance
policy is approved) show **accrued-vs-actual** conversion. Complements the existing
`production_ledger_reconciliation` and `trial_balance`, which do **not** cover 2020.

## 1. Reports

### 1.1 Conversion liability reconciliation (tie-out)
`conversion_accrual_reconciliation(db, company_id, as_of)`:
- Per accrual: source_type, source_id, accrued, cleared, open, status, age_days.
- Totals: `total_open`.
- **Tie-out:** `total_open == GL 2020 credit balance (company, as_of)` → `is_reconciled` boolean.
  If false, lists the difference and the vouchers not represented in the register (exception rows).

### 1.2 Outstanding conversion liability (aging)
Open accruals bucketed by age (0–30 / 31–60 / 61–90 / 90+ days) and grouped by source_type and
factory. Highlights long-outstanding, never-cleared accruals (today: **all** of them).

### 1.3 Accrued-vs-actual conversion (variance) — only when CA approves D4
Per period: `Σ accrued conversion` vs `Σ actual conversion cost` from the CA-approved actual source
(payroll 6010 own-labour share, overhead, and/or job-worker invoices), with the variance and the
CA-named variance account. **Not produced** until the actual-cost source and variance policy are
approved (it would otherwise imply a policy).

## 2. Acceptance criteria

- R-2020-A holds (sub-ledger open == GL 2020) for a reconciled company.
- Clearing reduces `open` and the GL 2020 debit in lock-step; a reversal restores both.
- A company with no conversion activity reports `total_open == 0` and `is_reconciled == true`.
- Isolation: the report for company A never includes company B's accruals/2020.
- The report **posts nothing** and is safe to run against live data.

## 3. Integration with existing reconciliation

- Runs alongside `production_ledger_reconciliation` (WIP nets to zero; FABRIC sub-ledger ↔ GL) and
  `trial_balance` (balanced). This report adds the **missing** 2020 dimension.
- Can be surfaced in the existing P6 reconciliation dashboard as an additional panel (read-only).

## 4. Interpretation guidance (depends on CA policy)

- Under **capitalise + reclassify (Option A)**: a healthy 2020 trends to ~0 after each month-end
  reclass; a persistent balance signals missing clearing.
- Under **expense-as-incurred (Option B)**: 2020 should not be credited at all after the mapping
  change; any balance is pre-change history to be cleared on cutover.
- Under **true-up (Option C)**: 2020 open == un-trued accruals; variance report drives the true-up.

## 5. Not implemented

No report, query or endpoint is created by Stage 11. This is the specification H1-5 implements.
