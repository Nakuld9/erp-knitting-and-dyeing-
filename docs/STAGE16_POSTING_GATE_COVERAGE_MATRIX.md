# Stage 16 — Posting-Gate Coverage Matrix

**Branch:** feat/multi-company-production-ready · **Base commit:** a6e9d32 · **Date:** 2026-12-24

Legend — **PASS:** dedicated real-service gate-OFF test asserts refusal + no committed side effects.
**NOT RUN:** gated by the central choke point (proven) but no dedicated gate-OFF test yet. **BLOCKED:**
cannot be exercised in the current single-DB test harness. **NOT IMPLEMENTED:** workflow does not
exist. Each **PASS** verifies: `PostingDisabledError`; no voucher; no journal lines; no stock movement
/ valuation change; no partial commit after rollback; company isolation.

## Entry-point gate (unchanged, carried forward)

| Item | Status | Source |
|------|--------|--------|
| `post_voucher` / `reverse_voucher` gated (fail-closed) | **PASS** | A-1 `test_posting_gate.py` |
| Single choke point — zero direct `JournalLine` inserts elsewhere | **PASS (architecture)** | Stage 13 inventory |

## Stage 16 required workflows

| # | Workflow | Service entry | Status | Test / note |
|---|----------|---------------|--------|-------------|
| 1 | **Trading purchase** (GRN approval) | `trading_purchase.approve_trading_grn` | **PASS** | S16 `test_trading_purchase_grn_approval_blocked` |
| 2 | **Trading sales & dispatch** | `trading_dispatch.approve_trading_dispatch` (COGS); `trading_invoice.create/post` | **PASS** | S16 `test_trading_dispatch_cogs_approval_blocked`; sales invoice at create covered Stage 14/15 |
| 3 | **Trading returns** | `trading_returns.approve_purchase_return` / `approve_sales_return` | **NOT RUN** | gated via choke point (posts + `reverse_voucher`); dedicated test deferred (needs a posted GRN/dispatch + return) |
| 4 | **Direct yarn sales** | `yarn_sales_dispatch.approve_yarn_dispatch` (COGS); yarn invoice | **PASS** | S16 `test_yarn_dispatch_cogs_approval_blocked`; yarn invoice create Stage 15 |
| 5 | **Intercompany** | `intercompany.post_intercompany_charge`, `intercompany_saga` | **BLOCKED** | saga spans two company databases; the single-DB test harness cannot exercise it. Gated by the choke point (both legs route through `post_voucher`). |
| 6 | **Year-end** | `year_end.close_year` | **NOT RUN** | gated via choke point; dedicated test deferred (needs a posted fiscal year to close) |
| 7 | **Fixed asset** | `assets.capitalize_asset` (+ depreciation/disposal) | **PASS** | S16 `test_fixed_asset_capitalize_blocked` |
| 8 | **Credit notes & debit notes** | `credit_debit_notes.post_sales_credit_note` / `post_purchase_debit_note` | **PASS** | S16 `test_credit_note_posting_blocked`, `test_debit_note_posting_blocked` |
| 9 | **Job-work** | `jobwork.bill`, `jobwork_billing.approve_bill` | **NOT RUN** | gated via choke point; dedicated test deferred (job-work custody setup) |
| 10 | **Production overhead** | `overhead.allocate_overhead` | **NOT RUN** | gated via choke point; dedicated test deferred (pool + production output) |
| 11 | **Stock-count adjustments** | `stock_count.post_stock_count` | **PASS** | S16 `test_stock_count_adjustment_blocked` |
| 12 | **Stores transactions** | `stores.receive` / `issue` | **PASS** | S16 `test_stores_receive_blocked` |
| 13 | **Quality inventory adjustments** | `quality.record_finishing` / `record_inspection` | **NOT RUN** | gated via choke point; dedicated test deferred (roll genealogy setup) |
| 14 | **GST ITC & utilisation** | `gst_portal/utilisation.post_cross_adjustment` | **NOT RUN (A-1)** | has an existing **CA-gate** test (`test_utilisation_posting_gate`, `UtilisationPostingBlocked`) and routes through `post_voucher` (A-1); a dedicated **A-1** gate-OFF test is deferred |
| 15 | **Chemical GRN** | `procurement.post_chemical_grn` | **PASS** | S16 `test_chemical_grn_posting_blocked` |

## Company isolation

| Item | Status | Test |
|------|--------|------|
| Blocked workflow in company A leaves company B untouched | **PASS** | S16 `test_isolation_company_b_unaffected` (+ Stage 13/15 isolation) |

## Summary

- **Dedicated gate-OFF PASS this stage:** trading purchase, trading dispatch/COGS, yarn dispatch/COGS,
  fixed asset, credit note, debit note, stock-count, stores, chemical GRN, isolation (**10 tests**),
  **run on SQLite and PostgreSQL 16.16**.
- **NOT RUN (dedicated), gated by architecture:** trading returns, year-end, job-work, overhead,
  quality, GST ITC/utilisation (A-1).
- **BLOCKED:** intercompany (multi-DB harness).
- **NOT IMPLEMENTED:** none of the 15 — all exist.
- **No workflow bypasses the gate** (single choke point; zero direct journal inserts).
