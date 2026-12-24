# Stage 22 — Account 2030 CA / Management Decision Register (M1–M8)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
Carries forward the Stage 18 register unchanged. **No decision may be assumed or invented.**

| # | Decision | Owner | Options | Status |
|---|----------|-------|---------|--------|
| **M1** | Dedicated `SALARY_PAYMENT` event vs structured voucher | CA | A = new event + mapping `Dr 2030 / Cr bank`; B = structured service over the generic engine (no new mapping) | **PENDING** |
| **M2** | Maker-checker roles / authorisation | Mgmt + CA | reuse `voucher.post`/`approve` or a dedicated `payroll.payment.*` permission; who approves | **PENDING** |
| **M3** | Factory attribution | Mgmt | add `factory_id` to batches (and runs) or keep company-level (today: none) | **PENDING** |
| **M4** | Advances & loan recovery | CA | net against net pay (which account) / separate recovery journal / out-of-scope | **PENDING** |
| **M5** | Payment granularity | Mgmt | per run / per-employee batch / consolidated bank file → defines batch↔allocation model | **PENDING** |
| **M6** | Historical 2030 balance handling | CA + finance | reconcile/re-attribute manual payments, or absorb into the C3 opening cutover | **PENDING** |
| **M7** | Payroll mapping confirmation | CA | confirm 6010/2030/2031/2032/2033/2050 unchanged by the control | **PENDING** |
| **M8** | Statutory payment scope | CA + mgmt | same structured mechanism for PF/ESI/PT/TDS (2031–2050) now, or later | **PENDING** |

**Blocking summary:** engine needs **M1 + M2**; **M5** fixes model shape; **M3/M4/M8** scope;
**M7** confirms mapping; **M6** governs history. The reconciliation/ageing reports (post nothing) could
follow **M5** alone, but are held so no treatment is implied.

**On approval**, engineering implements **only** the approved options through the single posting engine
(A-1 gated, maker-checker, idempotent), plus the reconciliation reports and tests T22-1…T22-6.
