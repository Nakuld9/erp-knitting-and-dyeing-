# Final Financial-Control Readiness Report — C2, H1, C3

**Branch:** feat/multi-company-production-ready · **Base commit at review:** 8144fab · **Date:** 2026-12-23
**Reviewer role:** senior ERP financial-controls engineer under CFO/CA oversight.

**Status taxonomy:** **PASS** (evidenced), **CONDITIONAL** (works but with stated conditions/limits),
**FAIL** (broken), **NOT VERIFIED** (no evidence / outstanding). A control is **never** marked PASS
without cited evidence. This report does **not** claim production readiness and enables no posting.

---

## A. C2 — A-1 posting gate across critical workflows

**Evidence:** A-1 implementation commit `3d760d5` (`backend/app/services/accounting/posting_gate.py`,
gate checks in `posting_engine.py`, migration 0040, `tests/test_posting_gate.py` — 10 tests); C2
verification commit `8144fab` (`tests/test_posting_gate_workflows.py` — 6 tests); full regression
1,150 collected / 1,059 passed / 0 failed / 0 errors / 91 skipped; `docs/POSTING_GATE_CONTROL_REPORT.md`.

| Control | Status | Evidence |
|---------|--------|----------|
| Gate blocks the **5 named workflows** when OFF (manufacturing, GRN/purchase, sales invoice, GST, payroll) | **PASS** | `test_posting_gate_workflows.py` — 5 disabled-gate integration tests, each asserting `PostingDisabledError` |
| **No partial posting / inventory side effects** when blocked | **PASS** | Each C2 test snapshots voucher count, journal lines, valuation layers, inventory transactions, TB totals → unchanged after rollback |
| **Company isolation** (A enabled ≠ B enabled; B blocked until separately enabled) | **PASS** | `test_company_isolation_default_off_and_independent_enable` |
| **Real-company gates remain OFF** | **PASS** | No gate row seeded; no company enabled in any commit; only isolated test companies enabled, then disabled |
| Central enforcement at single choke point (covers all pathways) | **PASS** | `post_voucher`/`reverse_voucher` gated; verified 64 callers, zero direct `JournalLine` inserts elsewhere |

**Limitations (NOT tested — explicitly not claimed as covered):**
- **No dedicated disabled-gate tests for dyeing, COGS/dispatch (delivery), or trading** postings.
  They route through the same gated choke point (so are gated by construction), but there is **no
  dedicated test** asserting it — recorded as a limitation, **NOT VERIFIED** by dedicated test.
- **No PostgreSQL-specific gate rerun** — gate tests ran on SQLite only. PG concurrency paths for the
  gate are **NOT VERIFIED**.

**C2 overall: PASS for the five named workflows and isolation, with the two limitations above
outstanding.**

## B. H1 — Conversion-cost clearing

**Evidence:** `docs/H1_CONVERSION_COST_ACCOUNTING_REVIEW.md` (AS-IS, code-referenced),
`docs/H1_CA_DECISION_PAPER.md` (Decisions 1–6), `docs/H1_CONVERSION_COST_RECONCILIATION_SPEC.md`
(spec + 12-test plan). CA approval search: **none on file** (`docs/CA_COVER_NOTE.md` unsigned;
`docs/CFO_FINANCIAL_READINESS_REPORT.md`: CA approval "NOT PROVIDED").

| Control | Status | Evidence / reason |
|---------|--------|-------------------|
| Current conversion-cost accounting treatment is documented | **PASS** | H1 review traces actual Dr/Cr with file:line; key finding: **2020 Expenses Payable is credited on accrual but never cleared**; internal labour risks double-count vs payroll (6010) |
| CA approval status is evidenced | **PASS (status = NOT PROVIDED)** | No signed approval exists; recorded explicitly. (The *control* "approval obtained" is **FAIL/outstanding**, but its *status is evidenced*.) |
| Clearing implementation follows approved treatment | **NOT VERIFIED** | No approval → **not implemented**; no accounting code/mapping changed |
| Reconciliation & tests exist for clearing | **NOT VERIFIED** | Spec + test plan written; **not implemented** (blocked on CA Decisions 1–6) |

**H1 overall: documentation PASS; implementation NOT VERIFIED (blocked on CA approval). No accounting
policy, GL mapping, or posting behaviour was changed.**

## C. C3 — Opening balances & inventory valuation

**Evidence:** `docs/C3_PHYSICAL_STOCK_COUNT_SOP.md`, `docs/C3_INVENTORY_VALUATION_WORKSHEET.xlsx`
(blank template), `docs/C3_OPENING_BALANCE_TEMPLATE.xlsx` (blank template, real chart codes, blank
amounts), `docs/C3_OPENING_TRIAL_BALANCE_RECONCILIATION.md` (R1–R7 + exceptions process).

| Control | Status | Evidence / reason |
|---------|--------|-------------------|
| Physical count **procedure** exists | **PASS** | SOP covers cutover, coverage, teams, lot/location, categories, damaged/obsolete, variance, sign-off |
| Physical count **evidence** exists | **NOT VERIFIED** | No count performed; no company stock data (correctly — not engineering's to produce) |
| Valuation **basis approved** | **NOT VERIFIED** | Valuation method is a CA decision; worksheet has the field, no method chosen |
| Opening balances have **supporting records** | **NOT VERIFIED** | Template is blank; no figures entered or sourced |
| Reconciliation **process** defined (R1–R7 + exceptions) | **PASS** | Reconciliation doc defines each tie-out + exception gating |
| Reconciliation **differences resolved** | **NOT VERIFIED** | No data to reconcile yet |
| Opening TB balances (Σ Dr = Σ Cr) | **NOT VERIFIED** | No balances entered; template enforces the check when used |

**C3 overall: preparation (SOP + templates + reconciliation process) PASS; all data/evidence/valuation
controls NOT VERIFIED — outstanding on finance/inventory/CA, by design.**

---

## D. Consolidated control register

| Control | C2 | H1 | C3 |
|---------|----|----|----|
| Documented / procedure in place | PASS | PASS | PASS |
| Implemented & tested | PASS (5 workflows) | NOT VERIFIED | n/a (no posting here) |
| Approval evidenced | n/a | NOT PROVIDED (evidenced) | NOT VERIFIED |
| Data/evidence present | PASS (test data) | n/a | NOT VERIFIED |
| Dedicated dyeing/COGS/trading gate tests | NOT VERIFIED | — | — |
| PostgreSQL gate rerun | NOT VERIFIED | — | — |

## E. Global safety confirmations

- Main untouched; all work on `feat/multi-company-production-ready`.
- **No real-company posting gate enabled; all remain OFF.** No real postings created.
- No GST rate / tax treatment changed. **No CA-unapproved GL mapping or accounting policy changed.**
- No invented financial data, stock quantities or approvals. Templates are blank and labelled.
- No deploy / cutover. No A-3. Protected files preserved. Changes are docs + blank templates only
  (plus C2 tests already committed) — auditable and reversible.

## F. Not production-ready

This programme delivers preparation, documentation, a CA decision paper, templates and verification
only. It does **not** assert production financial readiness, and it enables no posting. Readiness
remains blocked on: CA approval (H1 + valuation basis + GL mappings), verified physical counts and
opening balances (C3), employee UAT, and the C2 limitations above.
