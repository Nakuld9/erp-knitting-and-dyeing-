# Trading Fabric — Independent E2E Acceptance (Stage 6E)

An **independent** browser + API end-to-end harness for the 8-tab Trading Fabric
page. It drives the *running* application the way a user does and **never imports,
reads, or bundles the protected frontend source** (`frontend/app.js`,
`frontend/app.src.jsx`). All browser selectors are discovered at runtime from
rendered ARIA roles and visible text; all data setup/verification goes through the
public HTTP API.

## What it exercises

Driven through the browser against the live app:

1. **Login** through the real login screen.
2. **Navigation** to the Trading Fabric page (title asserted).
3. **All 8 tabs present** — SKU Master, Purchase Orders, GRNs, Trading Stock,
   Sales Orders, Dispatch, Sales Invoices, Reports.
4. **Each tab renders** with no uncaught JS error and no API 5xx (screenshot each).
5. **Create → read round-trip**: a Trading SKU is created via the API, then the
   browser confirms it appears in the SKU Master tab.

Driven through the API (Stage 6E additions that have **no** screen in the compiled,
protected frontend):

6. Operational **reports** catalog (≥12 registers) and a report JSON fetch.
7. **Purchase-returns** and **sales-returns** list endpoints.

## What is blocked (documented honestly)

The harness records blockers in `last-run.json` under `blocked`:

- **No UI for returns / operational reports.** The compiled frontend is a
  protected file and was not modified, so these Stage 6E features have no screens.
  They are accepted at the API tier; backend tests cover their business logic.
- **Write-workflows beyond SKU create are API-driven.** Exercising maker-checker
  PO/GRN/dispatch form submissions through the browser would require
  reverse-engineering the protected component tree for exact field identifiers.
  Data-mutating acceptance is therefore driven via the API, with the browser
  verifying read rendering.

## Running

Prerequisites: a running app (backend serving the SPA at `/app`), reachable at
`BASE_URL`. Chromium via Playwright (`npm install` here, or a pre-provisioned
global install — the harness resolves either).

```bash
cd e2e
npm install                      # or rely on a global playwright
BASE_URL=http://127.0.0.1:8099 \
ERP_USER=admin ERP_PASS=admin123 \
npm test
```

Exit code is non-zero if any executed assertion fails. Results and screenshots are
written to `last-run.json` and `screenshots/` (both git-ignored — they are
environment-specific run artifacts).

### Bringing up a disposable app for the harness

```bash
cd backend
export DATABASE_URL="sqlite:////tmp/e2e.db" SECRET_KEY="<32+ char dev key>" \
       RATE_LIMIT_ENABLED=false ENVIRONMENT=development
python -c "from app.core.database import engine,SessionLocal; from app.models import Base; \
from app.seed.seed import run_seed; Base.metadata.create_all(engine); \
s=SessionLocal(); run_seed(s, fy_start_year=2026); s.commit()"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8099
```

In development the seeded admin is `admin` / `admin123`. Production seeding refuses
weak/default passwords, so set `ERP_USER`/`ERP_PASS` accordingly.
