# Stage 11 — H1 Technical Flow Audit (2020 / 6010 / 2030)

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Date:** 2026-12-23
**Status:** Audit / documentation only. **No accounting policy, GL mapping, posting behaviour,
opening balance or inventory valuation is changed.** Builds on
`docs/H1_CONVERSION_COST_ACCOUNTING_REVIEW.md`; re-verified against the current branch after Stage 10
(Stage 10 touched GST registration only — the conversion-cost flow is unchanged).

Evidence run (read-only): `tests/test_payroll.py`, `tests/test_production_accounting.py`,
`tests/test_e2e_grey_to_dyed_sales.py`, `tests/test_posting_gate*.py` — **34 passed**, confirming the
live behaviour matches this trace.

---

## 1. Accounts in scope

| Code | Name | Normal side | Role |
|------|------|-------------|------|
| 2020 | Expenses Payable | Cr | **Internal conversion accrual** (knitting + internal dyeing) |
| 6010 | Salaries | Dr | Payroll labour expensed to P&L |
| 6011 / 6012 | Employer PF / ESI | Dr | Payroll employer cost |
| 2030 | Salary Payable | Cr | Payroll **net** liability |
| 2031 / 2032 / 2033 / 2050 | PF / ESI / PT / TDS Payable | Cr | Payroll statutory liabilities |
| 2010 | Accounts Payable | Cr | External job-work / supplier (has a clearing path) |

## 2. Where each posting is made (code-traced)

### 2.1 Account 2020 — credited, never debited
- **Knitting conversion:** `app/services/bom/production.py::value_grey_output` (lines ~372–377)
  `Dr 1080 WIP / Cr 2020` (`conversion_payable`), then `Dr 1070 Greige / Cr 1080 WIP`.
- **Internal dyeing charges:** `app/services/dyeing/service.py::complete_job` (lines ~375–383)
  `Dr 1080 WIP / Cr 2020` (`expense_payable`), then `Dr 1085 FG / Cr 1080 WIP`.
- **Clearing of 2020:** **none.** A code search of `app/services` for any debit/clearing of 2020
  returns nothing. The only way 2020 is ever debited today is a **full reversal** of the original
  accrual voucher (`posting_engine.reverse_voucher`), which un-does the accrual — it is not a clearing.

### 2.2 Accounts 6010 / 2030 — payroll
- `app/services/payroll.py::run_payroll` (lines ~125–163):
  `Dr 6010 Salaries (gross) [+ 6011/6012 employer] / Cr 2030 Salary Payable (net) + 2031/32/33/50`.
- Payroll touches **neither 2020 nor inventory**.
- **Clearing of 2030:** there is **no `SALARY_PAYMENT` posting event** (confirmed absent from
  `DEFAULT_RULES`). Net salary disbursement is a **manual** bank payment voucher, if posted at all —
  there is no automated, reconciled salary-payment path that debits 2030.

### 2.3 Account 2010 — external job-work (for contrast)
- Dyeing job-work: `Cr 2010` (party=supplier). Cleared by `banking.supplier_payment`
  (`Dr 2010 / Cr 1020 Bank`). **This path is correct and not in scope** — the H1 gap is specifically
  the **internal** conversion accrued to 2020.

## 3. Lifecycle summary (accrual → payroll → payment → reversal → reconciliation)

| Event | Entry | 2020 | 6010 | 2030 |
|-------|-------|------|------|------|
| Knitting conversion accrual | Dr 1080 / **Cr 2020** | **↑ Cr** | — | — |
| Internal dyeing accrual | Dr 1080 / **Cr 2020** | **↑ Cr** | — | — |
| Payroll run | Dr 6010 / Cr 2030 (+stat) | — | **↑ Dr** | **↑ Cr** |
| Salary payment | (manual) Dr 2030 / Cr 1020 | — | — | ↓ (manual only) |
| Supplier/job-work payment | Dr 2010 / Cr 1020 | — | — | — |
| Reversal of an accrual | Dr 2020 / Cr 1080 (whole voucher) | ↓ | — | — |
| Reconciliation | `production_ledger_reconciliation`, `trial_balance` | **not checked vs actual** | — | — |

## 4. Can duplicate recognition or an unreconciled liability arise? — YES

1. **Duplicate recognition (double count).** If the knitting/dyeing conversion represents
   **own-employee labour**, that cost is recognised **twice**: once **capitalised** into inventory
   (1070 / 1085) through the 2020 accrual, and once **expensed** to P&L through payroll (6010). The
   two are never linked or offset. For the e2e example, ₹5,100 of conversion sits in finished-goods
   value **and** the same labour is in 6010.
2. **Unreconciled / phantom liability.** 2020 is only ever credited, so it **grows without bound**
   and is never settled against cash or against the payroll liability (2030). It is a permanent,
   unreconciled credit on the balance sheet.
3. **No accrued-vs-actual control.** The capitalised conversion is the **amount entered** by the
   operator; it is never compared to the actual labour/overhead cost. Over- or under-accrual is
   neither detected nor corrected.
4. **Trial balance still balances.** Because 2020 is a genuine credit, `trial_balance` stays
   balanced — so **TB balancing does not surface the problem**; only a dedicated 2020-vs-actual
   reconciliation would.

## 5. What is NOT a problem (scope guard)

- External job-work (2010) clears correctly via supplier payment — **out of scope**.
- Inventory sub-ledger ↔ GL reconciliation and WIP netting are correct
  (`production_ledger_reconciliation`, `stock_ledger_reconciliation`) — unaffected.
- GST, ITC, RCM — unaffected.

## 6. Conclusion

The H1 defect is confirmed on the current branch: **internal conversion labour can be double-counted
(inventory + payroll), and account 2020 Expenses Payable accumulates an unreconciled liability with
no clearing path.** Resolving it requires an accounting-policy decision (capitalise vs expense; how to
clear 2020 without double counting) that is a **CA decision** — see
`STAGE11_H1_CA_DECISIONS_REQUIRED.md`. No code or policy is changed by this audit.
