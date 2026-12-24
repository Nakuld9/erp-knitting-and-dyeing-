# Stage 16 — Remaining Control Gaps

**Branch:** feat/multi-company-production-ready · **Base commit:** a6e9d32 · **Date:** 2026-12-24

Honest record of gate-OFF coverage still outstanding. None are known failures — all route through the
gated `post_voucher`/`reverse_voucher` choke point (proven: zero direct journal inserts); they lack a
**dedicated** gate-OFF test, or cannot be exercised in the current harness.

## 1. Closed in Stage 16

Dedicated gate-OFF tests (SQLite + PostgreSQL 16.16): trading purchase, trading dispatch/COGS, yarn
dispatch/COGS, chemical GRN, credit note, debit note, stock-count, stores, fixed asset, isolation.

## 2. Remaining (NOT RUN — dedicated test deferred)

| Workflow | Service | Why deferred | Priority |
|----------|---------|--------------|----------|
| Trading returns | `trading_returns.approve_purchase_return` / `approve_sales_return` | needs a posted GRN/dispatch + a return doc | Medium |
| Year-end close | `year_end.close_year` | needs a posted fiscal year to close | Medium |
| Job-work | `jobwork.bill`, `jobwork_billing.approve_bill` | job-work custody + billing setup | Low |
| Production overhead | `overhead.allocate_overhead` | overhead pool + production output | Low |
| Quality inventory | `quality.record_finishing` / `record_inspection` | roll genealogy setup | Low |
| GST ITC / utilisation (A-1) | `gst_portal/utilisation.post_cross_adjustment` | has its own **CA-gate** test + routes through `post_voucher`; a dedicated **A-1** gate-OFF test is pending | Medium |

## 3. BLOCKED

| Workflow | Reason |
|----------|--------|
| Intercompany (`intercompany`, `intercompany_saga`) | the saga spans **two company databases**; the single-DB test harness cannot exercise it. Both legs still route through the gated `post_voucher`. A multi-DB test harness is required. |

## 4. NOT IMPLEMENTED

None — all 15 Stage 16 workflows exist in the codebase.

## 5. Architectural assurance (why the NOT-RUN items are low risk)

- **Single choke point, proven:** the only `JournalLine(` constructions in `app/` are the model class
  and the two inside `posting_engine`. No workflow writes journal lines directly.
- The A-1 gate check is unconditional in both engine functions; no API/env/param bypass exists.
- Every NOT-RUN workflow is gated by the *same* code the PASS workflows exercise; the missing tests
  reduce **evidence**, not **coverage**.

## 6. Recommended next steps

1. Add dedicated gate-OFF tests for trading returns, year-end and GST ITC/utilisation (Medium).
2. Backfill job-work, overhead, quality (Low).
3. Stand up a **multi-DB test harness** to exercise intercompany gate-OFF.
4. Multi-node PostgreSQL verification (replica/failover) — not yet exercised.

No code fix is required: Stage 16 found **no defect**.
