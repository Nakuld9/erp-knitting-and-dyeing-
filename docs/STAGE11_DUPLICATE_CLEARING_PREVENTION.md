# Stage 11 — Duplicate-Clearing Prevention Design

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Status:** Design only —
**not implemented.** No posting or control is created; this specifies the controls H1-4 must enforce
once CA approval exists.

Context: today 2020 has **no** clearing, so there is **no** duplicate-clearing risk yet. The moment a
clearing mechanism is introduced (H1-2), clearing the same accrual twice becomes a real risk. This
design prevents it.

## 1. Threats to prevent

| # | Threat | Control |
|---|--------|---------|
| T1 | Same clearing posted twice (retry, double-click, replay) | **Idempotency key** `clearing_reference` unique per company; a repeat is a no-op returning the existing clearing |
| T2 | Clearing more than the open balance (over-clear) | **Over-clear guard**: reject if `amount > accrual.open_amount` *before* any posting |
| T3 | Clearing an already-cleared or reversed accrual | **Status guard**: only `OPEN`/`PARTIAL` accruals accept clearing; `CLEARED`/`REVERSED` reject |
| T4 | Two concurrent clearings racing on the same accrual | **Row lock** on the accrual row (`SELECT … FOR UPDATE` on supporting DBs) within the clearing transaction |
| T5 | Clearing one company's accrual from another company | **Company scope**: validate `accrual.company_id == acting company`; fail-closed |
| T6 | Reversal double-count (reverse a clearing, then re-clear incorrectly) | Reversal **restores** `open_amount` and sets the clearing `reversed`; a reversed clearing_reference cannot be reused |
| T7 | Posting a clearing while posting is disabled | **A-1 gate**: clearing routes through `post_voucher`; refused when the company gate is OFF |

## 2. Data + invariants

`conversion_clearing`: `id, company_id, accrual_id, clearing_reference (unique per company), amount,
source_link_type/id, voucher_id, reversed, created_by/at`.

Invariants enforced in one transaction (lock the accrual row first):
1. `accrual.company_id == acting company` (T5).
2. `accrual.status in {OPEN, PARTIAL}` (T3).
3. `amount > 0` and `amount <= accrual.open_amount` (T2).
4. `clearing_reference` not already used for this company (T1) — unique constraint + pre-check.
5. Post the balanced voucher (A-1-gated, T7) → set `voucher_id`.
6. `accrual.cleared_amount += amount`; recompute `status` (`CLEARED` when open hits 0, else `PARTIAL`).

## 3. Idempotency semantics

- A second call with the **same** `clearing_reference` returns the **existing** clearing and posts
  **nothing** (mirrors the posting engine's `find_existing` idempotency on `posting_reference`). The
  clearing voucher's own `posting_reference` is derived from `clearing_reference`, so the engine also
  blocks a duplicate GL entry at the ledger level — defence in depth.

## 4. Reversal rules

- Reversing a clearing posts the engine reversal (`reverse_voucher`, A-1-gated) and, in the same
  transaction, **restores** `accrual.cleared_amount -= amount` and recomputes status.
- The reversed `clearing_reference` is retained (marked `reversed`) and **cannot be reused**; a fresh
  clearing needs a new reference. This prevents a reverse-then-replay double count (T6).

## 5. Authorisation

- Who may post/reverse a clearing is a **CA/management decision** (D6): `voucher.post` /
  `voucher.reverse`, or a dedicated permission. Enforced at the API layer; recorded in the audit log.

## 6. Test coverage

See `STAGE11_H1_TEST_PLAN.md` — T1–T7 each have a dedicated case (duplicate reference no-op,
over-clear reject, cleared/reversed reject, concurrency, cross-company reject, reversal restore,
gate-off reject).

## 7. Not implemented

No table, service or control is created by Stage 11. This is the specification H1-4 implements after
CA approval.
