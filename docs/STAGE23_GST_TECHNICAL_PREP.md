# Stage 23 — GST Technical Preparation (read-only)

**Branch:** feat/multi-company-production-ready · **Base commit:** 95abd0d · **Date:** 2026-12-24
**Scope:** audit of existing GST workflows and multi-GSTIN coverage, a workflow + statutory-reporting
**gap matrix**, data templates for CA completion, and reconciliation test plans. **No tax rate, HSN/SAC
classification, RCM applicability, ITC eligibility or GSTIN-selection policy invented.** Decisions
**G1–G10** remain open (`STAGE23_G1_G10_DECISION_REGISTER.md`). Builds on Stage 10 and Stage 14.

---

## 1. Existing GST workflow audit (verified in code)

| Area | State today | Source |
|------|-------------|--------|
| Multi-GSTIN registrations | Multiple registrations per company; effective-dated; validated active/owned/effective; `resolve_for_state` available (not forced) | `gst_registration.py` (S10) |
| GSTIN selection + **snapshot** on documents | Wired into **4 workflows**: sales invoice, GRN, trading GRN, credit/debit notes — GSTIN captured + validated + snapshotted | S14 (`models/commercial.py` snapshot cols) |
| Place of supply | same-state ⇒ intra (CGST+SGST) else inter (IGST); seller state from selected registration; fail-closed | `services/tax.py` |
| ITC lifecycle | import (GSTR-2B), reconcile, ITC eligibility lifecycle, **cross-utilisation** (CGST/SGST/IGST rules), ledger recon | `gst_portal/` (itc, reconcile, utilisation, ledger_recon) |
| RCM | self-assessment posting exists (gated); applicability not auto-determined | posting rules + `gst_portal` |
| Reporting | `sales_register`, `gstin_summary` (per-GSTIN scopable); GSTR-1/3B **filing not automated** | `gst_portal/reports.py` |
| Posting control | every GST voucher (RCM, ITC adjustment, cross-utilisation) routes through the single A-1-gated engine — **gate-OFF proven in Stage 20** | — |

---

## 2. GST workflow & statutory reporting **gap matrix**

| # | Gap | Detail (verified) | Decision | Build after approval |
|---|-----|-------------------|----------|----------------------|
| **GAP-1** | **Trading-returns GSTIN snapshot** | `trading_returns.py` computes GST (`_gst`) but captures **no GSTIN snapshot** (purchase/sales return documents). S14 snapshotting did not extend to returns. | G9 | add GSTIN selection + snapshot cols to trading purchase/sales returns |
| **GAP-2** | **Intercompany GSTIN** | `intercompany_saga` computes GST via `compute_gst`/`resolve_intra_state` but records **no seller/buyer GSTIN snapshot** on either leg; place-of-supply uses company state, not a selected registration | G3, G9 | capture both registrations + POS on each leg |
| **GAP-3** | **E-invoice (IRN)** | models carry GSTIN fields; **no IRN generation** driven by an applicability threshold; no IRP integration | G7 | threshold + IRP integration (policy first) |
| **GAP-4** | **E-way bill** | **not generated**; no value/distance threshold logic | G8 | thresholds + EWB generation (policy first) |
| **GAP-5** | **GSTIN-wise return filing** | per-GSTIN reporting exists; **GSTR-1/3B filing not automated**; no per-GSTIN return mapping | G10 | per-GSTIN return mapping + filing workflow |
| **GAP-6** | **HSN/SAC & rate masters** | rates come from configured `TaxCode`; HSN/SAC **not auto-assigned** | G1, G2 | populate masters from CA templates (§3) |
| **GAP-7** | RCM / ITC eligibility auto-determination | applicability + eligibility **not auto-determined** (manual) | G4, G5 | rule tables once approved |

None of these are defects in posting control — they are **feature/classification gaps** requiring CA
tax-policy input. The posting that each would eventually produce is already A-1-gated.

---

## 3. Data templates for CA completion

- `STAGE23_HSN_SAC_TEMPLATE.csv` — HSN/SAC per product + mapping source (**G2**).
- `STAGE23_GST_RATE_TEMPLATE.csv` — GST rate per HSN/SAC / item, with RCM + ITC-eligibility flags
  (**G1/G4/G5**).

CA completes these; **the system invents no rate, classification, RCM flag or ITC eligibility.**
Populating masters is configuration, not an accounting change.

---

## 4. Reconciliation test plans (specifications)

| Plan | Reconciles | Key assertions | Status |
|------|-----------|----------------|--------|
| TP-ITC | GSTR-2B import vs books ITC | matched/unmatched/excess; ITC eligibility lifecycle; **A-1 gate on any ITC posting** (proven S20) | ITC lifecycle tested; **eligibility rules pending G5** |
| TP-RCM | inward RCM self-assessment vs liability | RCM posted = liability recognised; gate-OFF refusal | posting tested; **applicability pending G4** |
| TP-PURCHASE-REG | purchase register vs 2B vs GL input-tax | totals tie by GSTIN/period | reporting exists; **HSN/rate pending G1/G2** |
| TP-SALES-REG | sales register vs GL output-tax by GSTIN | per-GSTIN totals tie; POS correct | reporting exists; **POS special cases pending G3** |
| TP-GSTIN-RECON | per-GSTIN ledger (cash/credit) vs portal | balances tie per registration | ledger_recon exists; **filing pending G10** |

Each plan that depends on a G-decision is a **specification** until that decision is approved; the
posting-control portions (A-1 gate) are already verified.

---

## 5. Unresolved decisions

**G1–G10 — all PENDING.** See `STAGE23_G1_G10_DECISION_REGISTER.md`.

## 6. Safety

Read-only audit, matrix, templates and test specs. No tax rate / HSN-SAC / RCM / ITC / GSTIN-selection
policy invented or changed; no posting executed; A-1 gates OFF; main untouched. Not a production-
readiness claim.
