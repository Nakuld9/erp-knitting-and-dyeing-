# Stage 11 — Proposed H1 Clearing Workflow + H1-1…H1-6 Implementation Plan

**Branch:** feat/multi-company-production-ready · **Base commit:** 408b7f4 · **Status:** Proposal /
plan only — **not implemented.** No posting, mapping, policy or balance changed. Every step below is
gated on the CA decisions in `STAGE11_H1_CA_DECISIONS_REQUIRED.md` and will run through the **A-1
posting gate** (default OFF; no real company enabled).

## 1. Proposed clearing workflow (policy-parameterised)

The clearing posting is a single balanced voucher whose **credit leg is the CA-approved account**:
```
Dr 2020 Expenses Payable            amount
Cr <CA-approved clearing account>   amount
      # Option A (reclassify, avoid double count): 6010 Salaries or a new "Conversion Absorbed" contra
      # Option B (cash settle):                    1020 Bank   (only if paid to an external party not in 2010)
      # Option C (period true-up to actual):       per approved variance treatment
```
Everything else — register update, idempotency, gate, audit, isolation — is **policy-independent**.
Partial clearing updates `cleared_amount`; over-clearing (`amount > open_amount`) is rejected before
any posting; a reversal restores `open_amount`.

## 2. H1-1 … H1-6 implementation plan

These six work items are the full H1 resolution. Each maps to a CA decision and is additive,
reversible, A-1-gated, and company/factory-isolated.

### H1-1 — Conversion accrual register (capture)
- New `conversion_accrual` sub-ledger (see `STAGE11_ACCOUNT_2020_RECONCILIATION_DESIGN.md`).
- Hook a register insert alongside the existing 2020 credit in `value_grey_output` and dyeing
  `complete_job` (no change to the GL entry).
- One-time read-only backfill of historical 2020 credits.
- **Depends on CA:** G-Scope (which flows/elements are in scope).

### H1-2 — Clearing posting engine (policy-parameterised)
- `conversion_clearing` table + `clear_accrual(db, accrual_id, amount, …)` service that posts the
  balanced clearing voucher through `posting_engine.post_voucher` (A-1-gated).
- The **credit account is read from the approved policy config**, not hard-coded.
- **Depends on CA:** D1 (capitalise vs expense), D2 (clearing account).

### H1-3 — Payroll / supplier-payment linkage (traceability)
- Link each clearing to its source: a payroll run (own-labour) or a supplier payment (external), or a
  manual approved journal, per the approved granularity.
- Store `source_link_type` / `source_link_id` on `conversion_clearing`; expose a drill-down.
- **Depends on CA:** D5 (granularity & linkage).

### H1-4 — Duplicate-clearing prevention (controls)
- Idempotent clearing keyed by `clearing_reference` (unique per company); over-clear guard; reversal
  safety (see `STAGE11_DUPLICATE_CLEARING_PREVENTION.md`).
- **Depends on CA:** D6 (authorisation & duplicate-control confirmation).

### H1-5 — Month-end reconciliation + outstanding-liability report
- `conversion_accrual_reconciliation` (sub-ledger == GL 2020) and a month-end **outstanding
  conversion liability** report by source + age (see `STAGE11_MONTHEND_RECONCILIATION_SPEC.md`).
- **Depends on CA:** none to build the report; interpretation depends on D1–D4.

### H1-6 — Accrued-vs-actual variance handling
- Compare accrued conversion to actual incurred cost (payroll/overhead/job-worker invoice) and post
  the approved variance to the **CA-named variance account**.
- **Depends on CA:** D4 (variance policy + account).

## 3. Sequencing & dependencies

```
CA approval (D1..D6)  ─►  H1-1 (register + backfill)  ─►  H1-5 (reconciliation/report, read-only)
                                     │
                                     ├─►  H1-2 (clearing engine)  ─►  H1-3 (linkage)  ─►  H1-4 (dup-prevent)
                                     │
                                     └─►  H1-6 (variance)  (needs D4)
```
H1-1 and H1-5 can be built first (they only make the liability visible and reconcilable, posting
nothing). H1-2..H1-4, H1-6 post entries and therefore need the policy decisions and the A-1 gate.

## 4. Safety envelope (every item)

- Additive migrations; no change to existing accrual postings except the specific mapping the CA
  approves under D1/D2.
- All new postings route through `post_voucher` → A-1 gate (default OFF). No real company enabled.
- No opening balance, inventory valuation, GST or H1-unrelated behaviour touched.
- Full test plan: `STAGE11_H1_TEST_PLAN.md`.

## 5. Explicitly not done here

No table, service, endpoint, migration or posting is created by Stage 11. This is the plan; execution
waits for written CA approval.
