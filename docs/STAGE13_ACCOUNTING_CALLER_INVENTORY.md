# Stage 13 — Accounting Voucher Caller Inventory

**Branch:** feat/multi-company-production-ready · **Base commit:** 393ade4 · **Date:** 2026-12-23
**Method:** static grep of `app/` for `post_voucher(` and `reverse_voucher(` callers.

## 1. Choke-point integrity (critical)

Every accounting entry is written through `posting_engine.post_voucher` / `reverse_voucher`, and both
carry the A-1 gate check. Verified: the **only** `JournalLine(` constructions in `app/` are the model
class definition (`models/accounting.py`) and the two inside `posting_engine` — i.e. **zero direct
journal-line inserts bypass the engine**. Therefore **gating the two engine functions gates every
workflow below**.

## 2. `post_voucher` callers (by workflow)

| Workflow / domain | Service (file:line) | Event |
|-------------------|---------------------|-------|
| Generic journal API | `api/routes/vouchers.py:47` | manual voucher |
| Approved voucher | `services/voucher_approvals.py:85` | approval→post |
| Seed/demo (scaffolding) | `seed/demo.py:165` | opening stock |
| GST adjustments / RCM / ITC | `services/accounting/gst_adjustment.py:62,90,120,149,166` | GST_ADJUSTMENT / RCM |
| GST utilisation | `services/gst_portal/utilisation.py:248` | ITC utilisation |
| Intercompany | `services/accounting/intercompany.py:212,217` | seller/buyer legs |
| Intercompany saga | `services/accounting/intercompany_saga.py:121,137,165` | distributed legs |
| Year-end | `services/accounting/year_end.py:85` | closing |
| Fixed assets | `services/assets.py:80,163,209` | capitalise/dep/disposal |
| Banking | `services/banking.py:42,58,75,86` | receipt / payment / contra / charge |
| Manufacturing (grey) | `services/bom/production.py:235,378` | yarn issue / grey produce |
| Manufacturing (legacy) | `services/manufacturing/knitting.py:57,67` | issue / produce |
| Colour ingest | `services/colorservice/ingest.py:192` | consumption |
| Credit/debit notes | `services/credit_debit_notes.py:80,138,208` | CN / DN |
| Dyeing | `services/dyeing/service.py:164,384` | grey issue / dyed produce |
| Job-work | `services/jobwork.py:175`, `services/jobwork_billing.py:448` | jobwork / billing |
| Opening balances | `services/opening_financial.py:774` | OB |
| COGS / dispatch | `services/order_lifecycle.py:305` | FABRIC_DELIVERY |
| Overhead | `services/overhead.py:155` | overhead absorb |
| Payroll | `services/payroll.py:159` | PAYROLL |
| Procurement (chem GRN) | `services/procurement.py:86` | CHEMICAL_GRN |
| Quality | `services/quality.py:138` | scrap/adjust |
| Sales invoice | `services/sales.py:70` | SALES_INVOICE |
| Stock count | `services/stock_count.py:77,94` | gain/loss |
| Stores | `services/stores.py:78,104` | issue/return |
| Trading dispatch | `services/trading_dispatch.py:379` | trading COGS |
| Trading invoice | `services/trading_invoice.py:374` | trading sales |
| Trading purchase | `services/trading_purchase.py:537` | trading GRN |
| Trading returns | `services/trading_returns.py:250,442` | purchase/sales return |
| Yarn receipt | `services/yarn.py:45` | YARNLOT |
| Yarn sales dispatch | `services/yarn_sales_dispatch.py:414` | yarn COGS |
| Yarn sales invoice | `services/yarn_sales_invoice.py:365` | yarn sales |

## 3. `reverse_voucher` callers

| Workflow | Service (file:line) |
|----------|---------------------|
| Production order cancellation | `services/bom/production.py:481` |
| Trading returns (purchase/sales) | `services/trading_returns.py:285,476` |
| Opening-balance reversal | `services/opening_financial.py:807` |
| Generic reversal API | `api/routes/vouchers.py:104` |

## 4. Consequence

All 30+ posting workflows and all 5 reversal paths funnel through the two gated engine functions, so
**every workflow is gated by construction**. Stage 13 adds representative real-service gate-OFF tests
for a cross-section (see `STAGE13_POSTING_GATE_COVERAGE_MATRIX.md`); the remainder are gated by the
same architecture with dedicated tests still to be added (see `STAGE13_REMAINING_CONTROL_GAPS.md`).
