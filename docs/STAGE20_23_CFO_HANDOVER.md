# Stages 20–23 — Consolidated CFO Handover

**Branch:** feat/multi-company-production-ready · **Base commit at start:** 95abd0d · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.** Stage 20 = tests only; Stages 21–23 =
read-only analysis, specifications, data templates and decision registers. **No production accounting
logic, GL mapping, policy, migration or posting behaviour changed; no company enabled; all real-company
posting gates remain OFF; no CA decision (D1–D6 / M1–M8 / G1–G10) assumed or implemented.** Not a
production-readiness claim.

## Stage 20 — posting-gate coverage completed

Dedicated gate-OFF tests (real service entry points, SQLite **and** PostgreSQL 16.16) now cover the
three Stage 19 NOT-RUN workflows: **trading returns (purchase + sales), quality finishing on a genuinely
costed roll, and GST ITC cross-utilisation.** Each asserts `PostingDisabledError` + no voucher / journal
/ stock / valuation change + no partial commit. **Every application posting workflow now has gate-OFF
evidence**; the only remaining NOT-RUN items are **infrastructure topologies** (true two-database
intercompany, multi-node PostgreSQL), not workflows. No defect found; no code fix.

- Report: `STAGE20_GATE_OFF_TEST_REPORT.md` · Matrix: `STAGE20_FINAL_GATE_COVERAGE_MATRIX.md`

## Stage 21 — Account 2020 (Expenses Payable / conversion) technical prep

Read-only: 2020 is **accrue-only** (credited by GREY_PRODUCTION + DYEING_PRODUCTION; **nothing debits/
clears it**), so every historical accrual is unmatched in the settlement sense. Delivered the ledger/
source-voucher analysis, unmatched-accrual classification (U1–U4), dimension reconciliation specs
(company/order/batch/dyeing-job/factory/machine), payroll↔conversion linkage spec, partial-clearing/
duplicate/reversal/month-end **test specifications**, and a finance data template. **Blocked on D1–D6.**

- `STAGE21_ACCOUNT_2020_TECHNICAL_PREP.md` · `STAGE21_D1_D6_DECISION_REGISTER.md` · `STAGE21_ACCOUNT_2020_DATA_TEMPLATE.csv`

## Stage 22 — Account 2030 (Salary Payable) technical prep

Read-only: 2030 is **accrue-only** through structured code (credited by `run_payroll`; **no structured
salary-payment path** — only generic journals). Delivered historical balance analysis, employee-wise +
payroll-period reconciliation specs, an on-paper **salary-payment batch + allocation data model**,
partial/duplicate/overpayment/failed/reversal/ageing **requirement definitions**, and a payroll/bank
reconciliation template. **Blocked on M1–M8.** Payroll GL mappings unchanged.

- `STAGE22_ACCOUNT_2030_TECHNICAL_PREP.md` · `STAGE22_M1_M8_DECISION_REGISTER.md` · `STAGE22_ACCOUNT_2030_BANK_RECON_TEMPLATE.csv`

## Stage 23 — GST technical prep

Read-only audit + gap matrix: **GAP-1** trading-returns GSTIN snapshot, **GAP-2** intercompany GSTIN +
POS, **GAP-3** e-invoice/IRN, **GAP-4** e-way bill, **GAP-5** GSTIN-wise filing, **GAP-6** HSN/SAC + rate
masters, **GAP-7** RCM/ITC auto-determination. Delivered HSN/SAC + GST-rate data templates and ITC/RCM/
purchase-register/sales-register/GSTIN reconciliation **test plans**. No tax rate, classification, RCM,
ITC eligibility or GSTIN-selection policy invented. **Blocked on G1–G10.**

- `STAGE23_GST_TECHNICAL_PREP.md` · `STAGE23_G1_G10_DECISION_REGISTER.md` · `STAGE23_HSN_SAC_TEMPLATE.csv` · `STAGE23_GST_RATE_TEMPLATE.csv`

## Exact remaining CA / management dependencies

| Area | Decisions | Owner | Status |
|------|-----------|-------|--------|
| Conversion cost (2020) | **D1–D6** | CA (+ finance/mgmt for D3/D5/D6) | **ALL PENDING** |
| Salary payment (2030) | **M1–M8** | CA + management | **ALL PENDING** |
| GST policy | **G1–G10** | CA | **ALL PENDING** |

Until these are supplied in writing, Stages 21–23 remain read-only; no clearing engine, salary-payment
engine, or GST classification/filing will be built, and no real company's posting gate will be enabled.

## Full regression (SQLite, with Stage 20)

**1,213 collected · 1,118 passed · 0 failed · 0 errors · 95 skipped** (868s). Stage 20 tests additive; no existing test regressed.

## Safety confirmations

Main untouched (`d1bbde5`); all real-company posting gates OFF; no company enabled; no real accounting
entries or tax postings; no GL mapping / policy change; no production accounting logic or migration
changed in Stages 21–23; no CA decision assumed or invented; protected files untouched; no deploy.
