# Stage 23 — GST CA Decision Register (G1–G10)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
Carries forward the Stage 10 register unchanged. **No tax decision may be assumed or invented.**

| # | Decision | State today | CA to approve | Status |
|---|----------|-------------|---------------|--------|
| **G1** | GST rates | from configured `TaxCode`; fixtures use illustrative rates | approve rate masters / tax codes per item | **PENDING** |
| **G2** | HSN/SAC classification | not auto-assigned | approve HSN/SAC per product + mapping source | **PENDING** |
| **G3** | Place-of-supply rule | same-state⇒intra else inter; seller state from selected registration; fail-closed | approve rule + special cases (exports/SEZ, bill-to/ship-to, services) | **PENDING** |
| **G4** | Reverse charge (RCM) | self-assessment posting exists; applicability not auto-determined | approve which inward supplies attract RCM | **PENDING** |
| **G5** | ITC eligibility | lifecycle exists; eligibility not auto-determined | approve eligibility / blocked-credit rules | **PENDING** |
| **G6** | Exemptions / nil / zero-rated | not auto-classified | approve treatment per item | **PENDING** |
| **G7** | E-invoice (IRN) applicability | GSTIN fields present; no IRN generation | approve threshold + IRP integration policy | **PENDING** |
| **G8** | E-way-bill applicability | not auto-determined | approve value/distance thresholds + policy | **PENDING** |
| **G9** | Which GSTIN applies to a supply | manual selection validated; `resolve_for_state` available not forced | approve manual / auto-by-state / auto-by-branch + multi-state rule | **PENDING** |
| **G10** | GSTIN-wise return filing (GSTR-1/3B) | per-GSTIN reporting exists; filing not automated | approve per-GSTIN return mapping + filing process | **PENDING** |

**Mapping to Stage 23 gaps:** G9→GAP-1/GAP-2 (trading-returns & intercompany GSTIN snapshot),
G3→GAP-2 (POS on intercompany), G7→GAP-3 (IRN), G8→GAP-4 (EWB), G10→GAP-5 (filing),
G1/G2→GAP-6 (masters), G4/G5→GAP-7 (RCM/ITC auto-determination).

**On approval**, engineering implements **only** the approved options; every resulting posting remains
A-1 gated.
