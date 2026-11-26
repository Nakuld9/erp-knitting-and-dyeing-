# Security, Backup/Restore & Deployment Readiness (Stage 7F)

Read-only assessment plus fresh verification. No security defect requiring a code change was
found; this records what is enforced, what was freshly tested, and what still needs an
**independent security reviewer** and **production infrastructure** sign-off. This is not a
penetration test and not a security certification.

## 1. Security controls (verified)

| Control | State | Evidence |
|---|---|---|
| Authentication | JWT bearer (OAuth2 password flow) | `api/routes/auth.py`, `core/security.py` |
| RBAC — backend enforced | `require_permission(...)` dependency on routes (not just UI) | returns/reports/hardware routes; `test_tenancy*`, `test_seed_security` |
| Company isolation | Fail-closed company-ownership guard + DB-per-company routing | `core/tenancy.require_company_record`, `core/db_router`; `test_company_db_routing` (physical isolation) |
| Factory isolation | Explicit `UserFactoryMembership` or `factory.access_all` override; company membership alone insufficient | `core/context.resolve_tenant_context`; `test_factory_filtering`, `test_fabric_bom_factory_authz` |
| Secrets | From environment/secret store; GST & e-invoice passwords **never stored**; registry DSNs keep passwords as `${ENV}` placeholders | `core/config.py`, `core/db_router.expand_dsn` |
| Production config fail-closed | In `production`, startup **raises** on weak `SECRET_KEY` (<32), `DEBUG=true`, or placeholder DB creds | verified: `Settings()` raised `SECRET_KEY must be strong…` |
| Rate limiting | Installed on the app | `main.py` → `install_rate_limiting`; `test_ratelimit` |
| Input validation | Pydantic models (`extra="forbid"` on strict inputs e.g. returns) | route schemas |
| Error handling | Typed exception handlers (`CompanyOwnershipError`→422, `HybridConfigError`→422, posting gates→409) | `main.py` handlers |
| Audit logging | Append-only `audit_logs` with actor/time + first-class company/factory (Stage 7C) | `services/audit.py` |
| Posted-record protection | Posted vouchers not edited in place; controlled reversal only | posting engine + returns/dispatch services |

**Fresh security/isolation test run (this audit):** 52 passed across
`test_company_db_routing, test_company_switching, test_factory_filtering,
test_factory_transfer, test_ratelimit, test_seed_security, test_tenancy, test_tenancy_api,
test_fabric_bom_factory_authz` (SQLite), plus the PostgreSQL concurrency suites separately.

## 2. Backup & restore (fresh drill)

Scripts present at repo root: `scripts/backup.sh`, `scripts/restore.sh`,
`scripts/backup_restore_drill.sh`, `scripts/healthcheck.sh`, `scripts/crontab.example`.

**Fresh independent restore proof on real PostgreSQL 16 (this audit):**
1. Provisioned company DB `comp1` (migrate to `0038` + seed): 101 chart-of-accounts rows.
2. `pg_dump -Fc comp1` → dump file.
3. **Diverged** `comp1` (`UPDATE chart_of_accounts SET name='CORRUPTED-XYZ' WHERE code='1000'`).
4. **Independent restore**: `dropdb comp1 && createdb comp1 && pg_restore comp1 <dump>` — only `comp1`
   was named by these commands.
5. **Verified:** `comp1` account `1000` reverted to `Current Assets`; 101 rows restored; the
   separate control database `ctl1` was untouched (101 rows before and after — restore named only
   `comp1`, so other databases cannot be affected).

This reproduces the documented per-company independent-restore property (see
`POSTGRES_VALIDATION.md` §6c). **Recovery order** remains platform/control DB first, then each
company DB (auth + `company_databases` registry live in the control DB).

### Still required on production infrastructure (not doable here)
- Scheduled daily backups (`scripts/crontab.example`), retention policy, off-site / in-India
  location where legally required, and restricted access — implement + evidence on the prod host.
- Periodic restore rehearsal on production-like infrastructure.

## 3. Performance & reliability (assessment)

- **Concurrency:** FIFO stock draw uses `SELECT … FOR UPDATE` + `pg_advisory_xact_lock`; posting
  is idempotent on `posting_reference`. Proven under concurrency on real PostgreSQL (12 suites,
  86 passed this cycle). No double-draw / double-post.
- **Indexes:** hot columns are indexed (company_id, status, posting_reference, external event ids,
  audit at/company/factory, stock layer lookups). No obviously missing index was found for the
  current query set.
- **Migrations:** run with `NullPool`; version column widened for PostgreSQL (Stage 7A).
- **Observability:** `/health`, `/health/ready`, `/health/metrics` (in-process counters), structured
  logging (`core/observability`).
- **Recommended for production (not changed here):** tune SQLAlchemy pool size/timeout for the
  deployment's concurrency; enable slow-query logging; watch large report queries and the stock
  movement / FIFO valuation registers on big datasets; add external monitoring/alerting.

## 4. Production configuration checklist (operator)

- [ ] `ENVIRONMENT=production`, `DEBUG=false` (startup enforces).
- [ ] `SECRET_KEY` ≥ 32 bytes, unique (startup enforces).
- [ ] Non-default DB credentials; `${ENV}` placeholders for company DSNs (startup rejects placeholders).
- [ ] TLS terminated at a reverse proxy; app behind it; DB network access restricted to the app.
- [ ] Secrets injected via the platform's secret store (never committed).
- [ ] Backups scheduled + retention + access control (§2); restore rehearsed.
- [ ] Monitoring/alerting on `/health/ready` + metrics; log shipping.
- [ ] Rollback plan: deploy is additive-migrations-forward; keep the pre-deploy backup and the
      previous image for rollback (do **not** auto-downgrade migrations in production without a backup).

## 5. Items needing an independent security reviewer (not performed here)

These require a qualified independent reviewer / tooling and were **not** executed (no destructive
testing against live systems):
- Authenticated/authorization penetration test (privilege escalation, IDOR across company/factory,
  token handling, session fixation).
- Dependency CVE scan + SBOM; pinned-version review.
- Secret management & rotation review; key custody.
- TLS configuration and reverse-proxy hardening review.
- Database network isolation and least-privilege DB roles review.
- Rate-limit threshold tuning against expected load; brute-force/lockout policy.
- Log/PII handling and retention review (alongside the audit-trail CA/legal review).
