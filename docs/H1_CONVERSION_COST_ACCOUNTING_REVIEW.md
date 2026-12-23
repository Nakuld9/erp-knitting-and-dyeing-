# H1 — Conversion-Cost Accounting Review (AS-IS, traced from code)

**Branch:** feat/multi-company-production-ready · **Base commit:** 8144fab · **Date:** 2026-12-23
**Status:** Investigation / documentation only. **No accounting code, GL mapping or posting behaviour
is changed by this document.** All "proposed" treatment is in the separate CA Decision Paper and is
**not** implemented (no CA approval exists in the repository — see §9).

This review traces the **actual** debit/credit entries in the current code. It does not rely on any
earlier illustrative example. Every claim cites a file and line.

---

## 1. Chart accounts involved (seeded)

| Code | Name | Normal side | Role in conversion costing |
|------|------|-------------|----------------------------|
| 1060 | Yarn Inventory | Dr | Raw material consumed into WIP |
| 1070 | Greige Fabric Inventory | Dr | Grey fabric (capitalised yarn + knitting conversion) |
| 1080 | Work in Progress | Dr | Transient; nets to zero per completed order/job |
| 1085 | Finished Fabric Inventory | Dr | Dyed fabric (grey + dyeing conversion) |
| 2010 | Accounts Payable | Cr | **Supplier** payables (job-work, GRN) — has a clearing path |
| 2020 | **Expenses Payable** | Cr | **Internal conversion accrual** (knitting + dyeing) — **NO clearing path** |
| 2030 | Salary Payable | Cr | Payroll net pay |
| 2031/2032/2033/2050 | PF / ESI / PT / TDS Payable | Cr | Payroll statutory |
| 6010/6011/6012 | Salaries / Employer PF / Employer ESI | Dr | **Payroll expensed to P&L** |
| 5150 | Cost of Goods Sold | Dr | On dispatch/delivery |

GL mappings are configurable per company (`accounting_posting_rules`) and fall back to
`DEFAULT_RULES` in `backend/app/services/accounting/posting_rules.py`.

---

## 2. Conversion-cost lifecycle — the actual postings

### 2.1 Knitting conversion (grey production)
`backend/app/services/bom/production.py` → `value_grey_output()` (lines 323–395).

- Actual knitting conversion is **stored** on the order by
  `record_actual_knitting_conversion_cost()` (no GL at that point).
- At grey valuation, the balanced production journal `PJ`, reference `PO:{num}:grey`
  (`DEFAULT_RULES["GREY_PRODUCTION"] = {wip:1080, yarn:1060, greige:1070, conversion_payable:2020}`):

```
If conversion > 0:
    Dr 1080 WIP                 conversion        "Knitting conversion into WIP"   (production.py:374)
    Cr 2020 Expenses Payable    conversion        "Conversion accrued"             (production.py:375)
Dr 1070 Greige Inventory        total (yarn+conv) "Grey fabric received"           (production.py:376)
Cr 1080 WIP                     total             "WIP to greige"                  (production.py:377)
```
(The yarn leg Dr 1080 / Cr 1060 was already posted at **issue** time — `issue_material`, YARN_ISSUE.)
Net effect: **greige inventory (1070) capitalises the conversion; 2020 Expenses Payable carries a
credit (liability) for the conversion.**

### 2.2 Dyeing conversion (internal)
`backend/app/services/dyeing/service.py` → `complete_job()` (lines 250–388),
`DEFAULT_RULES["DYEING_PRODUCTION"] = {wip:1080, greige:1070, fg:1085, expense_payable:2020, jobwork_payable:2010}`.

```
Internal dyeing charges (dyeing + chemical, non-job-work):
    Dr 1080 WIP                 exp     "Dyeing charges into WIP"        (service.py:375)
    Cr 2020 Expenses Payable    exp     "Dyeing charges accrued"        (service.py:376)
Job-work (external) portion, if any:
    Dr 1080 WIP                 jobwork "Job-work into WIP"             (service.py:378)
    Cr 2010 Accounts Payable    jobwork "Job-work payable" (party=supplier) (service.py:379-381)
Dr 1085 Finished Fabric         total   "Dyed fabric received"         (service.py:382)
Cr 1080 WIP                     total   "WIP to finished fabric"       (service.py:383)
```
Net effect: **finished fabric (1085) capitalises dyeing conversion; internal charges credit 2020,
external job-work credits 2010 (a supplier payable).**

### 2.3 Payroll
`backend/app/services/payroll.py` → `run_payroll()` (lines 99–165),
`DEFAULT_RULES["PAYROLL"] = {salary_expense:6010, employer_pf:6011, employer_esi:6012,
salary_payable:2030, pf_payable:2031, esi_payable:2032, pt_payable:2033, tds_payable:2050}`.

```
Dr 6010 Salaries              gross            "Salaries"
Dr 6011 Employer PF           employer PF      (if any)
Dr 6012 Employer ESI          employer ESI     (if any)
Cr 2030 Salary Payable        net
Cr 2031/2032/2033/2050        statutory payables
```
Net effect: **labour is expensed to P&L (6010–6012) and a net/statutory liability (2030/31/32/33/50)
is raised.** Payroll touches **neither 2020 nor inventory**.

### 2.4 Supplier / conversion-cost payment
`backend/app/services/banking.py` → `supplier_payment()` (lines 50–63);
`backend/app/services/payments.py` → `post_approved_payment()`.
`DEFAULT_RULES["SUPPLIER_PAYMENT"] = {payable:2010, bank:1020}`.
```
Dr 2010 Accounts Payable      amount (party=supplier)
Cr 1020 Bank                  amount
```
Net effect: **clears 2010 (supplier payables, incl. external job-work and GRN).**
**No service anywhere debits/clears 2020 Expenses Payable** (verified by code search across
`backend/app/services`).

### 2.5 Reversal
`backend/app/services/accounting/posting_engine.py` → `reverse_voucher()` posts an equal-and-opposite
balanced voucher (new journal lines). It is generic and gated by A-1 (CFO control). There is no
conversion-specific reversal/clearing logic.

---

## 3. The core finding (existing behaviour)

1. **2020 Expenses Payable has no clearing path.** Knitting conversion (§2.1) and internal dyeing
   charges (§2.2) credit 2020, but no code ever debits it. It grows monotonically and is never
   settled against cash or against payroll.
2. **Double-recognition risk for internal labour.** If the knitting/dyeing conversion represents
   **own-employee labour**, that cost is recognised **twice**: once **capitalised** into inventory
   (1070/1085) via the 2020 accrual, and again **expensed** to P&L via payroll (6010–6012). The two
   are never offset.
3. **Job-work (external) is handled correctly today**: it accrues to 2010 and is cleared by
   `supplier_payment`. The gap is specifically the **internal** conversion accrued to 2020.
4. **No month-end "outstanding conversion liability" report** exists for 2020, and
   `production_ledger_reconciliation` (`accounting/production_reconciliation.py`) checks WIP nets to
   zero and the FABRIC sub-ledger ties to GL — it does **not** reconcile 2020 against actual
   conversion cost incurred.

---

## 4. Worked numerical example (from the real e2e flow, `test_e2e_grey_to_dyed_sales.py`)

Grey order PO: 100 kg; yarn issued (FIFO) ₹24,000; knitting conversion ₹600.

| Step | Dr | Cr | 2020 balance |
|------|----|----|--------------|
| Yarn issue | 1080 WIP 24,000 | 1060 Yarn 24,000 | 0 |
| Grey valuation (conv) | 1080 WIP 600 | **2020 Exp. Payable 600** | **600 Cr** |
| Grey valuation (to greige) | 1070 Greige 24,600 | 1080 WIP 24,600 | 600 Cr |

Dyeing job: dyeing charge ₹3,000 + chemical ₹1,500 (internal).

| Step | Dr | Cr | 2020 balance |
|------|----|----|--------------|
| Grey issue to dyeing | 1080 WIP 24,600 | 1070 Greige 24,600 | 600 Cr |
| Dyeing charges | 1080 WIP 4,500 | **2020 Exp. Payable 4,500** | **5,100 Cr** |
| To finished fabric | 1085 FG 29,100 | 1080 WIP 29,100 | 5,100 Cr |

**Result:** Finished fabric (1085) = ₹29,100 (includes ₹5,100 conversion). **2020 Expenses Payable =
₹5,100 credit, permanently open.** If the ₹5,100 of knitting+dyeing labour is paid through payroll,
payroll also posts **Dr 6010 Salaries** for that labour → the ₹5,100 is in inventory **and** in P&L.

---

## 5. Partial-clearing and unpaid-accrual scenarios (existing behaviour)

- **Unpaid accrual:** today this is the *only* state 2020 ever reaches — every internal conversion
  accrual stays unpaid/open because there is no clearing posting.
- **Partial clearing:** **not supported** — there is no mechanism to clear part of a 2020 accrual.
- **Full clearing:** **not supported** for 2020. (Only 2010 job-work/GRN payables clear, via
  `supplier_payment`, and that is all-or-part by payment amount against the supplier sub-ledger.)

## 6. Over-/under-accrual (accrued vs actual)

- Conversion accrued to inventory is the **amount entered** by the operator
  (`record_actual_knitting_conversion_cost`, dyeing `record_costs`). There is **no comparison** to the
  actual cost incurred (e.g. payroll, electricity, job-worker invoice). Over-accrual (entered > actual)
  or under-accrual (entered < actual) is **neither detected nor adjusted** by the system today.

## 7. Duplicate-clearing risk

- Since no clearing exists for 2020, there is **no duplicate-clearing** today. **If** a clearing
  mechanism is introduced (CA decision), duplicate clearing (clearing the same accrual twice) becomes
  a real risk and must be prevented by an accrual register with idempotent clearing (see Reconciliation
  Spec).

## 8. Month-end reconciliation (existing)

- `production_ledger_reconciliation()` — WIP nets to zero; FABRIC sub-ledger ties to GL. **Does not**
  cover 2020.
- `stock_ledger_reconciliation()` / `trial_balance()` — stock vs GL, and TB balanced. A permanently
  open 2020 keeps the TB balanced (it is a real credit), so **TB balancing does not surface the
  double-count** — only a dedicated 2020-vs-actual reconciliation would.

## 9. CA approval status

**No CA approval exists in the repository.** `docs/CA_COVER_NOTE.md` is an unsigned request (blank
To/From/Date/sign-off fields); `docs/CFO_FINANCIAL_READINESS_REPORT.md` records CA approval as
**"NOT PROVIDED (package prepared only)"**. Therefore the treatment in the CA Decision Paper is
**proposed, not implemented**, and §2 behaviour is unchanged.

## 10. Clear separation: existing vs proposed

- **Existing (this document, §1–8):** conversion is capitalised into inventory and accrued to 2020
  (internal) / 2010 (job-work); payroll is expensed to 6010–6012; 2020 never clears.
- **Proposed (CA Decision Paper, not implemented):** options for clearing 2020 and avoiding
  double-count — a CA policy decision, deliberately **not** made here.
