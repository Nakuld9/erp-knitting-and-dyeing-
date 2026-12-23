# Stage 12 — Payroll Payment & Reconciliation Test Plan

**Branch:** feat/multi-company-production-ready · **Base commit:** 85e15c5 · **Status:** Test plan
only — **no tests implemented here.** Future tests use isolated test companies + in-memory DB,
explicitly enable the A-1 gate only for the isolated test company, and never enable a real company or
weaken the gate.

Read-only evidence (this stage): `tests/test_payroll.py`, `tests/test_accounting_ops.py`,
`tests/test_banking.py` → **20 passed**, confirming the AS-IS flow in
`STAGE12_PAYROLL_LIABILITY_FLOW_AUDIT.md`.

## 1. Baseline (current behaviour — can be asserted now, read-only)
| # | Test | Expected |
|---|------|----------|
| B1 | run_payroll credits 2030 by net; balanced voucher | 2030 credit == Σ net |
| B2 | run_payroll idempotent per period | 2nd run → already_posted, no 2nd voucher |
| B3 | No service debits 2030 | only generic journal can; documents the gap |
| B4 | Reversing a run debits 2030 back (whole voucher) | 2030 nets to 0 |

## 2. Future payment model (after approval) — maps to the design + decisions

### Payment lifecycle & partial payments  [M1 event, M5 granularity]
| # | Test | Expected |
|---|------|----------|
| P1 | Full batch payment of a run | Dr 2030 / Cr bank; run PAID; 2030 outstanding→0 |
| P2 | Partial payment | run PARTIAL; outstanding = net − paid |
| P3 | Multiple batches fully pay a run | cumulative paid == net; run PAID |
| P4 | Per-employee allocation | each payslip paid_amount/outstanding correct |

### Duplicate / over-payment prevention
| # | Test | Expected |
|---|------|----------|
| D1 | Duplicate batch reference | no-op, no 2nd voucher |
| D2 | Allocation amount > payslip outstanding | rejected, no posting |
| D3 | Paying a run already fully PAID | rejected |
| D4 | Concurrent batches on one run (PG) | row-locked, no over-pay |

### Maker-checker  [M2 authorisation]
| # | Test | Expected |
|---|------|----------|
| K1 | Maker submits, different checker approves → PAID | allowed |
| K2 | Maker == checker | rejected |
| K3 | Pay without approval | rejected |

### Reversal
| # | Test | Expected |
|---|------|----------|
| R1 | Reverse a PAID batch | engine reversal; paid_amount restored; allocations REVERSED |
| R2 | Reuse a reversed reference | rejected |

### Advances & deductions  [M4]
| # | Test | Expected |
|---|------|----------|
| A1 | Advance recovery nets against net pay (per approved policy) | outstanding net-of-advance |
| A2 | Statutory deductions (2031/32/33/50) unaffected by salary payment | separate liabilities intact |

### Isolation, attribution, audit
| # | Test | Expected |
|---|------|----------|
| I1 | Company A payment leaves company B 2030 untouched | isolation |
| I2 | Factory/department attribution (if M3 requires) | correct scoping |
| I3 | Period attribution | payment tied to the run's period |
| I4 | Audit trail | maker/checker/pay/reverse recorded append-only |

### Reconciliation  [spec]
| # | Test | Expected |
|---|------|----------|
| C1 | R-2030-A tie-out (sub-ledger == GL 2030) | is_reconciled true |
| C2 | Unpaid ageing buckets | correct ages/periods |
| C3 | Ad-hoc 2030 journal flagged as exception | appears in exception list |

### A-1 gate (every posting path)
| # | Test | Expected |
|---|------|----------|
| G1 | Salary payment while gate OFF | PostingDisabledError, no side effects |

## 3. Cross-cutting
Full regression green; no existing payroll/banking/accounting test regressed; migrations (for payment
tables) up/down/re-up on SQLite (+ PG where available); `trial_balance` balanced after every op.

## 4. Not executed
No payment test is implemented in Stage 12. This plan is the acceptance contract for the future build.
