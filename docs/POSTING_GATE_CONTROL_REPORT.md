# Posting Gate Control Report (CFO Action A-1)

**Scope:** implement a company-level accounting **posting-enabled gate, default OFF**. This is a
purely **restrictive** control. It does **not** approve any GL mapping, GST policy, opening balance
or conversion-cost policy, and it creates **no** real postings. No company was enabled.

**Branch:** feat/multi-company-production-ready · **Migration head after A-1:** 0040 · **Date:** 2026-12-23

## 1. What it does

A company may post accounting vouchers only when it has an **explicitly enabled** gate row. With no
row, or a disabled row, posting is **refused (fail-closed)** — the default for every company,
existing companies included (nothing is seeded, no row is created until someone enables it).

## 2. Where it is enforced

**Centrally, at the single posting choke point — the posting engine — not the frontend.**

- Verified that **every** posting pathway routes through `posting_engine.post_voucher` (64 callers;
  **zero** direct `JournalLine` inserts anywhere else). A gate check there therefore covers all
  pathways: manufacturing (grey/dyeing/finishing), GRN/purchases, sales invoices, trading, direct
  yarn sales, payroll, GST adjustments/RCM, receipts/payments, intercompany, year-end, etc.
- `post_voucher` calls `posting_gate.require_posting_enabled(db, company_id)` **after** the
  idempotency early-return and **before** building the voucher.
- `reverse_voucher` builds its own voucher (it does not go through `post_voucher`), so it has its
  **own** gate check — **a reversal is a new posting and is gated too**.
- A blocked attempt raises `PostingDisabledError`; the API maps it to **HTTP 409** (clean refusal,
  no 500). No `JournalLine`, `Voucher`, stock layer or balance is created when blocked.

Files: `app/services/accounting/posting_gate.py` (service + enforcement helper),
`app/services/accounting/posting_engine.py` (two gate checks), `app/models/posting_gate.py` (table),
`alembic/versions/0040_posting_gate.py` (additive migration),
`app/api/routes/posting_gate.py` (admin API), `app/main.py` (router + 409 handler).

## 3. Which posting pathways it protects

All of them, by construction (single choke point). Confirmed covered: GRN/purchase, sales invoice,
manufacturing (yarn issue, grey, dyeing, finishing, WIP→FG, COGS/delivery), **trading & yarn**,
payroll, GST/RCM adjustments, customer receipt / supplier payment, intercompany, credit/debit notes,
year-end, stock-adjustment, asset capitalisation/depreciation/disposal, and **voucher reversal**.

## 4. Who can enable it, and how enablement is audited

- Enable/disable is a privileged API (`POST /api/accounting/posting-gate/enable` / `/disable`,
  `GET /api/accounting/posting-gate`) requiring the **`admin.manage`** permission. Unauthenticated →
  401; authenticated without the permission → 403. Ordinary users, developers and plain API requests
  cannot bypass it — the engine check is unconditional (there is **no** env var, config flag or
  request parameter that disables the gate in production).
- It is **company-scoped**: an administrator acts only on their acting company (`user.company_id`),
  preserving company isolation. One company's state never affects another.
- **Enabling requires a reason** and records an append-only `audit_logs` row
  (`POSTING_GATE_ENABLED` / `POSTING_GATE_DISABLED`) with actor, company, timestamp and reason
  (Stage 7C attribution). The gate row itself stores `enabled_by/at`, `disabled_by/at`, `reason`.
- **No company is enabled by this implementation**; the gate ships OFF.

## 5. Reversal behaviour (documented per requirement)

A controlled reversal creates **new** reversing GL entries, so it is a posting and is **gated
identically**: while a company's gate is OFF, **you cannot reverse a voucher**. This prevents the
gate being bypassed via reversals. (If a legitimate correction is needed while posting is disabled,
an administrator must explicitly enable posting first — an audited action — then reverse.) The
idempotency guarantee is preserved: re-submitting an already-posted `posting_reference` returns the
existing voucher and creates nothing, so it is allowed even when the gate is OFF.

## 6. Test results

- **New suite `tests/test_posting_gate.py` (10 tests, real gate):** posting refused when OFF/default;
  missing/unknown company context fail-closed; enable permits posting; disable re-arms; **reversal
  gated**; enable requires a reason; idempotent re-post returns the existing voucher when OFF;
  enable/disable audited; **company A's enable does not affect company B**; API status/enable/disable
  + permission enforcement (401/403). **All pass.**
- **No stock/GL/balance change on block** asserted (voucher count unchanged).
- **Migration 0040** up / down / re-up verified on SQLite; single head `0040_posting_gate`.
- **Full regression (with A-1):** **1,144 collected · 1,053 passed · 0 failed · 0 errors · 91 skipped** (726s) — existing finance and non-posting workflows unaffected.

**Test compatibility note (transparency):** the existing suite posts to many freshly-seeded
companies. A session-wide autouse fixture in `conftest.py` treats posting as enabled for every test
**except** those marked `real_posting_gate` (this new suite), which exercise the genuine fail-closed
behaviour. This is **test scaffolding only** — production code contains **no** such bypass, and
because all pathways funnel through the two gated functions, the `real_posting_gate` tests prove the
control for every pathway.

## 7. Limitations / notes

- The gate is a **control**, not an approval: enabling a company is still a human decision that must
  follow the CA/finance/management sign-offs (decision register). This change does not grant any
  approval or enable anyone.
- Enable/disable acts on the **acting company**; a platform-wide "enable company X from company Y"
  admin screen was intentionally not added (company isolation). Per-company enablement is the model.
- The control governs **accounting postings**. Non-posting workflows (masters, draft documents,
  reports, stock reservations that do not post GL) are unaffected, as required.

## 8. Safety statement

Feature branch only; no merge to main; no deploy; **no company enabled**; no GL mapping, GST policy,
opening balance, conversion-cost policy or real posting changed; protected files untouched; migration
additive/reversible. Committed only after tests passed.
