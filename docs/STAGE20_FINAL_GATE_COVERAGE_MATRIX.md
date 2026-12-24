# Stage 20 — Final Posting-Gate Coverage Matrix (cumulative, updated)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24

Supersedes `STAGE19_FINAL_GATE_COVERAGE_MATRIX.md` for the three items Stage 20 closed. **PASS** =
dedicated real-service gate-OFF test (refusal + no committed side effects), on **SQLite and
PostgreSQL 16.16**. Single posting choke point proven in Stage 13 (only `JournalLine(` constructions
in `app/` are the model class + the two inside `posting_engine`).

## Entry point
| Item | Status |
|------|--------|
| `post_voucher` / `reverse_voucher` gated | **PASS** |
| Single choke point (zero direct journal inserts) | **PASS (architecture)** |

## Workflow coverage
| Workflow | Status | Stage |
|----------|--------|-------|
| Manufacturing (yarn issue), GRN/purchase, sales invoice, GST RCM, payroll | **PASS** | C2 |
| Dyeing completion, COGS/dispatch, receipt/payment, cancellation reversal | **PASS** | 13 |
| Trading purchase/dispatch/COGS, direct yarn dispatch, chemical GRN, credit/debit note, stock-count, stores receipt, fixed-asset | **PASS** | 16 |
| Year-end close, job-work billing, production overhead allocation | **PASS** | 19 |
| Intercompany saga (seller/buyer gate-OFF, compensation, idempotency, isolation, reconciliation) | **PASS** | 19 |
| **Trading returns — purchase** | **PASS** | **20** |
| **Trading returns — sales** | **PASS** | **20** |
| **Quality finishing (costed roll, full grey chain)** | **PASS** | **20** |
| **GST ITC / cross-utilisation** | **PASS** | **20** |

## Isolation
| Item | Status |
|------|--------|
| Blocked workflow in A leaves B untouched | **PASS** (13/15/16/19) |
| Intercompany gate isolation (A enabled ≠ B) | **PASS** (19) |

## Remaining NOT RUN (infrastructure only)
| Item | Status |
|------|--------|
| True two-physical-database intercompany (DB-per-company router) | **NOT RUN** — single-DB env; saga logic + compensation verified (19) |
| Multi-node PostgreSQL (primary + replica / failover) | **NOT RUN** — single-node PG 16; reproducible steps in `STAGE19_POSTGRESQL_VERIFICATION_REPORT.md` |

## Summary

- **Every application posting workflow** now has a dedicated gate-OFF test on SQLite **and**
  PostgreSQL 16.16. The only remaining NOT-RUN items are **infrastructure topologies**, not workflows.
- **No workflow bypasses the gate.** No defect found in Stages 19–20. Not a production-readiness claim.
