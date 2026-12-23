# CFO Financial Readiness Report

**Role:** Virtual CFO / Financial Controller review (independent; **not** a licensed CA sign-off).
**Repo/branch:** Nakuld9/erp-knitting-and-dyeing- · feat/multi-company-production-ready
**HEAD:** ba20303 (code identical to the Stage 8/9 green run — only docs changed since `6fc9c87`) ·
**Migration head:** 0039 · **Date:** 2026-12-23

This is an assessment only. No application code, accounting policy, mapping, posting, or balance was
changed. Findings are verified against the implementation and tests, not only the documentation.

---

## 1. Executive CFO assessment

The ERP has a **genuinely strong financial core**: real double-entry posting, FIFO inventory with
negative-stock prevention, **drift-free sub-ledger == GL reconciliation at every production handoff**,
standard-vs-actual cost separation with BOM-snapshot retention, idempotent posting with controlled
reversal, company/factory isolation, and a broad set of financial statements and registers. The
manufacturing costing chain is honest (actual FIFO material + independently-entered actual
conversion; losses/rejection/reprocess tracked; no double counting within the stage chain).

It is **not yet financially production-ready**, for three reasons that are about **controls and
approvals**, not missing arithmetic:

1. **No CA approval exists.** The GL-mapping pack is prepared but unapproved. Real posting must stay
   off until signed.
2. **Posting is only *partially* fail-closed.** Trading and direct-yarn-sale events refuse to post
   without CA-configured accounts (good). But **manufacturing, GRN, sales invoice, payroll, GST,
   receipts/payments all post on developer-chosen DEFAULT mappings** the CA has not approved. There
   is no single "posting disabled until approved" control over the whole system.
3. **A conversion-cost accrual (Expenses Payable 2020) has no automated clearing.** If internal
   labour/overhead is both capitalised into inventory (via 2020) and expensed via payroll, conversion
   can be **double-counted** unless a clearing/absorption entry and monthly reconciliation are
   defined. This needs a CA-approved treatment.

**Overall financial readiness: CONDITIONAL — not ready for live accounting.** Ready for controlled,
non-posting UAT and for CA review. Live posting requires CA sign-off + the two control fixes above.

## 2. Critical risks (headline)

| # | Risk | Severity | Blocks |
|---|---|---|---|
| C1 | No CA approval of any GL mapping or valuation | CRITICAL | Live posting, production |
| C2 | Manufacturing/standard/GST/payroll posting is **not** fail-closed — posts on unapproved default accounts | CRITICAL (control gap) | Live posting |
| C3 | Opening balances/valuations are illustrative seed data, not real/validated | CRITICAL | Cutover, financial validation |
| H1 | Conversion→Expenses-Payable (2020) accrual has no automated clearing vs actual labour → possible double count / overstated liability | HIGH (→CRITICAL if posting enabled) | Correct P&L/BS |
| H2 | GST rate/applicability/RCM-scope/ITC-eligibility are tax policy, not software; e-filing is manual (GSP disabled) | HIGH | Statutory compliance |
| H3 | Audit trail is tamper-**evidence**, not tamper-proof | HIGH | Companies Act review |
| H4 | Employee UAT not performed (developer-executed only) | HIGH | Operational acceptance |

Full findings with evidence, impact and remediation: `CFO_GL_AND_ACCOUNTING_AUDIT.md`,
`CFO_MANUFACTURING_COST_AUDIT.md`.

## 3. Accounting architecture assessment — CONDITIONAL

**Strong:** double-entry posting engine (`posting_engine`), configurable per-company mappings
(`accounting_posting_rules`) with semantic slots, idempotency on `posting_reference`, controlled
reversal, trial balance balanced, consolidation across company databases, intercompany saga with
approved control-account mapping. Chart of accounts is comprehensive and correctly classified
(assets/liabilities/equity/income/expense) with manufacturing, trading, GST, AR/AP, bank, capital
accounts.

**Gaps (CFO):** (C2) no global posting-enabled gate; manufacturing defaults are developer-set, not
CA-approved. (H1) conversion-accrual clearing undefined. (L) `PURCHASE_DEBIT_NOTE` default relieves
Chemical Inventory (1100) — confirm per-inventory; single manufactured COGS (5150) — product-line
split is a reporting option. See the GL audit doc.

## 4. Manufacturing costing assessment — CONDITIONAL

**Verified correct** (tests + code): actual FIFO yarn; independent actual knitting/dyeing conversion;
grey/dyed valued at actual (not standard); **BOM standard snapshot immutable, order keeps its version
after a revision, absent actual flagged not defaulted** (`test_stage8_9_acceptance.py`); all 7
finishing processes; loss/rejection/reprocess reconcile; **no double counting across stages** (WIP
cleared at each handoff; e2e asserts COGS = total dyed cost). The **two dyeing workflows**
(dispensing batch/bath vs cost-focused `DyeingJob`) coexist by design; **no third engine**; DyeingJob
does **not** auto-consume chemicals.

**Gap (CFO):** H1 conversion-accrual clearing/absorption treatment. Detail:
`CFO_MANUFACTURING_COST_AUDIT.md`.

## 5. Inventory valuation assessment — PASS (with opening caveat)

FIFO per layer; **negative stock prevented** (`InsufficientStockError`); sub-ledger == GL reconciled
(`stock_ledger_reconciliation`); warehouse/factory/company-scoped; roll-level genealogy
(append-only); vendor custody tracked GL-neutral (no double count); trading fabric aggregate (no roll
identity). **Caveat:** opening stock values are seed/illustrative — real opening valuation is CA/
management (C3). Verdict **PASS** for the engine; opening values pending.

## 6. GST assessment — CONDITIONAL

**Mechanics complete:** input/output CGST/SGST/IGST with intra/inter-state split from tax code +
counterparty state; **RCM self-assessment** (`gst_adjustment.post_rcm`); **ITC reversal/reclaim**;
GSTR-2A/2B import + purchase-register reconciliation; sales/purchase registers; credit/debit notes;
e-invoice + e-way-bill foundations. **Not statutory compliance:** GST *rates*, RCM *applicability*,
ITC *eligibility*, and place-of-supply are tax-policy (CA/GST practitioner); live GSP e-filing is
**disabled** (filing is manual). Must not be represented as filed/compliant. Detail in the GL audit.

## 7. Financial reporting assessment — CONDITIONAL

**Present and tested:** trial balance, **P&L, balance sheet, cash flow** (`financial_statements.py`),
general-ledger/party statements, **debtor & creditor ageing** (`exports/builders._ageing`),
customer/supplier statements + outstanding, GST sales/purchase registers + ITC register, stock &
WIP valuation, manufacturing cost (`cost_per_kg_summary`), **profitability** (order/customer/machine/
shade) and **company-wise consolidation**, trading registers (12), purchase/sales registers,
Excel/PDF exports.

**Gaps (CFO):** (M) cash-flow method/format (direct vs indirect) needs CA confirmation for statutory
presentation; **no consolidated standard-vs-actual variance dashboard** across stages (variance is
per bath/order today) — a management-reporting enhancement; factory-wise P&L is partial
(`production_by_factory` + factory-scoped costing, not a full factory P&L). None block UAT.

## 8. Readiness verdict (summary — full verdict §9 of this pack)

| Area | Verdict |
|---|---|
| Financial architecture | **CONDITIONAL** |
| Manufacturing costing | **CONDITIONAL** (H1) |
| Inventory valuation | **PASS** (opening values pending) |
| Accounting controls | **CONDITIONAL** (C2, H1) |
| GST readiness | **CONDITIONAL** (tax policy + manual filing) |
| Financial reporting | **CONDITIONAL** (variance dashboard, cash-flow format) |
| CA approval | **NOT PROVIDED** (package prepared only) |
| Employee UAT | **NOT PROVIDED** (developer-executed only) |
| **Production financial readiness** | **NOT READY** |

## 9. Evidence

- **Files inspected:** `posting_rules.py`, `posting_engine.py`, `financial_statements.py`,
  `trial_balance.py`, `statements.py`, `stock_reconciliation.py`, `production_reconciliation.py`,
  `gst.py`, `gst_adjustment.py`, `consolidation.py`, `bom/production.py`, `bom/service.py`,
  `dyeing/service.py`, `dyeing_cost.py` (model), `quality.py`, `inventory/service.py`,
  `chart_of_accounts.py`, and the docs listed in the brief.
- **Tests executed (fresh, isolated SQLite):** finance subset **98 passed / 2 skipped**
  (e2e grey→dyed→sale, Stage 8/9 acceptance, costing, costing-by-factory, financial statements,
  final accounts, accounting invariants, GST, GST-ITC, job-work billing hardening, consolidation).
  Full regression at this code state: **1,132 collected / 1,041 passed / 0 failed / 0 errors /
  91 skipped** (Stage 8/9 run; code unchanged since).
- **No changes made** to code, mappings, data or balances in this review.
