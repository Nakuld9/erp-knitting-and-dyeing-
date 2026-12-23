# Stage 11 — Account 2020 (Expenses Payable) Reconciliation Design

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Status:** Design only —
**not implemented.** No table, posting, mapping or balance is created or changed. Implementation is
blocked on CA approval (`STAGE11_H1_CA_DECISIONS_REQUIRED.md`).

Goal: make account **2020 Expenses Payable** fully reconcilable — every credit traceable to a source
accrual, every clearing traceable to a source payment/reclass, and the GL balance always equal to the
open accrual register. This design is **policy-neutral**: it works whatever clearing treatment the CA
approves.

## 1. Sub-ledger: conversion accrual register (proposed `conversion_accrual`)

One row per event that credits 2020. Populated additively at accrual time (hook alongside the existing
`value_grey_output` / `complete_job` postings — a row insert, no change to the GL entry itself).

| Column | Type | Notes |
|--------|------|-------|
| id | uuid PK | |
| company_id / factory_id | uuid | isolation |
| source_type | str | `GREY_PRODUCTION` \| `DYEING_PRODUCTION` |
| source_id | uuid | production order / dyeing job |
| accrual_voucher_id | uuid | the voucher that credited 2020 |
| account_code | str | `2020` |
| accrued_amount | money | original credit |
| cleared_amount | money default 0 | running cleared total |
| reversed | bool default false | set if the accrual voucher is reversed |
| status | str | `OPEN` / `PARTIAL` / `CLEARED` / `REVERSED` |
| audit cols | | created/updated by/at |

`open_amount = accrued_amount − cleared_amount` (0 when reversed). Unique `(company_id, source_type, source_id)`.

## 2. Reconciliation identities (must always hold)

- **R-2020-A:** `Σ conversion_accrual.open_amount` (company) **== GL 2020 credit balance** (company).
- **R-2020-B:** per accrual, `Σ conversion_clearing.amount == cleared_amount`.
- **R-2020-C:** a `CLEARED` accrual has `open_amount == 0`; a `REVERSED` accrual contributes 0 and its
  reversal voucher nets the original 2020 credit to 0.
- **R-2020-D (accrued vs actual):** per period, `Σ accrued conversion` vs `Σ actual conversion cost`
  (from the CA-approved actual source — payroll / overhead / job-worker invoice); the difference is
  the variance (only meaningful once the CA picks a variance policy).

## 3. Reconciliation report (read-only, proposed)

`conversion_accrual_reconciliation(db, company_id, as_of)` → for each accrual: source, accrued,
cleared, open, status, age; plus totals and a **tie-out** flag that asserts R-2020-A against the live
GL 2020 balance. Fails (flags) if the sub-ledger and GL diverge.

## 4. Backfill of historical 2020 credits

Existing 2020 credits posted before the register exists have no accrual rows. Design: a **one-time,
read-only reconstruction** that scans posted `GREY_PRODUCTION` / `DYEING_PRODUCTION` vouchers and
builds `OPEN` accrual rows from their 2020 credit legs, so R-2020-A holds from day one. This is a
**data-reconstruction** step, not an accounting entry — it posts nothing. (Runs only after CA approval
of the overall treatment; gated and reversible.)

## 5. Controls

- Additive sub-ledger; no change to the GL entry, mapping or balance.
- Company/factory isolation on every row.
- Append-only audit on register mutations.
- The register is **descriptive** until a clearing policy is approved — it reconciles what already
  exists and makes the liability visible; it does **not** clear anything by itself.

## 6. What this does NOT decide

Whether 2020 should exist at all (capitalise vs expense), what account clears it, and the variance
treatment — all **CA decisions**. This design only guarantees that, once those are decided, 2020 is
fully reconcilable and auditable.
