# Stage 8 + 9 — Combined UAT, Actual Costing & Financial Validation Report

**Repository:** Nakuld9/erp-knitting-and-dyeing- · **Branch:** feat/multi-company-production-ready
**Starting HEAD:** 680ae71 (Stage 7) · **Migration head:** 0039 (unchanged — no schema change)
**Date:** 2026-12-23 · **Scope:** Stage 8 (controlled UAT) + Stage 9 (actual costing & financial validation), one milestone.

---

## 1. Executive summary

Stage 8/9 is a **validation + documentation** milestone over an **already-implemented** costing
system — not a rebuild. The audit confirmed genuine actual-costing across every stage (yarn FIFO,
knitting actual conversion, dyeing actual cost with internal/job-work/manual-chemical components,
all seven finishing processes, job-work billing, overhead allocation), with standard (BOM) cost
kept separate and inventory reconciling to the GL. No duplicate engine was created (mandatory rule
#9); no schema migration was needed.

Work done this session: audited the costing architecture; added a focused Stage 8/9 acceptance
test (standard-vs-actual separation + BOM-snapshot retention + independent actual-cost); executed
the full regression as developer-executed UAT; and produced the five Stage 8/9 documents.

**Container note:** this session started in a fresh cloud container. The previous container's
**uncommitted** protected-file edits were never pushed and are therefore gone; the three
*untracked* protected files (`pdf_invoice_master.py`, `pdf_sales.py`, `HYBRID_MANUFACTURING_ROADMAP.txt`)
are not present in this checkout. No protected file was opened or modified in Stage 8/9.

## 2. Stage 8A — UAT results (developer-executed)

**No employees participated**, so all 25 scenarios are **developer-executed UAT preparation**,
validated by automated tests on isolated databases — **not employee acceptance.** The scenario→suite
mapping and per-scenario PASS (dev) status are in `EMPLOYEE_UAT_PACKAGE.md` (Annex). Summary:
25/25 scenarios have green automated coverage; S15/S16 (trading returns) are API-verified (no UI,
per Stage 7B); S23 (opening/cutover) is rehearsal-only (no real voucher posted).

## 3. Stage 8B — actual costing results

Validated and documented in `ACTUAL_PRODUCTION_COSTING.md`:
- **Yarn:** actual purchase cost + FIFO lot consumption; reconciles to GL.
- **Knitting:** FIFO yarn + **independent actual conversion cost**; grey valued from actual (not
  standard); partial production absorbs loss onto good output.
- **Dyeing:** two coexisting workflows documented (dispensing batch/bath vs cost-focused
  `DyeingJob`); DyeingJob captures grey FIFO + internal/job-work/manual-chemical/finishing/testing/
  other/reprocess costs; loss/rejection/reprocess tracked; **chemicals not auto-consumed** in the
  DyeingJob workflow (mandatory rule honoured).
- **Finishing:** all seven processes (HYDRO/SLITTING/DRYING/STENTER/COMPACTING/RAISING/HEAT_SETTING);
  value-preserving greige→FG cost transfer; rejected/rework not received into FG.
- **Job work:** vendor billing allocated to lots/challans with over-allocation + double-count guards;
  custody tracked; Direct-Expenses vs capitalisation left as a CA decision.
- **No double counting / traceability:** each handoff clears its source; roll genealogy links the
  chain; `dyed_actual_cost` reconstructs the stack.

**New test:** `tests/test_stage8_9_acceptance.py` — 2 tests, PASS. Asserts standard snapshot is
unchanged by actuals, order retains its BOM version after a revision, grey valued from actual
conversion, and an absent actual is never defaulted from standard.

## 4. Stage 8C — inventory & financial reconciliation results

Documented in `COST_RECONCILIATION.md`. Stock sub-ledger == GL and the trial balance stays
balanced at every manufacturing handoff and dispatch (asserted in `test_e2e_grey_to_dyed_sales.py`
and `test_stage8_9_acceptance.py`), including the partial/rejection/reprocess path. Standard cost
is a reporting snapshot and never posts to inventory; variance is computed, not posted. Real
financial posting stays **fail-closed** pending CA-approved mappings and opening valuations.

## 5. Files changed

- `backend/tests/test_stage8_9_acceptance.py` (new) — Stage 8/9 costing-governance acceptance tests.
- `docs/ACTUAL_PRODUCTION_COSTING.md` (new)
- `docs/COST_RECONCILIATION.md` (new)
- `docs/STAGE8_9_DECISION_REGISTER.md` (new)
- `docs/STAGE8_9_UAT_COSTING_REPORT.md` (new — this file)
- `docs/EMPLOYEE_UAT_PACKAGE.md` (updated — Stage 8A developer-executed annex)
- No application code, model, service, migration or protected file changed.

## 6. Database migrations

**None.** Migration head remains `0039_audit_tenant_attribution`. No schema change was required.

## 7. Test results (freshly executed this session)

| Suite | DB | Collected | Passed | Failed | Errors | Skipped | Fresh? |
|---|---|---|---|---|---|---|---|
| Full backend regression | SQLite (isolated) | 1132 | 1041 | 0 | 0 | 91 | Yes (726s) |
| Stage 8/9 acceptance (new) | SQLite | 2 | 2 | 0 | 0 | 0 | Yes |

PostgreSQL: **no schema change in Stage 8/9**, so the Stage 7 PostgreSQL proof (migration to 0039
+ 89 concurrency tests on a live cluster) remains valid; it was not re-run because nothing it
covers changed. Skips in the SQLite run are the PostgreSQL-gated suites (no `PG_TEST_URL` in this
run).

## 8. Git commit hashes

- Stage 8/9 commit: <<COMMIT>> on `feat/multi-company-production-ready` (pushed).

## 9. Known limitations

- Developer-executed UAT only (no employee participation/sign-off).
- Financial posting not exercised against real data (fail-closed, CA-gated).
- Machine/labour time-based conversion is entered actual charges, not derived from live telemetry.
- Trading returns/reports remain API-verified (no UI — protected frontend).

## 10. Employee sign-offs

**None** (E1/E2 open — see decision register).

## 11. Finance / CA approvals

**None** (F1–F7, C1–C4 open — see decision register). No accounting decision was invented; no
developer assumption is treated as CA approval.

## 12. Remaining external dependencies

Machine supplier API + pilot; production infrastructure sign-off; independent security review
(carried over from Stage 7); plus the CA/finance and employee sign-offs above.

## 13. Production-readiness verdict

Using the defined ladder, the **highest verdicts the current evidence supports** are:

- ✅ **Development complete** — for the validated costing & workflow scope (engines pre-existing,
  audited, documented; acceptance test added; no gaps requiring new engines found).
- ✅ **Developer tests passed** — full regression + new acceptance tests green on isolated DBs.

Explicitly **NOT** claimed (evidence/approvals absent):
- ❌ **Employee UAT passed** — no employee participation or sign-off.
- ❌ **Financial validation passed** — no CA approval of mappings/valuations; posting fail-closed.
- ⚠️ **Ready for controlled pilot** — the software is ready for a controlled, employee-run UAT/pilot
  **with conditions** (CA mappings for any posting; machine pilot still supplier-blocked); it is
  not independently "pilot-passed".
- ❌ **Ready for production** — blocked on the sign-offs and external dependencies above.

## 14. Safety statement

Feature branch only; no merge to main; no deploy; no production cutover; no real postings or
opening balances; isolated test data only; protected files never opened or modified; no duplicate
costing engine or parallel workflow created; migrations unchanged.
