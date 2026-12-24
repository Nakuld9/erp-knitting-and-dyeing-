# Stage 19 — CFO Handover

**Branch:** feat/multi-company-production-ready · **Base commit at start:** bb6abac · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.** Tests + docs only; no production code, GL
mapping, policy, migration or posting behaviour changed. **Not a production-readiness claim.**

## 1. What Stage 19 closed

- Dedicated gate-OFF evidence for **year-end close, job-work billing, production overhead** (on
  SQLite **and** PostgreSQL 16.16).
- An **intercompany saga gate-OFF harness** — the Stage 16 **BLOCKED** item is now **PASS**: gate OFF
  in the seller leg fails cleanly with nothing committed; gate OFF in the buyer leg triggers
  **compensation** (seller reversed to net zero); both-enabled completes and is **idempotent**
  (duplicate-prevented); cross-company gate isolation holds; both ledgers reconcile.

## 2. Posting-control posture (evidenced on PostgreSQL)

The A-1 posting gate now has dedicated gate-OFF evidence across **~20 workflows + intercompany +
isolation**, verified on PostgreSQL 16.16, with no committed partial side effects. All real-company
posting gates remain **OFF**; no company enabled.

## 3. Still open (evidence gaps, not failures)

- **NOT RUN (dedicated):** trading returns, quality finishing, GST ITC/utilisation (A-1) — gated by
  the central choke point; reproducible setups in `STAGE19_REMAINING_CONTROL_GAPS.md`.
- **NOT RUN (infrastructure):** true two-physical-database intercompany, multi-node PostgreSQL.

## 4. Unchanged policy blockers (CFO + CA / management)

| Area | Decisions | Status |
|------|-----------|--------|
| H1 conversion cost (2020) | D1–D6 | **PENDING** (`STAGE17_*`) |
| Salary-payment control (2030) | M1–M8 | **PENDING** (`STAGE18_*`) |
| GST statutory policy | G1–G10 | **PENDING** (`STAGE10_GST_CA_DECISION_REGISTER.md`) |
| Opening balances / valuation; CA GL-mapping approval | — | **PENDING** (`C3_*`, CFO reports) |

## 5. Posture statement

Engine-level posting controls are now broadly **evidenced on PostgreSQL** across accounting and
inventory workflows **and** the intercompany saga. **Financial readiness is NOT asserted** — it remains
blocked on the policy decisions in §4. Until those are signed, **no real company's posting gate should
be enabled** and the system must not be represented as statutorily compliant or production-ready.

## 6. Recommended next actions

1. CA / management: return the pending decision registers (D1–D6, M1–M8, G1–G10) with explicit options
   and named accounts.
2. Engineering (evidence-completion, no policy): dedicated tests for trading returns, quality, GST
   ITC/utilisation; a two-database environment for true intercompany; multi-node PG verification.
3. Engineering (post-approval only): implement the approved H1 / salary-payment / GST treatments; then
   a controlled company go-live.

## 7. Safety confirmations

Main untouched (`d1bbde5`); all real-company posting gates OFF; no company enabled; no real accounting
entries; no GL mapping / policy / tax change; no CA decision implemented; protected files untouched; no
deploy.
