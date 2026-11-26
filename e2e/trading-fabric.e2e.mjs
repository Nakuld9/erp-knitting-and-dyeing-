/**
 * Trading Fabric — independent end-to-end acceptance (Stage 6E closure).
 *
 * WHAT THIS EXERCISES (through the running app only; never the frontend source):
 *   1. Real login through the browser login screen.
 *   2. Navigation to the Trading Fabric page and presence of all 8 tabs.
 *   3. Each of the 8 tabs renders with no uncaught JS error and no API 5xx.
 *   4. A create→read round-trip: create a Trading SKU via the public API, then
 *      confirm it surfaces in the SKU Master tab in the browser.
 *   5. Backend acceptance of the Stage 6E additions that have NO dedicated UI
 *      (purchase/sales returns + operational reports), driven via the API.
 *
 * WHAT IS BLOCKED (and why) is recorded explicitly in the JSON result under
 * `blocked`, so acceptance is honest about coverage. The returns/reports
 * workflows have no screens in the compiled frontend (which is protected and was
 * not modified), so they are accepted at the API tier, not the UI tier.
 *
 * Usage:  BASE_URL=http://127.0.0.1:8099 node trading-fabric.e2e.mjs
 * Exits non-zero if any executed assertion fails.
 */
import { writeFileSync } from 'fs';
import {
  chromium, BASE_URL, Results, apiToken, api, uiLogin, openTradingFabric, clickTab,
} from './lib/harness.mjs';

const TABS = ['SKU Master', 'Purchase Orders', 'GRNs', 'Trading Stock',
              'Sales Orders', 'Dispatch', 'Sales Invoices', 'Reports'];
const SHOTS = new URL('./screenshots/', import.meta.url).pathname;
const R = new Results();
const blocked = [];

function uniqueCode(prefix) {
  return `${prefix}-${Date.now().toString(36).toUpperCase()}`;
}

async function main() {
  console.log(`\nTrading Fabric E2E against ${BASE_URL}\n`);

  // ---- API reachability (precondition) ----------------------------------
  let token;
  try {
    token = await apiToken();
    R.record('api.login', !!token, 'obtained bearer token');
  } catch (e) {
    R.record('api.login', false, e.message);
    throw e; // nothing else can run
  }

  // ---- Browser-driven UI acceptance -------------------------------------
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  const jsErrors = [];
  const api5xx = [];
  page.on('pageerror', e => jsErrors.push(String(e.message)));
  page.on('console', m => { if (m.type() === 'error') jsErrors.push('console: ' + m.text().slice(0, 160)); });
  page.on('response', r => {
    if (r.url().includes('/api/') && r.status() >= 500) api5xx.push(`${r.status()} ${r.url()}`);
  });

  try {
    await uiLogin(page);
    R.record('ui.login', true, 'authenticated via login screen');
    await page.screenshot({ path: SHOTS + 'postlogin.png', fullPage: false });

    await openTradingFabric(page);
    const title = (await page.$$eval('.topbar h1, h1', els => els.map(e => e.textContent.trim())))
      .find(t => /trading fabric/i.test(t));
    R.record('ui.nav.trading_fabric', !!title, `page title = ${title || '(not found)'}`);

    // All 8 tabs present (discovered labels)
    for (const t of TABS) {
      const present = await page.getByRole('button', { name: new RegExp('^' + t + '$', 'i') })
        .count().then(n => n > 0);
      R.record(`ui.tab.present:${t}`, present);
    }

    // Each tab renders cleanly
    for (const t of TABS) {
      jsErrors.length = 0; api5xx.length = 0;
      try {
        await clickTab(page, t);
        await page.screenshot({ path: SHOTS + 'tab-' + t.replace(/\W+/g, '_') + '.png' });
        const clean = jsErrors.length === 0 && api5xx.length === 0;
        R.record(`ui.tab.renders:${t}`, clean,
          clean ? 'no JS errors, no API 5xx' : `errors=${JSON.stringify([...jsErrors, ...api5xx].slice(0, 3))}`);
      } catch (e) {
        R.record(`ui.tab.renders:${t}`, false, e.message.slice(0, 120));
      }
    }

    // ---- create → read round-trip (API create, browser verify) ----------
    const skuCode = uniqueCode('E2E');
    const created = await api(token, 'POST', '/api/trading/items', {
      code: skuCode, name: 'E2E Trading Fabric',
    });
    const createdOk = created.status === 201 || created.status === 200;
    R.record('api.create_sku', createdOk, `status=${created.status} code=${skuCode}`);

    if (createdOk) {
      await clickTab(page, 'SKU Master');
      // The UI may paginate/search; use the tab's search box if present.
      const search = await page.$('.dt-search, input[placeholder*="earch"]');
      if (search) { await search.fill(skuCode); await page.waitForTimeout(500); }
      const visible = await page.getByText(skuCode, { exact: false }).count().then(n => n > 0);
      R.record('ui.sku_roundtrip', visible, visible
        ? `created SKU ${skuCode} visible in SKU Master tab`
        : `created SKU ${skuCode} not found in UI (search/pagination?)`);
      await page.screenshot({ path: SHOTS + 'sku-roundtrip.png' });
    }
  } finally {
    await browser.close();
  }

  // ---- Backend acceptance of Stage 6E additions (no UI) -----------------
  // Operational reports (12 registers) + returns are API-only in this build;
  // the compiled frontend has no screens for them and was not modified.
  const rep = await api(token, 'GET', '/api/trading/reports');
  const repOk = rep.status === 200 && Array.isArray(rep.data?.reports) && rep.data.reports.length >= 12;
  R.record('api.reports.catalog', repOk, `status=${rep.status} count=${rep.data?.reports?.length}`);

  const stock = await api(token, 'GET', '/api/trading/reports/stock');
  R.record('api.reports.stock_json', stock.status === 200 && !!stock.data?.columns,
    `status=${stock.status} title=${stock.data?.title}`);

  const pret = await api(token, 'GET', '/api/trading/purchase-returns');
  R.record('api.purchase_returns.list', pret.status === 200 && Array.isArray(pret.data?.items),
    `status=${pret.status}`);
  const sret = await api(token, 'GET', '/api/trading/sales-returns');
  R.record('api.sales_returns.list', sret.status === 200 && Array.isArray(sret.data?.items),
    `status=${sret.status}`);

  blocked.push({
    area: 'UI: purchase returns, sales returns, operational reports',
    reason: 'The compiled frontend (frontend/app.js) is a protected file and was not '
          + 'modified, so no screens exist for these Stage 6E additions. They are '
          + 'accepted through the public API instead; backend unit/integration tests '
          + 'cover their business logic.',
  });
  blocked.push({
    area: 'UI: create/approve/post write-workflows beyond SKU create',
    reason: 'Exercising maker-checker PO/GRN/dispatch write flows through the browser '
          + 'would require reverse-engineering the protected component tree for exact '
          + 'form field identifiers. Data-mutating acceptance is driven via the API; '
          + 'the browser verifies read rendering.',
  });

  // ---- summary ----------------------------------------------------------
  const out = { base_url: BASE_URL, when: new Date().toISOString(), ...R.summary(), blocked };
  writeFileSync(new URL('./last-run.json', import.meta.url), JSON.stringify(out, null, 2));
  console.log(`\nExecuted: ${out.total}  Passed: ${out.passed}  Failed: ${out.failed}`);
  console.log(`Blocked (documented): ${blocked.length}`);
  console.log('Result written to e2e/last-run.json\n');
  if (out.failed > 0) process.exitCode = 1;
}

main().catch(e => { console.error('HARNESS ERROR', e); process.exitCode = 2; });
