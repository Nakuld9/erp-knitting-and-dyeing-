# Stage 18 — CA / Management Decision Register (M1–M8)

**Branch:** feat/multi-company-production-ready · **Base commit:** 2599c6b · **Date:** 2026-12-24

## Approval evidence

Reviewed `STAGE12_CA_AND_MANAGEMENT_DECISIONS.md`, `STAGE12_*`, CFO reports. **No written approval
exists for any salary-payment decision.** Stage 12 records **"All decisions M1–M8 are UNANSWERED."**
No signature, approval reference or policy version is on file. No approval is assumed or invented.

## M1–M8 tracker

| ID | Decision | Owner | What is needed | Status |
|----|----------|-------|----------------|--------|
| **M1** | **Dedicated `SALARY_PAYMENT` event vs structured voucher** | CA | choose A (new event + mapping `Dr 2030 / Cr bank`) or B (structured service over the generic engine, no new mapping) | **PENDING** |
| **M2** | **Maker-checker roles / authorisation** | Management + CA | reuse `voucher.post`/`voucher.approve` or a dedicated `payroll.payment.*` permission; who approves | **PENDING** |
| **M3** | **Factory attribution** | Management | add `factory_id` to batches (and runs) or keep company-level (today: no factory on payroll) | **PENDING** |
| **M4** | **Advances & loan recovery** | CA | net against net pay (which account) vs separate recovery journal vs out-of-scope | **PENDING** |
| **M5** | **Payment granularity** | Management | per run / per-employee batch / consolidated bank file → defines batch↔allocation model | **PENDING** |
| **M6** | **Historical 2030 balance handling** | CA + finance | reconcile/re-attribute manual payments, or absorb into C3 opening cutover | **PENDING** |
| **M7** | **Payroll mapping confirmation** | CA | confirm the 6010/2030/2031/2032/2033/2050 mappings are unchanged by the control | **PENDING** |
| **M8** | **Statutory payment scope** | CA + management | same structured mechanism for PF/ESI/PT/TDS (2031-2050) now, or later | **PENDING** |

## Consequence

Because **M1–M8 are all PENDING**, Stage 18 performs **no code, GL mapping, payroll-accounting or
posting change**. It delivers the read-only 2030 audit, control design, historical-reconciliation
requirements, this register, a test/acceptance plan, and a CFO handover.

**Blocking decisions for implementation:** the payment engine needs at least **M1** (event vs voucher)
and **M2** (authorisation) in writing before any build; **M5** defines the model shape; **M3/M4/M8**
scope it; **M7** confirms the mapping is untouched; **M6** governs history. The reconciliation reports
(which post nothing) could be built after **M5** alone, but even those wait so no treatment is implied
before sign-off.

## What "approval supplied" would unlock (not the case today)

A signed register with explicit M1–M8 choices would let engineering implement **only** the approved
options (`STAGE18_PAYROLL_PAYMENT_CONTROL_DESIGN.md`), record the approval reference + policy version,
add a migration only if genuinely required, keep the A-1 gate default-OFF, enable no real company, and
post no real entries — per `STAGE18_PAYROLL_ACCEPTANCE_TEST_PLAN.md`.
