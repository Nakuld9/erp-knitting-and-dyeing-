# Stage 15 — Remaining Gaps

**Branch:** feat/multi-company-production-ready · **Base commit:** 659c406 · **Date:** 2026-12-24

## 1. Closed in Stage 15

- **PostgreSQL verification EXECUTED** (PG 16.16): migration round-trip (0040/0041/0042), gate-OFF
  second-connection no-committed-write, concurrent posting vs disable, reversal, registration
  uniqueness/lifecycle, cross-company isolation, concurrent GSTIN selection, snapshot persistence —
  **all PASS**. (Fixed a migration-downgrade defect found during this.)
- **Trading sales** and **direct yarn sales** full-chain post + immutable snapshot — tested.
- **Recipient-GSTIN-wise purchase register** — implemented + tested.
- Registration validation (inactive / expired / wrong-company / wrong-state) across these paths.

## 2. Remaining gaps (honest)

| Gap | Status | Note |
|-----|--------|------|
| **Trading returns GSTIN linkage** | **Not implemented** | returns reverse the original voucher; a return-level GSTIN snapshot is not stored. Linkage is inherited from the original document. |
| **Intercompany GSTIN selection** | **Not implemented (audited)** | `intercompany`/`intercompany_saga` legs do not select a per-company registration; existing behaviour unchanged; no tax treatment invented. |
| **E-invoice / e-way GSTIN plumbing** | **Not implemented** | IRN/e-way *applicability* is CA decision G7/G8. |
| **Auto GSTIN resolution on documents** | **Available, not enforced** | `resolve_for_state` exists; documents take an explicit `gst_registration_id`. Manual-vs-auto is CA decision G9. |
| **Debit-note recipient-GSTIN register scoping** | **Partial** | `purchase_register` scopes GRNs by recipient GSTIN; debit notes are consolidated-only. |
| **Multi-node / replica PG behaviour** | **NOT RUN** | verification used a single local PG 16 database; replica/failover not exercised. |

## 3. Pending CA decisions (G1–G10)

**All remain UNANSWERED** (`docs/STAGE10_GST_CA_DECISION_REGISTER.md`): GST rates (G1), HSN/SAC (G2),
place-of-supply beyond same-state (G3), RCM (G4), ITC eligibility (G5), exemptions (G6), e-invoice
(G7), e-way (G8), GSTIN-selection policy (G9), per-GSTIN return filing (G10). Stage 15 adds **test
evidence and reporting mechanics only** — no statutory-policy decision.

## 4. Safety

No GL mapping / GST rate / policy / opening balance / inventory valuation changed or invented; A-1
gate unchanged and all real-company gates OFF; no real postings; no company enabled; migration
**upgrades** unchanged (only **downgrades** corrected); `allow_multiple_gstin` default preserved;
fail-closed validation not weakened; protected files untouched; main untouched. **Not a
production-readiness claim.**
