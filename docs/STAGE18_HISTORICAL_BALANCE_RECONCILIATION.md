# Stage 18 — Historical Account 2030 Balance Reconciliation (READ-ONLY)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Status:** Read-only
requirements + reconstruction method. **No historical voucher or balance is altered; nothing is
posted.** This defines how the existing 2030 balance is reconstructed and reconciled before any
structured salary-payment control is switched on.

## 1. Reconstruction (per company, read-only query)

```
2030 balance =
    Σ credits (posted PRV vouchers, posting_reference LIKE 'PAY:{company}:%', line.account_code='2030')
  − Σ debits  (any voucher line to 2030 that is NOT a payroll PRV credit — i.e. manual journals /
               manual_adjustment / generic reversals that cleared 2030)
```

## 2. Attribution available

| Dimension | Source | Available? |
|-----------|--------|-----------|
| Company | `voucher.company_id` | **Yes** |
| Payroll run | `voucher.source_id` (run id), `source_module='payroll'` | **Yes** (credits) |
| Period | `posting_reference` `PAY:{company}:{YYYY-MM}` | **Yes** (credits) |
| Employee | `Payslip.net_pay` rows of the run (derivable, not on the GL line) | **Derivable** (credits) |
| Factory | — (no factory on PayrollRun/voucher) | **No** |
| Payment (debit) → run/employee | generic journals carry no link | **No** |

## 3. Reconciliation requirements (before go-live of the control)

| # | Requirement | Tie-out |
|---|-------------|---------|
| R1 | Reconstructed 2030 == live GL 2030 balance (company) | equal |
| R2 | Σ posted-run net (2030 credits) accounted for by: still-open + reversed + manually-paid | equal |
| R3 | Each manual 2030 debit classified: legitimate salary payment / reversal / error | 100% classified |
| R4 | Per-period open 2030 == Σ unpaid `Payslip.net_pay` of that run (after classifying manual payments) | equal or documented difference |
| R5 | No 2030 line without a company + period attribution (credits) | 0 unattributed credits |

## 4. Exceptions register (unresolved items)

Every 2030 movement that cannot be classified (an ad-hoc journal not tied to a run; a reversal without
a matching run; a debit exceeding a period's net) is listed with: company, period, voucher, amount,
suspected cause, owner, status, resolution. **No structured control is switched on while any R1–R5
item is unresolved.**

## 5. Migration of history into the new model (M6 — pending)

When the structured control is approved, historical **manual** salary payments must be reconciled or
re-attributed to the payment model (or left as classified history). **This is decision M6** — handle
via a read-only backfill/attribution, or absorb into the C3 opening cutover. No historical voucher is
rewritten; a backfill only builds `salary_payment_*` rows that mirror classified history.

## 6. Safety

Read-only. No voucher, balance, mapping or posting changed; A-1 gate unchanged; all real-company gates
OFF; no company enabled; no real postings. Reconstruction is query-only. Not a production-readiness
claim.
