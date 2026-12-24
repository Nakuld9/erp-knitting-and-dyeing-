# Stage 15 — CFO Handover

**Branch:** feat/multi-company-production-ready · **Base commit at start:** 659c406 · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.**

This handover summarises the financial-control and GST posture for CFO/CA review. It makes **no
statutory-policy decision** and **does not claim production readiness**.

## 1. What is now verified (evidence, not assertion)

| Area | Evidence | Status |
|------|----------|--------|
| **A-1 posting gate** blocks all material workflows when OFF, no partial side effects | Stage 13 + Stage 15: tested on **SQLite and PostgreSQL 16.16**, incl. second-connection no-committed-write proof | **PASS (evidenced)** |
| **Real-company posting gates** | No gate row seeded; no company enabled anywhere | **OFF (confirmed)** |
| **Multi-GSTIN** (selection, immutable snapshot, fail-closed validation, GSTIN-wise reporting) across sales invoice, trading sales, yarn sales, GRN, trading GRN, credit/debit notes | Stage 10/14/15 tests on SQLite + PG | **Implemented + tested** |
| **Migrations 0040/0041/0042** up/down/re-up | PostgreSQL + SQLite | **PASS** (a downgrade defect was found and fixed) |
| **Company isolation** | cross-company registration rejected; per-company gate independence | **PASS** |

## 2. What remains a CONTROL / POLICY decision (CFO + CA)

| Item | Owner | Reference |
|------|-------|-----------|
| **H1 conversion-cost clearing** (account 2020 never cleared; double-count risk) | CA (D1–D6) | `docs/STAGE11_H1_CA_DECISIONS_REQUIRED.md` — **unanswered** |
| **Salary-payment control** (account 2030 has no structured clearing; only generic journals) | CA + management (M1–M8) | `docs/STAGE12_CA_AND_MANAGEMENT_DECISIONS.md` — **unanswered** |
| **GST statutory policy** (rates, HSN/SAC, place-of-supply, RCM, ITC, exemptions, e-invoice/e-way, GSTIN-selection policy, returns) | CA (G1–G10) | `docs/STAGE10_GST_CA_DECISION_REGISTER.md` — **unanswered** |
| **Opening balances & inventory valuation** (physical count, valuation basis, cutover) | CA + finance + management | `docs/C3_*` — data/approval outstanding |
| **CA approval of GL mappings** | CA | not provided (`docs/CFO_FINANCIAL_READINESS_REPORT.md`) |

## 3. Material technical gaps still open

- **Trading returns / intercompany / e-invoice** GSTIN linkage — not implemented (deferred, audited).
- **Multi-node PostgreSQL** (replica/failover) — not exercised.
- Full list: `docs/STAGE15_REMAINING_GAPS.md`.

## 4. Posture statement

- The **engine-level controls** (posting gate, idempotency, isolation, fail-closed validation,
  reconciliation) are now **evidenced on PostgreSQL**, closing the Stage 13/14 verification gap.
- **Financial readiness is NOT asserted.** It remains blocked on the CA/management decisions in §2 —
  principally H1 (2020 clearing), salary-payment control (2030), GST statutory policy (G1–G10), CA
  GL-mapping approval, and verified opening balances. Until those are signed, **no real company's
  posting gate should be enabled** and the system must not be represented as statutorily compliant or
  production-ready.

## 5. Recommended next actions

1. **CA:** sign H1 (D1–D6), GST (G1–G10) and the GL-mapping pack; set the inventory valuation basis.
2. **Management + CA:** decide salary-payment control (M1–M8).
3. **Finance:** execute the C3 physical count and opening-balance reconciliation.
4. **Engineering (post-approval only):** implement H1 clearing + salary-payment workflow per approved
   policy; then, and only then, enable a company's posting gate at a controlled go-live.

## 6. Safety confirmations

Main untouched (`d1bbde5`); all real-company posting gates OFF; no real accounting entries; no opening
balances or inventory valuations altered; no statutory tax policy invented; no deploy. Not a
production-readiness claim.
