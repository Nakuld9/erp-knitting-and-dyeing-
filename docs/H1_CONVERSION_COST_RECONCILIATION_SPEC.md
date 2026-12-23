# H1 — Conversion-Cost Clearing & Reconciliation: Technical Spec + Test Plan

**Branch:** feat/multi-company-production-ready · **Base commit:** 8144fab · **Date:** 2026-12-23
**Status:** **Specification only — not implemented.** Implementation is blocked on CA approval
(`docs/H1_CA_DECISION_PAPER.md`, Decisions 1–6 unanswered). This document is written so that, once the
policy is approved, implementation is mechanical and the approved treatment is the only variable.

This spec is **policy-neutral**: it describes the data structures, controls, reconciliation and tests
needed to clear GL **2020 Expenses Payable** safely *whatever* clearing treatment the CA selects
(reclassify-to-expense 2A, cash-settle 2B, or true-up 2C). It does **not** pick a treatment.

---

## 1. Design principles (apply under any approved policy)

1. **Additive & reversible** — new table(s) + new service + new report; no change to existing
   accrual postings except the specific mapping change the CA approves (if 1B/1C).
2. **A-1 gated** — every clearing posting routes through `posting_engine.post_voucher`, so the
   company posting gate (default OFF) governs it. No real company enabled.
3. **Idempotent clearing** — an accrual can be cleared at most to its open balance; re-submitting the
   same clearing reference is a no-op (duplicate-clearing protection).
4. **Company/factory isolation** — accrual rows carry `company_id` (+ `factory_id`); one company's
   accruals/clearings never affect another's.
5. **Auditable** — every enable/clear records `record_audit` with actor, company, reference, amount.

## 2. Proposed data model (to build after approval)

### 2.1 `conversion_accrual` (accrual register)
One row per accrual event that credits 2020 (knitting conversion; internal dyeing charges).

| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| company_id | uuid, idx | isolation |
| factory_id | uuid, nullable | isolation |
| source_type | str | `GREY_PRODUCTION` \| `DYEING_PRODUCTION` |
| source_id | uuid | production order / dyeing job id |
| voucher_id | uuid | the accrual voucher (the 2020 credit) |
| account_code | str | `2020` |
| accrued_amount | money | original credit |
| cleared_amount | money, default 0 | running total cleared |
| status | str | `OPEN` \| `PARTIAL` \| `CLEARED` |
| created_at/by, updated_at/by | audit | |

`open_amount = accrued_amount − cleared_amount`. Unique on `(company_id, source_type, source_id)`.

### 2.2 `conversion_clearing` (clearing events)
| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| company_id, factory_id | uuid | isolation |
| accrual_id | uuid FK → conversion_accrual | |
| clearing_reference | str, **unique per company** | idempotency key |
| amount | money | ≤ accrual.open_amount at time of posting |
| source_link_type | str, nullable | `PAYROLL_RUN` \| `SUPPLIER_PAYMENT` \| `MANUAL` (per Decision 5) |
| source_link_id | uuid, nullable | payroll run / payment id |
| voucher_id | uuid | the clearing voucher |
| created_at/by | audit | |

**Note:** the register is **populated at accrual time** by hooking the existing `value_grey_output` /
dyeing `complete_job` postings (a row insert alongside the 2020 credit) — a small, additive change,
made **only** if the CA approves clearing at all.

## 3. Clearing posting (the one line that depends on the CA decision)

The clearing service builds a balanced voucher; **the credit leg is the CA-approved account**:
```
Dr 2020 Expenses Payable            amount
Cr <CA-approved clearing account>   amount      # 2A: 6010/contra ; 2B: 1020 Bank ; 2C: per true-up
```
Everything else (register update, idempotency, gate, audit, isolation) is policy-independent.
Partial clearing updates `cleared_amount` and sets `status` PARTIAL/CLEARED. Over-clearing
(`amount > open_amount`) is rejected before any posting.

## 4. Reports (to build after approval)

1. **Conversion accrual register report** — per company/factory: accrued, cleared, open, status,
   source order/job, aging.
2. **Month-end outstanding conversion liability report** — 2020 open balance by source and age,
   reconciled to the GL 2020 balance (must tie exactly).
3. **Accrued-vs-actual reconciliation** (if Decision 4 = 4A/4B) — accrued conversion vs actual
   incurred (payroll/overhead/job-worker invoice), variance to the CA-named variance account.

## 5. Reconciliation rules (acceptance)

- Σ `conversion_accrual.open_amount` (company) **== GL 2020 balance** (company) at all times.
- Σ `conversion_clearing.amount` for an accrual **== accrual.cleared_amount**.
- A `CLEARED` accrual has `open_amount == 0`; no further clearing accepted (idempotent).
- Existing checks unaffected: `production_ledger_reconciliation` (WIP nets to zero; FABRIC ties to GL),
  `trial_balance` balanced, `stock_ledger_reconciliation` reconciled.

## 6. Test plan (to run after implementation)

All tests isolated test companies + in-memory DB; A-1 gate explicitly enabled only for the isolated
test company; no real company enabled.

| # | Test | Expected |
|---|------|----------|
| T1 | Accrual register populated on grey valuation | one OPEN row == 2020 credit |
| T2 | Accrual register populated on internal dyeing complete | one OPEN row == 2020 credit |
| T3 | **Full clearing** | 2020 open → 0; status CLEARED; balanced voucher; register ties |
| T4 | **Partial clearing** | cleared_amount < accrued; status PARTIAL; open == accrued − cleared |
| T5 | **Unpaid accrual** | with no clearing, open == accrued; outstanding report lists it |
| T6 | **Duplicate clearing** | same `clearing_reference` → no-op; no second voucher; amounts unchanged |
| T7 | **Over-clearing / overpayment** | amount > open → rejected; no posting; state unchanged |
| T8 | **Reversal** | reversing a clearing restores open_amount; reversing an accrual removes its row/credit consistently |
| T9 | **Company/factory isolation** | clearing in company A leaves company B accruals/2020 untouched |
| T10 | **Reconciliation totals** | Σ open == GL 2020; accrued-vs-actual variance == CA variance account (if 4A/4B) |
| T11 | **A-1 gate** | with gate OFF, clearing posting is refused (PostingDisabledError), no side effects |
| T12 | **Full regression** | entire suite green; no existing finance/costing test regressed |

## 7. Explicitly out of scope until approved

- Any change to `value_grey_output`, dyeing `complete_job`, payroll, or GL mappings.
- Choosing the clearing account or the capitalise/expense policy (CA Decisions 1–4).
- Enabling posting for any company; creating any real posting.

## 8. Outstanding decisions that gate this spec

CA Decision Paper items **1 (capitalise?), 2 (clearing account), 3 (scope), 4 (variance), 5
(granularity/linkage), 6 (authorisation)** — all unanswered. Until answered, this remains a spec.
