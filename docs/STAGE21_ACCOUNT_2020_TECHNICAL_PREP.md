# Stage 21 — Account 2020 Technical Preparation (read-only)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
**Scope:** read-only analysis, reconciliation specifications, test cases and a finance data template
for **account 2020 "Expenses Payable"** (conversion-cost accrual). **No GL mapping, journal logic,
account treatment or posting behaviour changed.** Implementation is blocked on CA decisions **D1–D6**
(`STAGE21_D1_D6_DECISION_REGISTER.md`). Builds on Stage 17 (which this does not supersede).

---

## 1. Read-only 2020 ledger & source-voucher analysis

**Account:** `2020` "Expenses Payable" — liability (`app/seed/chart_of_accounts.py:56`, parent 2000).

### 1.1 Where 2020 is credited (the only movements today)

| Event | Role mapping | Source service | Attribution carried on the voucher |
|-------|--------------|----------------|-------------------------------------|
| `GREY_PRODUCTION` | `conversion_payable: 2020` | `bom/production.py` (BOM grey production: recorded knitting conversion capitalised to WIP, accrued to 2020) | company, source_module, source_id = production order; cost-centre = machine work-centre on the WIP legs |
| `DYEING_PRODUCTION` | `expense_payable: 2020` (`jobwork_payable: 2010`) | `dyeing/service.py` (internal/chemical/finishing/testing/other/reprocess charges accrued to 2020; **outside** job-work to 2010) | company, source_module, source_id = dyeing job |

Both are **credits** (accruals): conversion is **capitalised into inventory** (WIP→greige/FG), not
expensed to P&L, and the contra is 2020.

### 1.2 Where 2020 is debited / cleared

**Nowhere.** A repository-wide search finds **no event, service or clearing path that debits 2020**
(no `CONVERSION_CLEAR` / absorb-to-P&L / payment linkage). `production_reconciliation.py` reads 2020
(`EXP_PAYABLE = "2020"`) for reconciliation only — it posts nothing.

> **Consequence:** 2020 is **accrue-only**. Its balance grows monotonically with every grey/dyeing
> production posting and is never reduced by a settlement, reclass or absorption. This is the central
> control gap and the reason D1–D6 exist.

### 1.3 Historical balance reconstruction (read-only method)

```sql
-- 2020 running balance by source, company-scoped (illustrative; psql)
SELECT v.company_id, v.source_module, v.voucher_type,
       date_trunc('month', v.voucher_date) AS period,
       SUM(jl.credit - jl.debit) AS accrued_2020
FROM journal_lines jl
JOIN vouchers v        ON v.id = jl.voucher_id
JOIN chart_of_accounts a ON a.id = jl.account_id
WHERE a.code = '2020' AND v.company_id = :cid
GROUP BY 1,2,3,4 ORDER BY period;
```

Attribution available from the posted vouchers: **company, source_module (bom/dyeing), source_id
(production order / dyeing job), period, machine cost-centre (on WIP legs)**. **Not** available:
factory (payroll/conversion has no factory_id today), payroll linkage, payment/settlement reference.

---

## 2. Unmatched historical accruals

Because nothing clears 2020, **every credit is "unmatched"** in the settlement sense. The register to
build (read-only) classifies each accrual:

| Class | Definition | Source |
|-------|------------|--------|
| U1 | Conversion accrued, inventory received, **no settlement** (all of them today) | GREY/DYEING credits |
| U2 | Accrual whose source production order/dyeing job was later cancelled/reversed | cross-check `reverse_voucher` refs |
| U3 | Accrual with no identifiable source_id (manual journal to 2020, if any) | vouchers with 2020 and `source_module IS NULL` |
| U4 | Duplicate accrual (same source_id posted twice) | group by `(source_module, source_id)` having >1 |

**Spec:** produce an `account_2020_unmatched_register` report (company, period, source, amount, class,
notes). Read-only — it selects, never posts. Exceptions (U2/U3/U4) are flagged for finance, not
auto-corrected (correction requires D1/D2/D4).

---

## 3. Reconciliation specifications

### 3.1 Dimension reconciliation (read-only report specs)

| Spec | Reconcile | Key | Source today | Gap |
|------|-----------|-----|--------------|-----|
| R21-1 | **Company** 2020 GL vs sum of accruals | company_id | ✅ voucher.company_id | none |
| R21-2 | **Production order** ↔ accrual | source_id (bom) | ✅ source_id on GREY_PRODUCTION | none |
| R21-3 | **Knitting batch** ↔ accrual | KnittingProduction / order link | ⚠️ via production order; batch not directly on the 2020 voucher | needs batch→order join |
| R21-4 | **Dyeing job** ↔ accrual | source_id (dyeing) | ✅ source_id on DYEING_PRODUCTION | none |
| R21-5 | **Factory** ↔ accrual | factory_id | ❌ **no factory_id on conversion/payroll today** | **D3 / design** |
| R21-6 | **Machine / work-centre** ↔ accrual | cost_centre_id | ✅ on WIP legs | none |

### 3.2 Payroll & conversion-cost linkage specification

- **Today:** `record_actual_knitting_conversion_cost(order_id, amount)` sets
  `ProductionOrder.actual_knitting_conversion_cost`; the amount is a **manually recorded** figure
  accrued to 2020 at grey production. **Payroll (6010/2030) and 2020 are not linked** — conversion is
  not derived from payroll cost.
- **Linkage spec (design-only, pending D5):** to settle 2020 against real labour cost, a mapping would
  relate a period's payroll labour (by cost-centre/factory) to the conversion accrued, then clear 2020
  against the chosen contra (D2) at the chosen granularity (D5). **Not implemented**; depends on D1,
  D2, D4, D5 and the Stage 22 factory decision (M3).

---

## 4. Test cases (specifications — to implement after approval)

| ID | Case | Asserts | Depends on |
|----|------|---------|-----------|
| T21-1 | Accrual integrity | every GREY/DYEING credit to 2020 is balanced + attributed | — (verifiable now, read-only) |
| T21-2 | **Partial clearing** | clearing N% of an accrual reduces 2020 by exactly N%, residual retained | D1,D2,D5 |
| T21-3 | **Duplicate-clearing prevention** | re-running a clearing for the same (source_id/period) is idempotent — no double debit | D6 |
| T21-4 | **Reversal/correction** | reversing a cleared accrual restores 2020 and nets to zero | D2,D4,D6 |
| T21-5 | **Month-end** | period-end 2020 close = opening + accruals − clearings; variance posted to the D4 variance account only | D1,D4,D5 |
| T21-6 | A-1 gate | every clearing/variance posting is refused when the company gate is OFF | — (same choke point) |
| T21-7 | Isolation | clearing in company A never touches company B's 2020 | — |

All T21-2…T21-5 are **blocked**: they cannot be written as real tests until the clearing/variance
treatment exists, which requires the decisions named.

---

## 5. Finance data-collection template

See `STAGE21_ACCOUNT_2020_DATA_TEMPLATE.csv`. Finance completes one row per open accrual / per
settlement intent so the (future, approved) clearing engine has authoritative inputs. **Collecting
the data changes no accounting.**

---

## 6. Unresolved CA decisions

**D1–D6 — all PENDING.** See `STAGE21_D1_D6_DECISION_REGISTER.md`. No clearing, variance, reclass or
settlement may be built until at least **D1** (capitalise vs expense) and **D2** (clearing account)
are approved in writing.

## 7. Safety

Read-only. No GL mapping, journal logic, account treatment or posting behaviour changed; no posting
executed; A-1 gates OFF; main untouched. Not a production-readiness claim.
