# CFO GL & Accounting Audit

Transaction → accounting-event → debit/credit review, mapping findings, and approval requirements.
Source: `app/services/accounting/posting_rules.py`, `app/seed/chart_of_accounts.py`, the posting
services, and the balanced worked examples in `CA_GL_WORKED_EXAMPLES.md`. **No mapping was changed.**

## 1. Transaction → event → debit/credit (verified balanced)

| Business transaction | Event | Dr | Cr | Posting gate |
|---|---|---|---|---|
| Yarn/chemical purchase (GRN) | YARN_GRN / CHEMICAL_GRN | Inventory + Input GST | Accounts Payable | **DEFAULT (not CA-approved)** |
| Yarn issue to production | YARN_ISSUE | WIP (1080) | Yarn (1060) | DEFAULT |
| Knitting → grey | GREY_PRODUCTION | WIP→Greige; WIP(conv) | Greige; **Expenses Payable (2020)** | DEFAULT |
| Dyeing (grey in; dyed out) | DYEING_PRODUCTION | WIP; Finished | Greige; **Exp Payable/AP** | DEFAULT |
| Finishing | FINISHING_FG | Finished (1085) | Greige (1070) | DEFAULT |
| Dispatch / COGS | FABRIC_DELIVERY / COGS | COGS (5150) | Finished/Greige | DEFAULT |
| Sales invoice | SALES_INVOICE | Receivable | Sales + Output GST | DEFAULT |
| Customer receipt | CUSTOMER_RECEIPT | Bank | Receivable | DEFAULT |
| Supplier payment | SUPPLIER_PAYMENT | Payable | Bank | DEFAULT |
| Credit/debit note | SALES_CREDIT_NOTE / PURCHASE_DEBIT_NOTE | (reverses invoice) | | DEFAULT |
| Payroll | PAYROLL | Salary/PF/ESI exp | Payables (salary/PF/ESI/PT/TDS) | DEFAULT |
| Overhead allocation | OVERHEAD_ALLOCATION | WIP | (counter per service) | DEFAULT |
| Stock adjustment | STOCK_ADJUSTMENT | Adjustment (6195) / inventory | inventory / 6195 | DEFAULT |
| Depreciation / asset disposal | DEPRECIATION / ASSET_DISPOSAL | Dep exp / Accum / Bank | Accum / Income / Loss | DEFAULT |
| GST adjustment / RCM / ITC | GST_ADJUSTMENT / RCM | per gst_adjustment service | | DEFAULT |
| Intercompany sale/purchase | INTERCOMPANY_* | per intercompany mapping | | DEFAULT + approved IC map |
| Year-end | YEAR_END | (P&L close) | Retained Earnings (3030) | DEFAULT |
| **Trading GRN/dispatch/sales/returns** | TRADING_* | — | — | **FAIL-CLOSED (no default)** |
| **Direct yarn sale** | YARN_DELIVERY / YARN_SALES | — | — | **FAIL-CLOSED (no default)** |

## 2. Findings

### F-GL-1 (CRITICAL, control) — posting is only partially fail-closed
`resolve_account` returns a built-in `DEFAULT_RULES[event][slot]` for all manufacturing/standard/GST/
payroll events; only TRADING_* and YARN_* (absent from `DEFAULT_RULES`) raise and block posting. So
**the moment any posting path is used, the majority of entries post to developer-chosen accounts the
CA has not approved.** There is no single company-level "posting enabled" switch.
- **Business/financial impact:** entries could be booked to unapproved accounts, producing financial
  statements the CA has not sanctioned.
- **Correction:** add a company-level **"accounting_posting_enabled" gate** (off by default) checked
  by the posting engine, OR require the CA to explicitly approve the §2 default mappings before any
  posting is enabled. **Developer work required; policy: CA must approve the defaults.**
- **Blocks:** live posting / production. Safe to build the gate without changing any mapping.

### F-GL-2 (HIGH) — conversion accrual to Expenses Payable (2020) has no automated clearing
`GREY_PRODUCTION` and `DYEING_PRODUCTION` credit **Expenses Payable (2020)** to capitalise recorded
internal conversion into inventory. Inspection found **only credits** to 2020 — **no automated debit
that clears it** against the actual labour/overhead paid via PAYROLL (6010/6011/6012). If internal
conversion is also expensed through payroll, conversion is **double-counted** (inventory asset +
current-period expense) and 2020 accumulates as a phantom liability.
- **Impact:** overstated liabilities; potential double-count of conversion in P&L/BS.
- **Correction (CA decision):** define the treatment — either (a) credit a **conversion-applied/
  absorbed contra-expense** instead of a payable, with a period true-up against actual labour, or
  (b) keep 2020 and post a monthly **clearing entry** (Dr 2020 / Cr labour-absorbed) with a
  reconciliation report. **CA approval required; then developer work (posting + reconciliation).**
- **Blocks:** correct financial statements once posting is enabled.

### F-GL-3 (LOW) — PURCHASE_DEBIT_NOTE relieves Chemical Inventory (1100) by default
A purchase debit note should relieve the **specific** inventory returned (yarn 1060, dye 1090, etc.).
Confirm per-inventory mapping with the CA. **CA confirm; small developer change if needed.**

### F-GL-4 (LOW/MEDIUM) — single manufactured COGS (5150)
Manufactured COGS posts to one account (5150). Trading/yarn COGS are correctly **separate**
(fail-closed, CA to map). For product-line profitability some CFOs want manufactured COGS split by
product/stage — a **reporting** option, not a correctness issue. **Management/CA reporting decision.**

### F-GL-5 (confirm) — INTERCOMPANY control accounts
Due-from/due-to come from the approved `IntercompanyAccountMapping` (separate), not `DEFAULT_RULES`.
Confirm the mapping is populated and approved before any intercompany posting.

## 3. Missing / ambiguous accounts
- No dedicated **trading** revenue/COGS/inventory or **yarn-sale** revenue/COGS accounts are seeded —
  **by design** (CA supplies them; fail-closed until then). Recommend the CA opens distinct ledgers so
  trading and yarn-sale results never mix with manufactured fabric.
- Chart of accounts otherwise complete; no duplicate accounts found.

## 4. Approval requirements (summary — see `CA_GL_MAPPING_EVIDENCE.md` for the full sheet)
- **CA:** approve §2 default mappings; supply §3 trading/yarn accounts; decide F-GL-2 conversion
  treatment; confirm F-GL-3 debit-note inventory; return-GST treatment; RCM applicability; ITC
  eligibility; cash-flow statement format; opening valuations.
- **Developer (safe, no policy change):** the posting-enabled gate (F-GL-1); conversion-clearing
  posting + reconciliation once CA defines the treatment (F-GL-2).

## 5. Debit/credit integrity
Every event's voucher is validated **balanced** by the posting engine (Σ Dr = Σ Cr), confirmed by the
captured worked examples and by `test_accounting_invariants.py` + the e2e reconciliation
(`stock_ledger_reconciliation` + `trial_balance` green at each handoff). No unbalanced or
wrong-sided posting was found in the reviewed events.
