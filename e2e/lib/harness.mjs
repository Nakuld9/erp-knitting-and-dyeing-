/**
 * Independent E2E harness helpers (Stage 6E closure).
 *
 * This harness is deliberately INDEPENDENT of the frontend source. It never
 * imports, reads, or bundles `frontend/app.js` or `frontend/app.src.jsx`. It
 * drives the *running* application exactly as a user would — through the browser
 * (selectors discovered at runtime from rendered roles / visible text) and
 * through the public HTTP API for data setup and verification.
 *
 * Only the `playwright` library is required. It is resolved from the normal
 * node_modules first, falling back to a couple of well-known global locations so
 * the suite runs both in CI (`npm install` in e2e/) and on a pre-provisioned box.
 */
import { createRequire } from 'module';

function loadPlaywright() {
  const candidates = [
    import.meta.url,            // e2e/node_modules (after `npm install`)
    '/opt/node-tools/',        // pre-provisioned global
    '/usr/lib/node_modules/',
    '/usr/local/lib/node_modules/',
  ];
  for (const base of candidates) {
    try {
      const req = createRequire(base.endsWith('/') ? base : base);
      return req('playwright');
    } catch { /* try next */ }
  }
  throw new Error(
    "Could not resolve 'playwright'. Run `npm install` in the e2e/ directory, "
    + 'or install it globally.');
}

export const { chromium } = loadPlaywright();

export const BASE_URL = process.env.BASE_URL || 'http://127.0.0.1:8099';
export const ERP_USER = process.env.ERP_USER || 'admin';
export const ERP_PASS = process.env.ERP_PASS || 'admin123';

/** A tiny assertion helper so the suite needs no test runner. */
export class Results {
  constructor() { this.items = []; }
  record(name, ok, detail) {
    this.items.push({ name, ok: !!ok, detail: detail || '' });
    const tag = ok ? 'PASS' : 'FAIL';
    console.log(`  [${tag}] ${name}${detail ? ' — ' + detail : ''}`);
    return ok;
  }
  get passed() { return this.items.filter(i => i.ok).length; }
  get failed() { return this.items.filter(i => !i.ok).length; }
  summary() {
    return { total: this.items.length, passed: this.passed, failed: this.failed, items: this.items };
  }
}

/** Obtain a bearer token straight from the API (OAuth2 password form). */
export async function apiToken() {
  const body = new URLSearchParams({ username: ERP_USER, password: ERP_PASS });
  const r = await fetch(`${BASE_URL}/api/auth/login`, {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body,
  });
  if (!r.ok) throw new Error(`API login failed: ${r.status}`);
  return (await r.json()).access_token;
}

/** Call the API as an authenticated user. */
export async function api(token, method, path, json) {
  const r = await fetch(`${BASE_URL}${path}`, {
    method,
    headers: {
      authorization: `Bearer ${token}`,
      ...(json ? { 'content-type': 'application/json' } : {}),
    },
    body: json ? JSON.stringify(json) : undefined,
  });
  let data = null;
  try { data = await r.json(); } catch { /* non-json */ }
  return { status: r.status, data };
}

/**
 * Log in through the real login screen. Selectors are discovered at runtime:
 * the only non-password text input + the password input + the visible "Sign in"
 * button. No knowledge of the compiled component tree is used.
 */
export async function uiLogin(page) {
  await page.goto(`${BASE_URL}/app/`, { waitUntil: 'networkidle' });
  await (await page.$('input:not([type=password])')).fill(ERP_USER);
  await (await page.$('input[type=password]')).fill(ERP_PASS);
  await page.getByRole('button', { name: /sign in/i }).click();
  // The sidebar nav only renders once authenticated.
  await page.getByRole('button', { name: /Trading Fabric/i }).waitFor({ timeout: 10000 });
}

export async function openTradingFabric(page) {
  await page.getByRole('button', { name: /Trading Fabric/i }).click();
  await page.waitForTimeout(600);
}

export async function clickTab(page, label) {
  await page.getByRole('button', { name: new RegExp('^' + label + '$', 'i') }).first().click();
  await page.waitForTimeout(500);
}
