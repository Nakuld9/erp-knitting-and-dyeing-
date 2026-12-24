# Stage 19 — Final Posting-Gate Coverage Matrix (cumulative)

**Branch:** feat/multi-company-production-ready · **Base commit:** bb6abac · **Date:** 2026-12-24

Legend — **PASS:** dedicated real-service gate-OFF test (refusal + no committed side effects).
**NOT RUN:** gated by the central choke point (proven) but no dedicated test yet (reason given).
**NOT IMPLEMENTED:** workflow does not exist. All tests run on **SQLite and PostgreSQL 16.16**.

## Entry point

| Item | Status | Source |
|------|--------|--------|
| `post_voucher` / `reverse_voucher` gated | **PASS** | A-1 `test_posting_gate.py` |
| Single choke point (zero direct `JournalLine` inserts) | **PASS (architecture)** | Stage 13 inventory |

## Workflow coverage (all stages)

| Workflow | Status | Test (stage) |
|----------|--------|--------------|
| Manufacturing (yarn issue) | **PASS** | C2 |
| GRN / purchase (yarn receipt) | **PASS** | C2 |
| Sales invoice | **PASS** | C2 |
| GST RCM | **PASS** | C2 |
| Payroll | **PASS** | C2 |
| Dyeing completion | **PASS** | Stage 13 |
| COGS / dispatch delivery | **PASS** | Stage 13 |
| Customer receipt / supplier payment | **PASS** | Stage 13 |
| Order-cancellation reversal | **PASS** | Stage 13 |
| Trading purchase (GRN approval) | **PASS** | Stage 16 |
| Trading dispatch / COGS | **PASS** | Stage 16 |
| Direct yarn dispatch / COGS | **PASS** | Stage 16 |
| Chemical GRN | **PASS** | Stage 16 |
| Credit note / debit note | **PASS** | Stage 16 |
| Stock-count adjustment | **PASS** | Stage 16 |
| Stores receipt | **PASS** | Stage 16 |
| Fixed-asset capitalisation | **PASS** | Stage 16 |
| **Year-end close** | **PASS** | **Stage 19** `test_year_end_close_blocked` |
| **Job-work billing** | **PASS** | **Stage 19** `test_jobwork_billing_blocked` |
| **Production overhead allocation** | **PASS** | **Stage 19** `test_overhead_allocation_blocked` |
| **Intercompany saga** | **PASS** | **Stage 19** harness `test_intercompany_gate_s19.py` (was BLOCKED in Stage 16) |
| Trading returns | **NOT RUN** | gated via choke point + `reverse_voucher`; dedicated test deferred (purchase/sales-return account config + posted GRN/dispatch) — reproducible setup in remaining-gaps |
| Quality finishing | **NOT RUN** | posts a greige→FG transfer only for a **costed** roll; a bare roll posts nothing, so the gate is not reached without the full yarn→grey→roll chain |
| GST ITC / utilisation (A-1) | **NOT RUN (A-1)** | has an existing **CA-gate** test (`UtilisationPostingBlocked`) + routes through `post_voucher`; a dedicated **A-1** gate-OFF test needs the ITC-ledger import setup — deferred |

## Company isolation

| Item | Status | Test |
|------|--------|------|
| Blocked workflow in A leaves B untouched | **PASS** | Stage 13/15/16/**19** |
| Intercompany gate isolation (A enabled ≠ B) | **PASS** | Stage 19 `test_gate_isolation_between_companies` |

## Summary

- **Dedicated gate-OFF PASS:** ~20 workflows + intercompany + isolation, on SQLite **and** PostgreSQL.
- **NOT RUN (gated by architecture, dedicated test deferred):** trading returns, quality finishing,
  GST ITC/utilisation (A-1).
- **BLOCKED → now PASS:** intercompany (Stage 19 harness).
- **No workflow bypasses the gate** (single choke point; zero direct journal inserts).
