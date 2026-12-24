# Stage 19 — Remaining Control Gaps

**Branch:** feat/multi-company-production-ready · **Base commit:** bb6abac · **Date:** 2026-12-24

## 1. Closed in Stage 19

Dedicated gate-OFF tests (SQLite + PostgreSQL 16.16): **year-end close, job-work billing, production
overhead allocation**, and the **intercompany saga harness** (seller/buyer gate-OFF, compensation,
idempotency, duplicate prevention, cross-company isolation, both-ledger reconciliation) — which was
**BLOCKED** in Stage 16.

## 2. Remaining (NOT RUN — dedicated test deferred)

| Workflow | Why deferred | Reproducible setup |
|----------|--------------|--------------------|
| **Trading returns** (`approve_purchase_return` / `approve_sales_return`) | needs purchase/sales-return account mappings + a posted GRN/dispatch to return against | reuse `tests/test_trading_returns.py` `_configure_pret_accounts`/`_configure_sret_accounts` + `_approved_grn`/dispatch; then enable→build posted GRN+return→commit→disable→`approve_*_return`→assert `PostingDisabledError` + snapshot unchanged |
| **Quality finishing** (`quality.record_finishing`) | posts a greige→FG transfer **only for a costed roll**; a bare roll posts nothing, so the gate is not reached | build the full `yarn receive → issue → complete → value_grey` chain so the roll carries cost, then enable→…→commit→disable→`record_finishing`→assert refusal |
| **GST ITC / utilisation** (`post_cross_adjustment`) | needs the ITC-ledger import (GSTR data) + an approved cross-adjustment policy | reuse `tests/test_gst_itc.py` `gstco` + `propose_cross_adjustment` + `approve_cross_adjustment`; then enable→propose/approve→commit→disable→`post_cross_adjustment(authorize=True)`→assert refusal. (It already has a **CA-gate** test `UtilisationPostingBlocked` and routes through the gated `post_voucher`.) |

## 3. Distributed / infrastructure (NOT RUN)

| Item | Status |
|------|--------|
| True two-physical-database intercompany (DB-per-company router) | **NOT RUN** — single-DB test environment; harness uses one control DB (logic verified, compensation verified) |
| Multi-node PostgreSQL (primary + replica / failover) | **NOT RUN** — single-node PG 16; reproducible instructions in the PG report |

## 4. Architectural assurance (why the NOT-RUN items are low risk)

- **Single choke point, proven:** the only `JournalLine(` constructions in `app/` are the model class
  and the two inside `posting_engine`. No workflow writes journal lines directly.
- The A-1 gate is unconditional in both engine functions; no API/env/param bypass exists.
- Every NOT-RUN workflow is gated by the *same* code the PASS workflows exercise; the gaps reduce
  **evidence**, not **coverage**.

## 5. Recommended next steps

1. Add dedicated gate-OFF tests for trading returns, quality finishing, GST ITC/utilisation (setups above).
2. Stand up a two-database environment for a true DB-per-company intercompany run.
3. Multi-node PostgreSQL verification (replica/failover).

No code fix is required: Stage 19 found **no defect**.

## 6. Policy decisions still pending (unchanged, out of scope here)

CA/management decisions **D1–D6 (H1 conversion cost)**, **M1–M8 (salary payment)**, **G1–G10 (GST
statutory)** remain **PENDING**. Stage 19 implemented none of them.
