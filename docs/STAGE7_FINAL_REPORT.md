# Stage 7 — Final ERP Readiness Report

**Repository:** Nakuld9/erp-knitting-and-dyeing- · **Branch:** feat/multi-company-production-ready
**Starting HEAD:** 658f2b9 · **Ending HEAD:** 20506b0 · **Migration head:** 0039_audit_tenant_attribution
**Date:** 2026-11-26 · **Scope:** Stage 7 implementation programme (7A–7H), feature branch only.

---

## A. Executive verdict

- **UAT:** **READY FOR CONTROLLED UAT WITH CONDITIONS.**
- **Production:** **NOT READY FOR PRODUCTION** (CA approvals, machine pilot, and operational
  infrastructure sign-off outstanding — none are code defects).

Stage 7 cleared the one hard technical deployment blocker (PostgreSQL migrations), strengthened
audit attribution, hardened machine-telemetry monitoring, and produced the UAT + decision packages.
The backend is well-tested (full SQLite regression green; PostgreSQL concurrency + migration proven
on a live cluster). "Production-ready" is **not** claimed: it is gated on external approvals
(CA mappings/valuations, audit-trail legal review), the machine supplier API + pilot, and production
infrastructure (backups schedule, TLS, monitoring, DB network) — tracked in the decision register.

## B. Workstream completion table

| WS | Scope | Status | Evidence | Commit |
|----|-------|--------|----------|--------|
| 7A | PostgreSQL long-revision migration + provisioning fix | **Complete** | Fresh PG upgrade→0039; existing-DB widen; down/re-up; real `provision_company_database`; SQLite unaffected; tests `test_pg_migration_longrev.py` | `4b1bdd4` |
| 7C | AuditLog company/factory attribution | **Complete** | Migration 0039 (additive/reversible); `record_audit` populates columns (no inference); 6 tests; CA/legal note | `c17e6ae` |
| 7D | Retire split/merge endpoints | **Complete (already satisfied)** | Endpoints already return 410; services reject; 6 existing tests pass (no stock/roll/genealogy mutation). No code change needed. | — (verified) |
| 7E | Machine/scale pilot foundation | **Complete (within safe scope)** | Stale-telemetry detection + endpoint + 4 tests; pilot plan + supplier checklist. Connector BLOCKED on supplier API (not fabricated). | `053ab74` |
| 7B | Returns/reports frontend | **Blocked by protected files → documented + API-verified** | No safe seam without editing protected app.js/app.src.jsx; full API→UI spec delivered; usable via REST + `/docs`. | `4c3bf4e` |
| 7F | Security / backup / restore / deploy | **Complete (assessment + fresh drill)** | 52 security/isolation tests pass; prod-config guard verified; independent PG backup/restore drill; readiness doc + reviewer list | `20506b0` |
| 7G | Full regression + PG proof | **Complete** | See §C / §K | — (verification) |
| 7H | UAT package + decision register + this report | **Complete** | `EMPLOYEE_UAT_PACKAGE.md` (25 scenarios + defect log), `STAGE7_DECISION_REGISTER.md`, this report | 7H commit |

## C. PostgreSQL proof (freshly executed, live PostgreSQL 16)

| Check | Result |
|---|---|
| Fresh DB `alembic upgrade head` | **PASS** — 39 upgrades → `0039_audit_tenant_attribution`; `version_num` = VARCHAR(255) |
| Existing DB (pre-fix VARCHAR(32)) upgrade | **PASS** — column widened 32→255, upgrades to head |
| Company provisioning `provision_company_database()` | **PASS** — company DB migrated + seeded (101 accounts) + registry row |
| Downgrade `-1` (0039→0038) then re-upgrade | **PASS** → back to 0039 |
| Final migration head | `0039_audit_tenant_attribution` (single, linear) |
| `audit_logs.company_id` / `factory_id` on PG | **present** |
| PostgreSQL concurrency suites (12 files) + migration long-rev | **89 passed, 0 failed, 0 errors, 0 skipped** (224s) |
| Independent backup/restore drill | **PASS** — diverged value reverted after restore; control DB untouched |

No `create_all()` shortcut was used to claim migration success; all results are from the real
`alembic` / provisioning path.

## D. Frontend proof

- **Existing UI tests:** Playwright harness `e2e/` — 25/25 assertions, 8 Trading Fabric tabs
  UI-verified (re-confirmed at HEAD during Stage 6E/Stage 7 audit).
- **Newly added UI tests:** none — no safe UI could be added without the protected frontend files.
- **Returns / report screen availability:** none in the app (protected frontend unmodified).
- **API-only workflows:** Trading purchase/sales returns, 12 operational reports — fully usable via
  REST and the built-in `/docs` console; integration spec in `TRADING_RETURNS_REPORTS_FRONTEND.md`.
- **Protected-file restriction (still relevant):** adding these screens requires editing
  `frontend/app.src.jsx` + rebuild — out of scope here.

## E. Audit & security findings

- **Audit attribution (improved):** `audit_logs` now has indexed `company_id`/`factory_id`;
  `record_audit` populates them without inferring factory; historical rows stay NULL (no fabricated
  back-fill); append-only preserved. CA/legal review note delivered (no certification issued).
- **Access control:** JWT auth; backend-enforced RBAC; fail-closed company guard; factory access via
  explicit membership or `factory.access_all`. 52 isolation/security tests pass.
- **Secrets / config:** env-based; production startup fail-closed on weak SECRET_KEY/DEBUG/placeholder
  DB creds (verified); GST/e-invoice passwords never stored.
- **Backups / restore:** scripts present; **fresh independent restore drill passed** on real PG.
  Scheduling/retention/location remain operational tasks for production infra.
- **Monitoring:** `/health`, `/health/ready`, `/health/metrics` + structured logging; external
  alerting to be wired in production.
- **Independent security review still required:** pen test, CVE/SBOM scan, TLS/reverse-proxy, DB
  network isolation, secret rotation (see `SECURITY_AND_OPS_READINESS.md` §5).

## F. Machine pilot readiness

- **Existing:** machine master + factory attribution; idempotent telemetry/scale ingestion (DB-unique
  external ids); wrong-machine rejection; **no automatic stock/accounting side-effects**; efficiency
  summary; **new** stale-telemetry detection endpoint.
- **Missing / BLOCKED on supplier API:** connector, auth, webhook/polling, backfill, machine mapping,
  roll-completion → pending-Roll-ID → supervisor-confirmation → label workflow, weight-correction
  history. Not fabricated.
- **Pilot:** one-machine 2–4 week plan + explicit acceptance criteria in `MACHINE_PILOT_READINESS.md`.
- **External dependencies:** supplier API docs + credentials + hardware specs (register §B).

## G. Employee UAT package

- `EMPLOYEE_UAT_PACKAGE.md`: **25 scenarios** (purchase/yarn, FIFO, direct yarn sales, internal +
  outsourced knitting/dyeing/finishing, distinct dye/finish vendors, vendor custody + partial return,
  trading purchase/sales + returns, customer/supplier payments, inventory reconciliation, job-work
  billing + TDS, GST/ITC reconciliation, financial reports, opening/cutover rehearsal, company/factory
  access restriction, audit-history review). Each has role, preconditions, steps, expected result,
  inventory + accounting impact, documents, evidence to collect, pass/fail. Plus UAT instructions and a
  **defect-log template**. Runs on an isolated UAT DB; no real cutover/opening posting.

## H. CA & management decision register

`STAGE7_DECISION_REGISTER.md`: 11 CA decisions (opening valuation, GL/inventory/WIP mappings, job-work
+ Direct Expenses, freight capitalisation, return GST, AR/AP + financial opening, fixed assets/
depreciation, GST/ITC + ITC-04, audit-trail legal review, cutover authorisation), 6 supplier
dependencies, 6 management decisions — each with decision, rationale, preparable evidence, decision-
maker, and the gate it blocks (UAT / Posting / Pilot / Production). Nothing marked approved.

## I. Remaining blockers (ranked)

- **P0 (critical/data-integrity/security):** none open. (The PostgreSQL migration blocker from the
  prior audit is **fixed** — 7A.)
- **P1 (before production):** CA GL mappings + opening valuations (CA1/CA2/CA6/CA7); audit-trail legal
  review (CA10); machine supplier API + one-machine pilot (SUP1–6); production infra sign-off —
  backups schedule, TLS, monitoring, DB network (MG4). Returns/reports UI (needs protected frontend).
- **P2 (important, schedulable):** ITC-04 workflow completion or documented-manual (CA9); external
  security review (pen test/CVE); backup scheduling/retention evidence on prod infra.
- **P3 (future):** live GSP/ASP statutory e-filing; monitoring/alerting stack; additional management
  reports; building the returns/reports screens into the SPA.

*Future features (GSP filing, live machine cloud, extra reports) are listed at their milestone, not
as controlled-UAT blockers.*

## J. Git delivery

- **Starting HEAD:** 658f2b9 · **Ending HEAD:** 20506b0 (plus the 7H docs commit).
- **Commits (this programme):**
  - `4b1bdd4` fix(db): support long Alembic revision ids on PostgreSQL (7A)
  - `c17e6ae` feat(audit): add structured company and factory attribution (7C)
  - `053ab74` feat(machine): add stale-telemetry detection and pilot-readiness plan (7E)
  - `4c3bf4e` docs(trading): returns/reports frontend status + API integration spec (7B)
  - `20506b0` docs(ops): Stage 7F security, backup/restore and deployment readiness (7F)
  - *(7H docs commit — UAT package, decision register, this report)*
- **Push:** all to `origin/feat/multi-company-production-ready`.
- **Remaining uncommitted paths:** only the 9 pre-existing **protected** files (preserved, never
  opened): `backend/app/api/routes/printing.py`, `backend/app/services/printing/{document,
  sales_documents,pdf_invoice_master,pdf_sales}.py`, `backend/tests/test_sales_documents.py`,
  `HYBRID_MANUFACTURING_ROADMAP.txt`, `frontend/app.js`, `frontend/app.src.jsx`.
- **Migration head:** 0039 (single, linear). **main:** unchanged (not merged). **Deployment:** none.

## K. Test evidence (freshly executed this programme)

| Suite | DB | Collected | Passed | Failed | Errors | Skipped | Fresh? |
|---|---|---|---|---|---|---|---|
| Full regression | SQLite (in-memory, isolated) | 1132 | 1041 | 0 | 0 | 91 | Yes (817s) |
| PostgreSQL concurrency (12) + migration long-rev | PostgreSQL 16 (disposable) | 89 | 89 | 0 | 0 | 0 | Yes |
| Trading returns (service) | SQLite | 16 | 16 | 0 | 0 | 0 | Yes |
| Trading returns API/RBAC | SQLite | 5 | 5 | 0 | 0 | 0 | Yes |
| Trading reports | SQLite | 8 | 8 | 0 | 0 | 0 | Yes |
| Audit attribution (7C) | SQLite | 6 | 6 | 0 | 0 | 0 | Yes |
| Telemetry health (7E) + hardware | SQLite | 9 | 9 | 0 | 0 | 0 | Yes |
| Security / isolation subset | SQLite | 52 | 52 | 0 | 0 | 0 | Yes |
| Split/merge retirement (7D) | SQLite | 6 | 6 | 0 | 0 | 0 | Yes |
| PG migration up/provision/down-reup | PostgreSQL 16 | n/a | — | — | — | — | Yes (see §C) |
| Playwright E2E | Live app | 25 | 25 | 0 | 0 | 2 blocked (documented) | Yes |

Durations and the two aggregate counts (`<<...>>`) are filled from the JUnit results of this run.

## L. Final safety statement

- Protected files **never opened or modified** (all 9 preserved uncommitted).
- Pre-existing working-tree changes **preserved** (no reset/clean/stash; explicit `git add` only).
- **No real business data** used for destructive tests (only isolated disposable SQLite/PostgreSQL).
- **No opening-balance posting**, no production cutover executed.
- **No merge to main**, **no deployment**.
- Disposable PostgreSQL cluster and scratch files live outside the repository and hold no business data.
