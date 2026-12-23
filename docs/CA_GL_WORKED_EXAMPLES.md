# CA GL Worked Examples — sample vouchers per posting event (DRAFT for review)

**Status:** DRAFT companion to `CA_GL_MAPPING_EVIDENCE.md`. **Nothing here is approved.** It shows
the exact debit/credit lines the posting engine produces, so the CA can approve the *mappings* by
seeing their effect. Every voucher below is **balanced (Σ Dr = Σ Cr)**.

**Provenance tags**
- **[captured]** — produced by running the real services on seeded demo data and dumping the
  actual `journal_lines` (reproducible via `scripts`-style capture; manufactured chain uses the
  seeded default accounts).
- **[from mapping]** — the two/few-line structure is deterministic from the `DEFAULT_RULES`
  mapping; shown symbolically with the default code (not separately captured here).
- **[symbolic — CA codes pending]** — a fail-closed event with no default; accounts shown as
  `<slot>` placeholders the CA fills in (see mapping sheet §3).

Worked scenario for the manufactured chain (one consistent story):
**200 kg yarn @ ₹240 received; 100 kg issued to a knitting order; ₹600 actual knitting conversion;
100 kg greige dyed with ₹3,000 dyeing + ₹1,500 chemical charges; all 100 kg finished dispatched at
₹400/kg.**

---

## A. Manufactured chain (captured — seeded default accounts)

### A1. Yarn GRN — `YARN_GRN`  **[captured]**
Lot of 200 kg @ ₹240 = ₹48,000 (cost-only lot, no tax in this capture):
```
Dr 1060 Yarn Inventory            48,000.00
   Cr 2010 Accounts Payable                 48,000.00
```
*General case with GST (from mapping):* add `Dr 1121/1122 Input CGST/SGST` (or `Dr 1123 Input IGST`
inter-state) for the tax, and credit `2010` the invoice total. The CA maps 1060 / 1121 / 1122 /
1123 / 2010.

### A2. Yarn issue to WIP — `YARN_ISSUE`  **[captured]**
100 kg issued FIFO @ ₹240 = ₹24,000:
```
Dr 1080 Work in Progress          24,000.00
   Cr 1060 Yarn Inventory                   24,000.00
```

### A3. Grey production (knitting) — `GREY_PRODUCTION`  **[captured]**
Two balanced legs: conversion accrual, then greige receipt (yarn 24,000 + conversion 600 = 24,600):
```
Dr 1080 Work in Progress             600.00      (actual knitting conversion)
   Cr 2020 Expenses Payable                    600.00
Dr 1070 Greige Fabric Inventory   24,600.00
   Cr 1080 Work in Progress                 24,600.00
```
*CA note:* conversion is **capitalised into greige inventory** via Expenses Payable (2020), not
expensed to P&L. Confirm this policy.

### A4. Dyeing — grey into dyeing WIP — `DYEING_PRODUCTION` (issue)  **[captured]**
```
Dr 1080 Work in Progress          24,600.00
   Cr 1070 Greige Fabric Inventory          24,600.00
```

### A5. Dyeing — dyed fabric received — `DYEING_PRODUCTION` (output)  **[captured]**
Dyeing ₹3,000 + chemical ₹1,500 = ₹4,500 accrued; finished = 24,600 + 4,500 = 29,100:
```
Dr 1080 Work in Progress           4,500.00      (dyeing + chemical charges)
   Cr 2020 Expenses Payable                  4,500.00
Dr 1085 Finished Fabric Inventory 29,100.00
   Cr 1080 Work in Progress                 29,100.00
```
*CA note:* outside job-work dyeing would credit **2010 Accounts Payable** (jobwork_payable) instead
of 2020. Chemical cost here is a **manually-entered charge**, not an auto-consumption of chemical
inventory.

### A6. Dispatch / COGS — `FABRIC_DELIVERY`  **[captured]**
All 100 kg finished (₹29,100) dispatched:
```
Dr 5150 Cost of Goods Sold        29,100.00
   Cr 1085 Finished Fabric Inventory        29,100.00
```
*(Partial dispatch posts COGS pro-rata to the quantity shipped; the e2e test dispatches 60/40 and
asserts COGS = 17,460 then the remainder.)*

### A7. Opening stock — `OB` (reference)  **[captured]**
```
Dr 1060 Yarn Inventory           480,000.00
Dr 1090 Dye Inventory          1,350,000.00
Dr 1100 Chemical Inventory        17,500.00
   Cr 3010 Owner's Capital               1,847,500.00
```
*(Illustrative seeded opening; real opening values are a CA decision — decision-register F2/F5.)*

---

## B. Revenue, GST, receipts & payments (from mapping — deterministic structure)

### B1. Sales invoice — `SALES_INVOICE`  **[from mapping]**
100 kg @ ₹400 = ₹40,000 taxable, GST 5% intra-state (example rate; the GST **rate** is a
CA/GST decision, not set by the ERP):
```
Dr 1040 Accounts Receivable       42,000.00      (taxable + GST)
   Cr 4010 Fabric Sales                     40,000.00
   Cr 2041 Output CGST                       1,000.00
   Cr 2042 Output SGST                       1,000.00
```
Inter-state variant credits `2043 Output IGST 2,000.00` instead of CGST+SGST.

### B2. Customer receipt — `CUSTOMER_RECEIPT`  **[from mapping]**
```
Dr 1020 Bank - Current Account    42,000.00
   Cr 1040 Accounts Receivable              42,000.00
```

### B3. Supplier payment — `SUPPLIER_PAYMENT`  **[from mapping]**
```
Dr 2010 Accounts Payable          48,000.00
   Cr 1020 Bank - Current Account           48,000.00
```

### B4. Sales credit note — `SALES_CREDIT_NOTE`  **[from mapping]** — reverses B1 (full/partial):
```
Dr 4010 Fabric Sales              40,000.00
Dr 2041 Output CGST                1,000.00
Dr 2042 Output SGST                1,000.00
   Cr 1040 Accounts Receivable              42,000.00
```

### B5. Purchase debit note — `PURCHASE_DEBIT_NOTE`  **[from mapping]** (default inventory slot =
Chemical 1100; CA to confirm which inventory a debit note relieves):
```
Dr 2010 Accounts Payable          21,000.00
   Cr 1100 Chemical Inventory               20,000.00
   Cr 1121 Input CGST                          500.00
   Cr 1122 Input SGST                          500.00
```

### B6. Payroll — `PAYROLL`  **[from mapping]**:
```
Dr 6010 Salaries                 100,000.00
Dr 6011 Employer PF Contribution  12,000.00
Dr 6012 Employer ESI Contribution  3,250.00
   Cr 2030 Salary Payable                   X
   Cr 2031 PF Payable                        X
   Cr 2032 ESI Payable                       X
   Cr 2033 Professional Tax Payable          X
   Cr 2050 TDS Payable                       X
```
(amounts per payroll run; statutory rates are a payroll/CA decision.)

### B7. Depreciation — `DEPRECIATION`  **[from mapping]**:
```
Dr 6110 Depreciation               <amount>
   Cr 1590 Accumulated Depreciation         <amount>
```

---

## C. Fail-closed events — CA codes pending **[symbolic]**

These cannot post until the CA supplies accounts (mapping sheet §3). Structure shown so the CA sees
what each needs; `<slot>` = the account the CA will map.

### C1. Trading GRN — `TRADING_GRN`
```
Dr <inventory>                    <taxable>
Dr <input_cgst> / <input_sgst>    <gst>        (or Dr <input_igst> inter-state)
   Cr <payable>                              <invoice total>
```

### C2. Trading dispatch — `TRADING_DELIVERY`
```
Dr <cogs>                         <fifo cost of goods shipped>
   Cr <inventory>                            <fifo cost>
```

### C3. Trading sales invoice — `TRADING_SALES`
```
Dr <receivable>                   <taxable + gst>
   Cr <sales>                                <taxable>
   Cr <output_cgst>/<output_sgst>            <gst>   (or <output_igst>)
```

### C4. Trading purchase return (debit note) — `TRADING_PURCHASE_RETURN`
```
Dr <payable>                      <fifo cost + gst>
   Cr <inventory>                            <fifo cost>
   Cr <input_cgst>/<input_sgst>/<input_igst> <gst reversed>
```

### C5. Trading sales return — `TRADING_SALES_RETURN`
```
Dr <sales_return> + Dr <output gst>  (revenue + GST reversed, credited to <receivable>)
Dr <inventory> / Cr <cogs>           (RESTOCK only; DAMAGED/REJECTED not restocked)
```
*(The returns engine computes the FIFO cost and GST; the CA supplies the accounts and confirms the
return GST treatment — decision-register F4/CA5.)*

### C6. Direct yarn sale — `YARN_DELIVERY` + `YARN_SALES`
```
YARN_DELIVERY:  Dr <cogs>  <fifo yarn cost> ; Cr <inventory 1060 yarn>  <fifo cost>
YARN_SALES:     Dr <receivable> <taxable+gst> ; Cr <sales> <taxable> ; Cr <output gst>
```
Must use **separate** yarn-sale revenue/COGS accounts — never Fabric Sales 4010 / COGS 5150.

---

## D. How to verify independently

The manufactured-chain vouchers (§A) are the engine's real output on seeded demo data and are
asserted end-to-end (quantities, values, GL balances, reconciliation) by
`backend/tests/test_e2e_grey_to_dyed_sales.py`. Every voucher the engine posts is validated
balanced by the posting engine itself. The §B/§C structures follow directly from the mappings in
`CA_GL_MAPPING_EVIDENCE.md`; once the CA confirms the account codes there, these become the live
postings.

**No approval is implied by these examples, and no application code was changed to produce them.**
