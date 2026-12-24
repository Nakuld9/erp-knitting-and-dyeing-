# Stage 17 — Conversion-Cost Implementation Design (SPEC, not implemented)

**Branch:** feat/multi-company-production-ready · **Base commit:** 680c969 · **Status:** Design only —
**not implemented** (no CA approval; see `STAGE17_H1_DECISION_STATUS.md`). This supersedes nothing in
Stage 11; it is the implementation-ready, decision-parameterised design for the day D1–D6 are approved.
**No GL account or accounting treatment is selected here** — those are the CA decisions.

## 1. Principles

Additive · reversible · A-1-gated (default OFF) · company/factory-isolated · append-only audit ·
**policy-parameterised** (the clearing account comes from approved config, never hard-coded) · zero
change to existing accrual postings except the specific mapping the CA approves under D1/D2.

## 2. Conversion-cost accrual tracking (D3)

New `conversion_accrual` sub-ledger, one row per event that credits 2020, populated additively at
accrual time (insert alongside the existing `value_grey_output` / dyeing `complete_job` 2020 credit —
no change to the GL entry):

| Column | Notes |
|--------|-------|
| id, company_id, factory_id | isolation |
| source_type | `GREY_PRODUCTION` \| `DYEING_PRODUCTION` |
| source_id | production order / dyeing job id |
| accrual_voucher_id, posting_reference | ties to `PO:{n}:grey` / `DYE:{n}:dyed` |
| accrued_amount, cleared_amount (0) | running |
| status | `OPEN`/`PARTIAL`/`CLEARED`/`REVERSED` |
| audit cols | created/updated by/at |

Backfill: a one-time read-only reconstruction from posted grey/dyeing vouchers (§8 of the balance
audit) so `Σ open == GL 2020` from day one. Posts nothing.

## 3. Actual payroll / attributable-cost linkage (D5)

`conversion_clearing` rows carry `source_link_type` (`PAYROLL_RUN` \| `SUPPLIER_PAYMENT` \| `MANUAL`)
and `source_link_id`, so each clearing is traceable to the payroll run / payment / approved journal
that represents the actual cost. The link is **recorded**, not computed — the allocation basis
(how much of a payroll run is conversion) is a CA/finance input, not an invented rule.

## 4. Clearing posting (D1/D2 — the only policy-dependent line)

```
Dr 2020 Expenses Payable            amount
Cr <CA-approved clearing account>   amount   # read from approved config; NOT chosen here
```
Everything else (register update, idempotency, gate, audit, isolation) is policy-independent.

## 5. Partial clearing (D5)

Allocation `amount ≤ accrual.open_amount`; a source order/job may be cleared across multiple events
until `cleared_amount == accrued_amount`; `status` transitions OPEN→PARTIAL→CLEARED.

## 6. Duplicate-clearing prevention (D6)

(a) `clearing_reference` unique per company (idempotent — a repeat is a no-op returning the existing
clearing); (b) over-clear guard rejects `amount > open_amount` before posting; (c) status guard
(CLEARED/REVERSED reject); (d) row lock on the accrual within the clearing transaction; (e) company
scope; (f) A-1 gate governs the clearing voucher. The clearing voucher's `posting_reference` is
derived from `clearing_reference`, so the engine blocks a duplicate GL entry too (defence in depth).

## 7. Accrued-vs-actual variance (D4)

Per period, `Σ accrued` vs `Σ actual` (from the approved actual source); the difference posts to the
**CA-named variance account**. **Not produced** until D4 is approved (it would otherwise imply a
policy).

## 8. Month-end reconciliation

- `conversion_accrual_reconciliation(company, as_of)` — per accrual: accrued/cleared/open/status/age;
  **tie-out** `Σ open == GL 2020` → `is_reconciled`; lists exceptions (2020 vouchers not in the
  register).
- Outstanding-conversion-liability ageing by source + age. Read-only; posts nothing.

## 9. Maker-checker authorisation (D6)

Clearing flows DRAFT → SUBMITTED → APPROVED (checker ≠ maker) → POSTED, reusing the existing
voucher-approval model (`voucher.post` / `voucher.approve`) or a dedicated `conversion.clear.*`
permission (CA/management choice). Every transition is audited.

## 10. Audit trail & reversals

- Append-only `audit_logs` on accrual create, clear, reverse (actor, company, reference, amount).
- Reversing a clearing posts the engine reversal (A-1-gated), restores `open_amount`, marks the
  clearing `reversed`; a reversed reference cannot be reused. Reversing an accrual voucher marks its
  register row `REVERSED` and nets its 2020 credit — keeping `Σ open == GL 2020`.

## 11. Migration

Additive only, and **only if genuinely required** (the two new tables). No change to existing columns.
Dialect-aware up/down (PG `IF EXISTS`, SQLite `batch_alter_table`), per the Stage-15 pattern.

## 12. Explicitly out of scope until approved

Choosing capitalise-vs-expense (D1), the clearing account (D2), scope (D3), variance policy/account
(D4), granularity/linkage (D5), authorisation (D6); enabling any company; creating any real posting.
