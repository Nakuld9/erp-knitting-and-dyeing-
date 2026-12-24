# Stage 17 — Account 2020 (Expenses Payable) Balance Audit (READ-ONLY)

**Branch:** feat/multi-company-production-ready · **Base commit:** 680c969 · **Date:** 2026-12-24
**Status:** Read-only audit. **No historical voucher, balance, mapping, policy or posting is altered.**
Re-verified on the current branch; the conversion-cost flow is unchanged since Stage 11/12.

## 1. Every posting into account 2020 (code-traced)

| Source | Service (file:line) | Entry | Voucher attribution |
|--------|---------------------|-------|---------------------|
| **Knitting conversion** | `bom/production.py:375` (`value_grey_output`) | `Dr 1080 WIP / Cr 2020` (conversion), then `Dr 1070 Greige / Cr 1080` | type `PJ`; ref `PO:{number}:grey`; `company_id`; `branch_id = order.factory_id`; `source_module="PRODUCTION_ORDER"`; `source_id = production_order.id` |
| **Internal dyeing charges** | `dyeing/service.py:376` (`complete_job`) | `Dr 1080 WIP / Cr 2020` (dyeing+chemical), then `Dr 1085 FG / Cr 1080` | type `PJ`; ref `DYE:{number}:dyed`; `company_id`; `branch_id = job.factory_id`; `source_module="DYEING_JOB"`; `source_id = dyeing_job.id` |

**Credits only.** A code search of `app/services` for any **debit** of 2020 returns none.

## 2. Reversals touching account 2020

- `production.cancel_order` (`bom/production.py:481`) reverses the **YARN_ISSUE** voucher
  (`PO:{num}:issue:{cons.id}`) and **refuses if grey output has already been valued**. It therefore
  **does not reverse the 2020-crediting grey valuation voucher** (`PO:{num}:grey`).
- `trading_returns` and `opening_financial` reversals touch other accounts, not 2020.
- **Conclusion:** no *workflow* reverses a 2020 credit. The only way to reverse one is a **manual**
  generic reversal via `POST /api/vouchers/{id}/reverse` (`reverse_voucher`), which is A-1-gated and
  leaves an audit trail but is not part of any conversion workflow.

## 3. Historical balance reconciliation requirements

To reconcile the live GL 2020 balance per company, reconstruct it from source (read-only query, no
posting):

```
2020 balance (company) =
    Σ (credits from posted vouchers where posting_reference LIKE 'PO:%:grey' or 'DYE:%:dyed'
       and line.account_code = '2020')
  − Σ (debits from any REVERSAL voucher of those references)
```
- **Source transaction references:** the `posting_reference` (`PO:{num}:grey`, `DYE:{num}:dyed`) ties
  each credit to its production order / dyeing job; `voucher.source_module` + `source_id` give the
  object id; `voucher.id` + journal line give the exact amount and date.
- **Company/factory/production-order attribution:** available on every credit via
  `company_id` + `branch_id` (factory) + `source_module`/`source_id` (order/job). No credit is
  anonymous.
- **Expected invariant after the H1 register is built (Stage 11 design):**
  `Σ conversion_accrual.open_amount (company) == GL 2020 credit balance (company)`.

## 4. Knitting vs dyeing cost flows into 2020

| Flow | Amount credited to 2020 | Capitalised into |
|------|-------------------------|------------------|
| Knitting | `order.actual_knitting_conversion_cost` (only if entered) | Greige inventory 1070 |
| Internal dyeing | dyeing charge + chemical cost (internal mode) | Finished fabric 1085 |
| External job-work dyeing | **2010** (not 2020), party=supplier | Finished fabric 1085 |

External job-work (2010) is cleared by `banking.supplier_payment` and is **out of scope**; only
**internal** conversion lands in 2020.

## 5. Payroll linkage (the double-count exposure)

- Payroll (`payroll.py:159`): `Dr 6010 Salaries / Cr 2030 Salary Payable` (+ statutory). It touches
  **neither 2020 nor inventory** and carries **no reference** to a production order or dyeing job.
- There is **no field, table or posting** linking a 2020 conversion accrual to the payroll that paid
  the labour. If the knitting/dyeing conversion represents own-employee labour, the same economic cost
  is in **inventory (via 2020)** and in **P&L (via 6010)** simultaneously — unreconciled.

## 6. Accrued-vs-actual differences

- The amount credited to 2020 is the **operator-entered** conversion (`actual_knitting_conversion_cost`,
  dyeing `record_costs`), not a measured actual. It is **never compared** to any actual cost source
  (payroll, overhead, job-worker invoice). Over-/under-accrual is **neither detected nor adjusted**.

## 7. Unmatched / unreconciled balances

- **Every** 2020 credit is currently unmatched and unreconciled: there is no clearing, no payment
  link, and (for grey) no workflow reversal. The 2020 balance equals the **sum of all internal
  conversion ever accrued**, net only of any manual reversals.
- `production_ledger_reconciliation` and `trial_balance` do **not** flag this (2020 is a real credit;
  TB stays balanced), so it is invisible to existing reconciliations — a dedicated 2020-vs-actual
  reconciliation (Stage 11 design, not built) is required to surface it.

## 8. Data available for a future reconstruction (no posting)

All of: `vouchers(company_id, branch_id, voucher_date, posting_reference, source_module, source_id,
status)` + `journal_lines(account_code='2020', debit, credit)` + the source `production_orders` /
`dyeing_jobs`. This is sufficient to build the Stage-11 accrual register and the month-end
reconciliation **once CA approves the treatment** — no historical data is missing.

## 9. Safety

Read-only audit. No voucher, balance, mapping, policy or posting changed; A-1 gate unchanged; all
real-company gates OFF; no company enabled; no real postings. Not a production-readiness claim.
