# Stage 14 — Remaining Gaps

**Branch:** feat/multi-company-production-ready · **Base commit:** 646b127 · **Date:** 2026-12-24

## 1. Implemented in Stage 14

GSTIN selection + validation + immutable snapshot for: trading sales invoice, direct yarn sales
invoice, chemical purchase GRN, trading purchase GRN, sales credit note, purchase debit note. Shared
fail-closed helper; reporting consistency for credit notes. Backward compatible.

## 2. Remaining gaps (honest)

| Gap | Status | Note |
|-----|--------|------|
| **Trading/yarn sales full-chain post + snapshot test** | **Validated at create + unit, not full-chain** | `create_*_invoice` validation is tested; the posting-time snapshot uses the same shared helper proven end-to-end for credit notes/GRN. A full dispatch→invoice→post test is deferred (heavy fixture). |
| **Trading returns GSTIN linkage** | **Not implemented** | `trading_returns` (purchase/sales return) posts + reverses; a return should inherit the original document's GSTIN. Deferred. |
| **Intercompany GSTIN** | **Not implemented** | `intercompany`/`intercompany_saga` span two company DBs; each leg's GSTIN selection deferred. |
| **E-invoice / e-way GSTIN plumbing** | **Not implemented** | Models carry GSTIN strings; IRN/e-way **applicability** is a CA/statutory decision (G7/G8), not implemented. |
| **Auto-resolution by state/branch on documents** | **Available, not enforced** | `resolve_for_state` exists; documents currently take an explicit `gst_registration_id`. Whether selection is manual vs auto is CA decision **G9**. |
| **PostgreSQL verification** | **NOT RUN** | No cluster here; see `STAGE14_POSTGRESQL_VERIFICATION_REPORT.md` (PG-A…PG-E + commands). Most material gap for a production claim. |
| **Purchase/debit-note intra-inter register rows** | **Partial** | `sales_register` (outward) covers invoices + credit notes with seller snapshot. `purchase_register` still uses company state for GRNs; a recipient-GSTIN-wise purchase register is deferred. |

## 3. Unresolved CA decisions (pending — G1–G10)

All of `docs/STAGE10_GST_CA_DECISION_REGISTER.md` remain **UNANSWERED**: GST rates (G1), HSN/SAC (G2),
place-of-supply beyond same-state (G3), RCM (G4), ITC eligibility (G5), exemptions (G6), e-invoice
(G7), e-way (G8), GSTIN-selection policy (G9), per-GSTIN return filing (G10). Stage 14 implements
**selection mechanics only** and makes **no** statutory-policy decision.

## 4. Safety

No GL mapping / GST rate / policy / opening balance / inventory valuation changed; A-1 gate unchanged
and all real-company gates OFF; no real postings; no company enabled; H1/C3 untouched; main untouched;
protected files untouched. **Not a statutory-compliance or production-readiness claim.**
