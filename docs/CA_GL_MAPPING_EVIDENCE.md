# CA GL Mapping Evidence Sheet — DRAFT for Chartered Accountant review

**Status:** DRAFT. **Nothing in this sheet is approved.** It is engineering evidence prepared for
the CA to review and sign off (decision-register items **F1 / CA2**). It lists every posting
**event** the ERP uses, the semantic **slots** each event posts to, and the **account code
currently configured** (a developer-seeded default, or — where marked — *none*, which blocks
posting until the CA supplies one).

Source of truth in code: `backend/app/services/accounting/posting_rules.py` (events + slots +
defaults) and `backend/app/seed/chart_of_accounts.py` (codes → names → types). Account codes are
**configurable per company** via `accounting_posting_rules`; a company row overrides the default.

**How the CA uses this sheet**
1. For each row, confirm the proposed account, or write the correct code in **"CA account"**.
2. Initial + date each section in the sign-off block (§6). Mappings may differ per company —
   record per-company exceptions in §5.
3. Section **§3 (fail-closed)** has **no defaults** — the CA must supply codes there before trading
   / direct-yarn-sale posting can be switched on. Until then the system refuses to post (HTTP 409),
   by design.

Account type key: **A** asset · **L** liability · **E** equity · **I** income · **X** expense/COGS.

---

## 1. Chart-of-accounts reference (codes used below)

| Code | Name | Type |
|---|---|---|
| 1020 | Bank - Current Account | A |
| 1040 | Accounts Receivable | A |
| 1060 | Yarn Inventory | A |
| 1070 | Greige Fabric Inventory | A |
| 1080 | Work in Progress | A |
| 1085 | Finished Fabric Inventory | A |
| 1090 | Dye Inventory | A |
| 1100 | Chemical Inventory | A |
| 1121 / 1122 / 1123 | Input CGST / SGST / IGST | A |
| 1590 | Accumulated Depreciation | A |
| 2010 | Accounts Payable | L |
| 2020 | Expenses Payable | L |
| 2030–2033 | Salary / PF / ESI / Professional-Tax Payable | L |
| 2041 / 2042 / 2043 | Output CGST / SGST / IGST | L |
| 2050 | TDS Payable | L |
| 3030 | Retained Earnings | E |
| 4010 | Fabric Sales | I |
| 4090 | Other Income | I |
| 4095 | Rounding Off | I |
| 5150 | Cost of Goods Sold | X |
| 6010/6011/6012 | Salaries / Employer PF / Employer ESI | X |
| 6110 | Depreciation | X |
| 6190 | Miscellaneous Expenses | X |
| 6195 | Inventory Adjustment (Shrinkage/Gain) | X |

*(Trading and direct-yarn-sale revenue/COGS/control accounts in §3 are intentionally not in the
seeded chart — the CA decides whether to reuse an existing code or open a new one.)*

---

## 2. Events WITH a developer-seeded default (confirm or override)

These post today using the default code shown. They are **developer defaults, not CA-approved** —
please confirm each, or write the correct code in "CA account".

### 2.1 Procurement / GRN
| Event | Slot | Default | Account name (type) | CA account | ✔ |
|---|---|---|---|---|---|
| YARN_GRN | inventory | 1060 | Yarn Inventory (A) | | |
| YARN_GRN | input_cgst / sgst / igst | 1121 / 1122 / 1123 | Input CGST/SGST/IGST (A) | | |
| YARN_GRN | payable | 2010 | Accounts Payable (L) | | |
| CHEMICAL_GRN | inventory | 1100 | Chemical Inventory (A) | | |
| CHEMICAL_GRN | input_cgst / sgst / igst | 1121 / 1122 / 1123 | Input GST (A) | | |
| CHEMICAL_GRN | payable | 2010 | Accounts Payable (L) | | |

### 2.2 Manufacturing (WIP → greige → finished)
| Event | Slot | Default | Account name (type) | CA account | ✔ |
|---|---|---|---|---|---|
| YARN_ISSUE | wip / inventory | 1080 / 1060 | WIP (A) / Yarn Inventory (A) | | |
| GREY_PRODUCTION | wip / yarn / greige / conversion_payable | 1080 / 1060 / 1070 / 2020 | WIP / Yarn / Greige / Expenses Payable | | |
| KNITTING_PRODUCTION | greige / wip | 1070 / 1080 | Greige / WIP | | |
| CHEMICAL_CONSUMPTION | wip / inventory | 1080 / 1100 | WIP / Chemical Inventory | | |
| DYE_CONSUMPTION | wip / inventory | 1080 / 1090 | WIP / Dye Inventory | | |
| DYEING_PRODUCTION | wip / greige / fg / expense_payable / jobwork_payable | 1080 / 1070 / 1085 / 2020 / 2010 | WIP / Greige / Finished / Expenses Payable / Accounts Payable | | |
| WIP_TO_FG | fg / wip | 1085 / 1080 | Finished / WIP | | |
| FINISHING_FG | fg / greige | 1085 / 1070 | Finished / Greige | | |
| OVERHEAD_ALLOCATION | wip | 1080 | WIP | | |

> **CA note (conversion cost):** recorded knitting/dyeing conversion is accrued to **Expenses
> Payable (2020)** and **capitalised into inventory** (not expensed to P&L). Please confirm this
> capitalisation policy, and the Direct-Expenses-vs-capitalisation treatment for job-work charges
> (decision-register **F3/CA-C**).

### 2.3 Dispatch / COGS
| Event | Slot | Default | Account name (type) | CA account | ✔ |
|---|---|---|---|---|---|
| COGS | cogs / fg | 5150 / 1085 | COGS (X) / Finished (A) | | |
| FABRIC_DELIVERY | cogs / greige / fg | 5150 / 1070 / 1085 | COGS / Greige / Finished | | |

### 2.4 Sales / GST
| Event | Slot | Default | Account name (type) | CA account | ✔ |
|---|---|---|---|---|---|
| SALES_INVOICE | receivable / sales / output_cgst/sgst/igst | 1040 / 4010 / 2041/2042/2043 | Receivable / Fabric Sales / Output GST | | |
| SALES_CREDIT_NOTE | receivable / sales / output GST | 1040 / 4010 / 2041/2042/2043 | (as above) | | |
| PURCHASE_DEBIT_NOTE | payable / inventory / input GST | 2010 / 1100 / 1121/1122/1123 | Payable / Chemical Inv / Input GST | | |
| GST_ADJUSTMENT | input/output GST, reversal_expense, round_off, round_off_counter | 1121-1123 / 2041-2043 / 6190 / 4095 / 1040 | Input/Output GST / Misc Exp / Rounding / Receivable | | |

> **CA note:** `PURCHASE_DEBIT_NOTE.inventory` defaults to **Chemical Inventory (1100)**. Confirm
> whether purchase debit notes should instead relieve the specific purchased inventory (yarn 1060,
> etc.). GST treatment on all notes requires CA confirmation.

### 2.5 Receipts / payments / payroll / assets / other
| Event | Slot | Default | Account name (type) | CA account | ✔ |
|---|---|---|---|---|---|
| CUSTOMER_RECEIPT | bank / receivable | 1020 / 1040 | Bank / Receivable | | |
| SUPPLIER_PAYMENT | payable / bank | 2010 / 1020 | Payable / Bank | | |
| PAYROLL | salary_expense / employer_pf / employer_esi | 6010 / 6011 / 6012 | Salaries / Employer PF / ESI | | |
| PAYROLL | salary_payable / pf_payable / esi_payable / pt_payable / tds_payable | 2030 / 2031 / 2032 / 2033 / 2050 | Payables (L) | | |
| ASSET_CAPITALISATION | credit | 1020 | Bank (credit account supplied per document) | | |
| DEPRECIATION | expense / accumulated | 6110 / 1590 | Depreciation / Accum. Dep. | | |
| ASSET_DISPOSAL | accumulated / proceeds / gain / loss | 1590 / 1020 / 4090 / 6190 | Accum.Dep / Bank / Other Income / Misc Exp | | |
| STOCK_ADJUSTMENT | adjustment / yarn / chemical / dye | 6195 / 1060 / 1100 / 1090 | Inventory Adjustment / inventories | | |
| YEAR_END | retained_earnings | 3030 | Retained Earnings (E) | | |
| INTERCOMPANY_SALE | income / output GST | 4010 / 2041-2043 | Fabric Sales / Output GST | | |
| INTERCOMPANY_PURCHASE | expense / input GST | 5150 / 1121-1123 | COGS / Input GST | | |

> **CA note (intercompany):** the due-from/due-to **control accounts** are NOT set here — they come
> from the approved `IntercompanyAccountMapping` (a separate CA decision). Asset capitalisation's
> **credit** account is chosen per document (bank/payable/capital); 1020 is only the default.

---

## 3. Events with NO default — FAIL-CLOSED until the CA supplies codes ⚠️

These event types are **intentionally absent** from the seeded defaults. Posting is **refused
(HTTP 409)** until a company configures each slot — there is **no silent fall-back** to a
manufactured-fabric account. Trading fabric and direct yarn sales **cannot post** until the CA
fills these in. (Required-slot source: `TRADING_EVENT_SLOTS`, `YARN_EVENT_SLOTS`.)

| Event | Required slots | Purpose | CA account per slot |
|---|---|---|---|
| TRADING_GRN | inventory, input_cgst, input_sgst, input_igst, payable | Trading-fabric goods receipt | |
| TRADING_DELIVERY | cogs, inventory | Trading dispatch COGS | |
| TRADING_SALES | receivable, sales, output_cgst, output_sgst, output_igst | Trading sales revenue + output GST | |
| TRADING_PURCHASE_RETURN | payable, inventory, input_cgst, input_sgst, input_igst | Trading purchase return (debit note) | |
| TRADING_SALES_RETURN | cogs, inventory | Trading sales return restock/COGS reversal | |
| TRADING_ADJUSTMENT | adjustment, inventory | Trading stock adjustment | |
| YARN_DELIVERY | cogs, inventory | Direct yarn-sale COGS (relieves yarn inventory) | |
| YARN_SALES | receivable, sales, output_cgst, output_sgst, output_igst | Direct yarn-sale revenue + output GST | |

> **CA decision needed:** trading-fabric sales/COGS and direct-yarn-sale revenue/COGS must use
> **separate** accounts from manufactured fabric (do **not** reuse Fabric Sales 4010 / COGS 5150 /
> Greige 1070 / Finished 1085). The CA decides whether to reuse existing codes or open new ledger
> accounts (e.g. a Trading Sales income account, Trading COGS, Trading Fabric Inventory, Yarn Sales
> income, Yarn COGS) and supplies the codes above. The GST treatment for trading returns is also a
> CA decision (decision-register **F4/CA5**).

---

## 4. Note on GST slot mechanics

Intra-state supply posts **CGST + SGST**; inter-state posts **IGST**. The ERP computes the split
from the tax code and the counterparty state; the CA only maps the three ledger accounts
(CGST/SGST/IGST) per direction (input vs output). No GST *rate* or statutory treatment is decided
by the ERP — those remain CA/GST-practitioner decisions.

---

## 5. Per-company exceptions

Mappings are configurable per company (database-per-company). Record any company that should
deviate from the codes above:

| Company | Event | Slot | Company-specific account | Reason | CA ✔ |
|---|---|---|---|---|---|
| | | | | | |

---

## 6. CA sign-off

| Section | Reviewed by (CA) | Initials | Date | Notes / corrections attached |
|---|---|---|---|---|
| §2.1 Procurement/GRN | | | | |
| §2.2 Manufacturing | | | | |
| §2.3 Dispatch/COGS | | | | |
| §2.4 Sales/GST | | | | |
| §2.5 Receipts/Payroll/Assets/Other | | | | |
| §3 Trading & yarn-sale (fail-closed) | | | | |
| §4 GST mechanics | | | | |

**Until this sheet is signed and the §3 accounts are configured, real accounting posting for the
affected flows stays disabled (fail-closed). This draft is not an approval and no code was changed
to produce it.**
