# Stage 17 — CFO Handover (H1 Conversion-Cost Resolution)

**Branch:** feat/multi-company-production-ready · **Base commit:** 680c969 · **Date:** 2026-12-24
**Protected main:** `main` @ `d1bbde5` — **untouched.** No code, GL mapping, posting behaviour, opening
balance or voucher was changed by Stage 17. **Not a production-readiness claim.**

## 1. Decision outcome

**No written CA approval exists for H1 decisions D1–D6** (verified across all H1/CFO docs; the CA pack
is an unsigned draft). Per the mandate, Stage 17 therefore **implemented nothing** and prepared the
implementation-ready specification, test plan, and read-only balance audit instead.

## 2. The control exposure (restated, evidenced)

- Internal knitting and dyeing conversion is **capitalised into inventory** (1070 / 1085) and
  **accrued to account 2020 Expenses Payable** — but **no workflow ever clears or reverses** the 2020
  credit. (`cancel_order` reverses the yarn-issue voucher, not the grey valuation voucher.)
- Payroll separately **expenses the same labour** to 6010 / credits 2030, with **no link** to the 2020
  accrual → **double recognition** of own-labour conversion and a **permanently open, unreconciled**
  2020 balance.
- External job-work (2010) is cleared by supplier payment and is **not** in scope.
- Full trace + attribution + reconstruction data: `STAGE17_ACCOUNT_2020_BALANCE_AUDIT.md`.

## 3. Decisions blocking implementation (CA)

| ID | Decision | Status |
|----|----------|--------|
| D1 | Capitalise vs expense internal conversion | **PENDING** |
| D2 | **Exact account that clears 2020** | **PENDING** |
| D3 | Scope (knitting / dyeing / chemical) | **PENDING** |
| D4 | Accrued-vs-actual variance policy + account | **PENDING** |
| D5 | Clearing granularity + payroll/payment linkage | **PENDING** |
| D6 | Authorisation (maker-checker) + duplicate-control | **PENDING** |

The clearing engine needs at least **D1 + D2** in writing before any build. The accrual register and
month-end reconciliation (which post nothing) need only **D3**, but even those wait so no treatment is
implied before sign-off.

## 4. What is ready the moment D1–D6 are signed

- `STAGE17_CONVERSION_COST_IMPLEMENTATION_DESIGN.md` — policy-parameterised accrual register,
  clearing engine, linkage, variance, reconciliation, maker-checker, audit, reversals.
- `STAGE17_H1_TEST_AND_ACCEPTANCE_PLAN.md` — 20-test matrix + acceptance gate (incl. the invariant
  `Σ accrual open == GL 2020`), to run on SQLite and PostgreSQL.
- No historical data is missing; a read-only backfill can reconstruct the register from source.

## 5. Recommended next actions

1. **CA:** return the H1 Decision Paper with explicit D1–D6 options, a named clearing account (D2) and
   variance account (D4), and the approval reference + policy version.
2. **Finance:** confirm the actual-cost source and allocation basis for payroll→conversion linkage (D5).
3. **Engineering (post-approval only):** implement the approved treatment + register + reconciliation
   per the design/test plan, A-1 gate default-OFF, no real company enabled, no real postings.
4. Until then, treat any manual 2020 movement as a controlled journal with external evidence; do **not**
   enable a real company's posting gate.

## 6. Safety confirmations

Main untouched (`d1bbde5`); no accounting/GL change; no posting behaviour change; no CA approval
invented; no real-company posting gate enabled; no company enabled; no real accounting entries; no
opening-balance change; protected files untouched; no deploy.
