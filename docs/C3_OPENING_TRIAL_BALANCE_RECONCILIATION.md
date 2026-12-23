# C3 — Opening Trial-Balance Reconciliation & Validation Process

**Branch:** feat/multi-company-production-ready · **Base commit:** 8144fab · **Date:** 2026-12-23
**Status:** Process / preparation only. **No opening balances are imported or posted; no existing
balance is altered.** Opening figures must come from company records, physical verification and
approval. This document defines **how** to reconcile and validate opening data before it is entered —
it contains **no** real balances.

Companion files: `docs/C3_PHYSICAL_STOCK_COUNT_SOP.md`,
`docs/C3_INVENTORY_VALUATION_WORKSHEET.xlsx`, `docs/C3_OPENING_BALANCE_TEMPLATE.xlsx`.

---

## 1. Reconciliations required before opening entry

Each reconciliation below must be **completed, signed and tie to zero (or an approved, documented
difference)** before any opening balance is entered into the ERP.

| # | Reconciliation | Source A | Source B | Must tie |
|---|----------------|----------|----------|----------|
| R1 | Physical vs book inventory | Physical count (SOP) | ERP sub-ledger qty at cutover | Qty difference = 0 or approved |
| R2 | Inventory valuation vs inventory GL | Approved valuation worksheet value | Opening inventory GL (1060/1070/1085/1100/…) | Value equal |
| R3 | Receivables subledger vs control | Customer-wise open invoices | Opening AR control (1040) | Equal |
| R4 | Payables subledger vs control | Supplier-wise open bills (incl. job-work 2010) | Opening AP control (2010) | Equal |
| R5 | Bank vs statement | Company bank ledger opening | Bank statement balance at cutover | Equal (after reconciling items) |
| R6 | Other GL vs supporting records | Fixed-asset register, loan schedules, capital, statutory | Opening GL (1510/1519/2060/3010/3020/2031…) | Equal |
| R7 | **Opening TB balance** | Σ opening debits | Σ opening credits | **Equal (TB balances)** |

## 2. Account coverage (opening balance template)

Cash & bank; receivables; payables; inventory (raw/yarn/grey/finished/chemicals/WIP as applicable);
fixed assets & accumulated depreciation; loans & other liabilities; capital & retained earnings;
statutory balances (GST, TDS, PF/ESI/PT where carried); and any other relevant GL account. Each line
carries **debit, credit, supporting reference, approval status, and a reconciliation (tie-out) field**.

## 3. Procedure

1. Finance completes `C3_INVENTORY_VALUATION_WORKSHEET.xlsx` (per SOP) → inventory value by
   company/factory/warehouse, each line **approved**.
2. Finance completes `C3_OPENING_BALANCE_TEMPLATE.xlsx` for every GL account from company records.
3. Run R1–R6; record each tie-out and attach evidence. Unresolved items go to the exception report (§4).
4. Verify R7: Σ debits == Σ credits (the template's totals row). A non-zero difference **blocks**
   opening entry.
5. CA/finance sign the reconciled pack. Only then is opening entry scheduled through the ERP cutover
   process (P7) under the **A-1 posting gate** (default OFF; enabled only with explicit approval at
   go-live) — **outside** this programme.

## 4. Exception reporting (unresolved differences)

Maintain an **exceptions register** (a tab in the worksheet or a separate sheet) listing every
unresolved difference: reconciliation ref (R1–R7), company/factory/account/item, book value, verified
value, difference, suspected cause, owner, status (Open/Investigating/Resolved), and resolution/
approval. **No opening balance is entered while any R1–R7 item is Open.** Differences may only be
cleared by (a) correction of the source record, or (b) a CA/finance-approved adjustment with evidence
— never by overwriting to force a tie.

## 5. Hard safety rules (this programme)

- **Do not** import or post actual opening balances. **Do not** alter existing balances.
- **Do not** invent quantities, unit costs, account balances or valuation methods.
- Opening figures enter the ERP only later, through the approved cutover + A-1-gated posting, with
  finance/CA sign-off. Engineering's role here is the **process and templates only**.

## 6. What the ERP already provides to support this (reference)

- Per-company sub-ledgers and GL; `trial_balance()` (balanced check); `stock_ledger_reconciliation()`
  (stock vs GL); AR/AP and bank/GST reconciliation modules (P6); the cutover lifecycle with preflight,
  fingerprint and snapshot (P7). These are the tools finance will use to validate opening entry **when
  it happens** — they are not invoked to post anything here.
