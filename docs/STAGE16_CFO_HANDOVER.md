# Stage 16 — CFO Handover

**Branch:** feat/multi-company-production-ready · **Base commit at start:** a6e9d32 · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.**

Summary of the posting-gate control posture for CFO/CA review. No statutory-policy decision is made;
**no production-readiness claim.**

## 1. What is now evidenced (not asserted)

| Control | Evidence | Status |
|---------|----------|--------|
| **A-1 posting gate blocks material workflows when OFF**, no partial side effects | Stage 13 + 15 + **16**: dedicated gate-OFF tests across ~20 workflows, on **SQLite and PostgreSQL 16.16** | **PASS (evidenced)** |
| Newly covered this stage | trading purchase, trading dispatch/COGS, yarn dispatch/COGS, chemical GRN, credit note, debit note, stock-count, stores, fixed asset, isolation | **PASS** |
| Second-connection no-committed-write, concurrency, reversal, snapshot persistence (PG) | Stage 15 | **PASS** |
| Real-company posting gates | no gate row seeded; no company enabled | **OFF (confirmed)** |

## 2. Coverage still open (evidence gaps, not failures)

- **NOT RUN (dedicated):** trading returns, year-end, job-work, overhead, quality, GST ITC/utilisation
  (A-1). All gated by the central choke point.
- **BLOCKED:** intercompany — needs a multi-DB test harness.
- **Multi-node PostgreSQL** (replica/failover) not exercised.
Full list: `STAGE16_REMAINING_CONTROL_GAPS.md`.

## 3. What remains a CONTROL / POLICY decision (unchanged, CFO + CA)

| Item | Owner | Reference |
|------|-------|-----------|
| H1 conversion-cost clearing (2020 never cleared; double-count risk) | CA (D1–D6) | `STAGE11_H1_CA_DECISIONS_REQUIRED.md` — unanswered |
| Salary-payment control (2030 no structured clearing) | CA + management (M1–M8) | `STAGE12_CA_AND_MANAGEMENT_DECISIONS.md` — unanswered |
| GST statutory policy (rates, HSN/SAC, place-of-supply, RCM, ITC, exemptions, e-invoice/e-way, selection, returns) | CA (G1–G10) | `STAGE10_GST_CA_DECISION_REGISTER.md` — unanswered |
| Opening balances & inventory valuation | CA + finance | `C3_*` — outstanding |
| CA approval of GL mappings | CA | not provided |

## 4. Posture statement

- **Engine-level posting controls** are now broadly **evidenced on PostgreSQL** across the material
  accounting and inventory workflows.
- **Financial readiness is NOT asserted.** It remains blocked on the CA/management decisions in §3.
  Until those are signed, **no real company's posting gate should be enabled**, and the system must
  not be represented as statutorily compliant or production-ready.

## 5. Recommended next actions

1. CA: sign H1 (D1–D6), GST (G1–G10), GL-mapping pack; set inventory valuation basis.
2. Management + CA: decide salary-payment control (M1–M8).
3. Finance: execute C3 physical count + opening-balance reconciliation.
4. Engineering (evidence-completion, no policy): dedicated gate-OFF tests for the NOT-RUN workflows; a
   multi-DB harness for intercompany; multi-node PG verification.
5. Engineering (post-approval only): implement H1 clearing + salary-payment workflow per approved
   policy; then a controlled company go-live.

## 6. Safety confirmations

Main untouched (`d1bbde5`); all real-company posting gates OFF; no company enabled; no real accounting
entries; no opening balances/valuations altered; no GL mapping / tax policy changed or invented; no
deploy. Not a production-readiness claim.
