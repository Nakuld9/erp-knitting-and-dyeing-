# Stage 13 — Remaining Control Gaps (Posting Gate Coverage)

**Branch:** feat/multi-company-production-ready · **Base commit:** 393ade4 · **Date:** 2026-12-23

This records what is **not yet dedicated-tested** for the A-1 gate, honestly, so the coverage claim is
not overstated. None of these are known failures — they are **gated by the choke-point architecture**
(all route through the gated `post_voucher`/`reverse_voucher`; zero direct journal inserts) but lack a
**dedicated gate-OFF integration test**.

## 1. Workflows gated by architecture, dedicated test pending

| Workflow | Service | Why deferred | Priority |
|----------|---------|--------------|----------|
| Trading purchase (GRN) | `trading_purchase` | needs trading-item + PO/GRN setup | High |
| Trading sales invoice | `trading_invoice` | trading masters + invoice setup | High |
| Trading dispatch (COGS) | `trading_dispatch` | trading stock + dispatch approval | High |
| Trading returns (post + reverse) | `trading_returns` | return against a posted trading doc | Medium |
| Direct yarn sales (dispatch/invoice) | `yarn_sales_dispatch`, `yarn_sales_invoice` | yarn-sales SO/dispatch setup | High |
| Intercompany | `intercompany`, `intercompany_saga` | **multi-DB / two companies**; saga spans DBs | Medium |
| Year-end closing | `year_end` | needs a full FY of postings to close | Medium |
| Fixed assets (capitalise/dep/disposal) | `assets` | asset master + schedule setup | Low |
| Credit / debit notes | `credit_debit_notes` | note against a posted invoice | Medium |
| Job-work / billing | `jobwork`, `jobwork_billing` | job-work custody setup | Low |
| Overhead absorption | `overhead` | overhead pool setup | Low |
| Stock count gain/loss | `stock_count` | count sheet setup | Low |
| Stores issue/return | `stores` | stores master setup | Low |
| Quality scrap/adjust | `quality` | quality event setup | Low |
| GST ITC / adjustments / utilisation | `gst_adjustment` (non-RCM), `gst_portal/utilisation` | ITC ledger setup (RCM **is** tested) | Medium |
| Procurement chemical GRN | `procurement.post_grn` | chemical PO/GRN setup | Medium |

## 2. Opening balances (special)

`opening_financial` posts the OB voucher through the gate too — so **opening balances are also blocked
when the gate is OFF**, which is the intended control (no opening posting until enabled at go-live
under C3). This is correct behaviour, not a gap; a dedicated test would assert it.

## 3. Non-workflow items (N/A)

- Generic manual voucher (`vouchers` API) and approval post (`voucher_approvals`) are the **generic**
  path and are covered by the **direct** `post_voucher` gate test.
- Seed/demo opening posting is test scaffolding.

## 4. PostgreSQL

The gate tests ran on **SQLite only**; PG concurrency/rollback verification is planned, not executed
(`STAGE13_POSTGRESQL_VERIFICATION_PLAN.md`). This is the single most material verification gap for a
production claim.

## 5. Architectural assurance (why these are low risk)

- **Single choke point, proven:** the only `JournalLine(` constructions in `app/` are the class
  definition and the two inside `posting_engine`. No workflow writes journal lines directly.
- The gate check is unconditional in both engine functions and cannot be bypassed by API, env var or
  request parameter (A-1).
- Therefore each untested workflow is gated by the *same* code the tested workflows exercise; the
  missing tests reduce **evidence**, not **coverage** of the control.

## 6. Recommended next steps (not done here)

1. Add dedicated gate-OFF tests for the **High** priority trading + yarn-sales workflows (reuse their
   existing fixtures).
2. Execute the PG verification plan (PG1–PG5) on a real cluster.
3. Add intercompany gate-OFF test using the two-DB harness.
4. Backfill the remaining Medium/Low workflows opportunistically.

No code fix is required: Stage 13 found **no defect** — every tested workflow is correctly gated with
no side effects. These are coverage/evidence gaps only.
