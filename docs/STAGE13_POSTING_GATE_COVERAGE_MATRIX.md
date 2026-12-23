# Stage 13 — Posting-Gate Coverage Matrix

**Branch:** feat/multi-company-production-ready · **Base commit:** 393ade4 · **Date:** 2026-12-23

Legend — **Tested (dedicated):** a real-service gate-OFF integration test asserts rejection + no side
effects. **Gated (architecture):** routes through the gated `post_voucher`/`reverse_voucher` choke
point (proven: zero direct journal inserts) but has **no dedicated** gate-OFF test yet. **N/A:** not a
real financial workflow.

## Entry-point gate (direct)

| Item | Status | Evidence |
|------|--------|----------|
| `post_voucher` gated (fail-closed, after idempotency) | **Tested** | `test_posting_gate.py` (A-1) |
| `reverse_voucher` gated | **Tested** | `test_posting_gate.py` (A-1) |
| Missing/unknown company fail-closed | **Tested** | `test_posting_gate.py` |
| Idempotent re-post returns existing when OFF | **Tested** | `test_posting_gate.py` |
| Company isolation (A≠B, independent enable) | **Tested** | `test_posting_gate.py`, `test_multi_gstin.py`, S13 |

## Workflow coverage

| # | Workflow | Service | Status | Test |
|---|----------|---------|--------|------|
| 1 | Manufacturing (yarn issue) | `production.issue_material` | **Tested** | C2 `test_posting_gate_workflows.py` |
| 2 | GRN / purchase (yarn receipt) | `yarn.receive_yarn_lot` | **Tested** | C2 |
| 3 | Sales invoice | `sales.post_sales_invoice` | **Tested** | C2 |
| 4 | GST (RCM self-assessment) | `gst_adjustment.post_rcm` | **Tested** | C2 |
| 5 | Payroll run | `payroll.run_payroll` | **Tested** | C2 |
| 6 | **Dyeing completion** | `dyeing.complete_job` | **Tested** | **S13 `test_posting_gate_coverage.py`** |
| 7 | **COGS / dispatch delivery** | `order_lifecycle.create_delivery` | **Tested** | **S13** |
| 8 | **Customer receipt** | `banking.customer_receipt` | **Tested** | **S13** |
| 9 | **Supplier payment** | `banking.supplier_payment` | **Tested** | **S13** |
| 10 | **Reversal (order cancellation)** | `production.cancel_order` → `reverse_voucher` | **Tested** | **S13** |
| 11 | Trading purchase (GRN) | `trading_purchase` | **Gated (architecture)** | choke point; dedicated test pending |
| 12 | Trading sales invoice | `trading_invoice` | **Gated (architecture)** | choke point; pending |
| 13 | Trading dispatch (COGS) | `trading_dispatch` | **Gated (architecture)** | choke point; pending |
| 14 | Trading returns (purchase/sales) | `trading_returns` (post + reverse) | **Gated (architecture)** | choke point; pending |
| 15 | Direct yarn sales (dispatch) | `yarn_sales_dispatch` | **Gated (architecture)** | choke point; pending |
| 16 | Direct yarn sales (invoice) | `yarn_sales_invoice` | **Gated (architecture)** | choke point; pending |
| 17 | Intercompany | `intercompany`, `intercompany_saga` | **Gated (architecture)** | choke point; pending (multi-DB) |
| 18 | Year-end closing | `year_end` | **Gated (architecture)** | choke point; pending |
| 19 | Fixed assets (capitalise/dep/disposal) | `assets` | **Gated (architecture)** | choke point; pending |
| 20 | Credit / debit notes | `credit_debit_notes` | **Gated (architecture)** | choke point; pending |
| 21 | Job-work / job-work billing | `jobwork`, `jobwork_billing` | **Gated (architecture)** | choke point; pending |
| 22 | Overhead absorption | `overhead` | **Gated (architecture)** | choke point; pending |
| 23 | Stock count gain/loss | `stock_count` | **Gated (architecture)** | choke point; pending |
| 24 | Stores issue/return | `stores` | **Gated (architecture)** | choke point; pending |
| 25 | Quality scrap/adjust | `quality` | **Gated (architecture)** | choke point; pending |
| 26 | GST ITC / adjustments / utilisation | `gst_adjustment`, `gst_portal/utilisation` | **Partially tested** (RCM tested; others gated) | C2 + choke point |
| 27 | Procurement chemical GRN | `procurement.post_grn` | **Gated (architecture)** | choke point; pending |
| 28 | Opening balances (OB) + reversal | `opening_financial` | **Gated (architecture)** | choke point; C3-controlled |
| 29 | Generic manual voucher / approval | `vouchers` API, `voucher_approvals` | **Tested (via direct `post_voucher` test)** | `test_posting_gate.py` |
| 30 | Seed/demo opening | `seed/demo.py` | **N/A** (test scaffolding) | — |

## Summary

- **Dedicated gate-OFF tests:** 10 representative workflows + the two entry points + isolation
  (16 assertions across `test_posting_gate.py`, `test_posting_gate_workflows.py`,
  `test_posting_gate_coverage.py`).
- **Gated by architecture, dedicated test pending:** items 11–28 (excluding tested sub-items) — all
  route through the gated choke point; see `STAGE13_REMAINING_CONTROL_GAPS.md`.
- **No workflow bypasses the gate** (zero direct journal inserts).

Each **Tested** blocked workflow verifies: gate error raised; no voucher; no journal lines; no stock
movement; no inventory valuation / balance change; no partial transaction after rollback; isolation.
