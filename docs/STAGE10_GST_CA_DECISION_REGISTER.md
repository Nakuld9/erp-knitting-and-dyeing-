# Stage 10 — GST / Statutory-Policy CA Decision Register

**Branch:** feat/multi-company-production-ready · **Base commit:** 6e9a45a · **Date:** 2026-12-23

Stage 10 implemented the **mechanics** of multi-GSTIN (multiple registrations, selection, snapshot,
intra/inter from the selected registration's state, numbering, reporting, lifecycle). It deliberately
made **no statutory-policy decision**. The items below require **CA approval** before the system is
represented as statutorily compliant. Engineering will implement configuration + validation for each
once the policy is approved; it will not decide them.

| # | Decision | Current system behaviour (mechanics only) | CA decision required |
|---|----------|-------------------------------------------|----------------------|
| G1 | **GST rates** | Taken from the configured `TaxCode` (cgst/sgst/igst %). Test fixtures use illustrative rates. | Approve the rate masters / tax codes per item. ☐ |
| G2 | **HSN / SAC classification** | Not auto-assigned. | Approve HSN/SAC per product and the mapping source. ☐ |
| G3 | **Place-of-supply rule** | Existing rule = **same state ⇒ intra (CGST+SGST), else inter (IGST)**, seller state from the selected registration. Fail-closed if a state is missing. | Approve this rule and all special cases (e.g. exports/SEZ, bill-to/ship-to, services place-of-supply). ☐ |
| G4 | **Reverse charge (RCM)** | RCM self-assessment posting exists (unchanged); applicability is not auto-determined. | Approve which inward supplies attract RCM. ☐ |
| G5 | **ITC eligibility** | ITC lifecycle exists (unchanged); eligibility is not auto-determined. | Approve ITC eligibility/blocked-credit rules. ☐ |
| G6 | **Exemptions / nil-rated / zero-rated** | Not auto-classified. | Approve exempt/nil/zero-rated treatment per item. ☐ |
| G7 | **E-invoice applicability (IRN)** | Models carry GSTIN fields; IRN generation is not driven by an applicability threshold. | Approve the turnover threshold / applicability and the IRP integration policy. ☐ |
| G8 | **E-way-bill applicability** | Not auto-determined. | Approve value/distance thresholds and generation policy. ☐ |
| G9 | **Which GSTIN applies to a given supply** | The user selects the registration; validation ensures it is active/owned/effective. Auto-resolution by state is available (`resolve_for_state`) but not forced. | Approve whether selection is manual, auto-by-state, or auto-by-branch, and the rule for multi-state supplies. ☐ |
| G10 | **GSTIN-wise return filing (GSTR-1/3B per registration)** | Reporting can be scoped per GSTIN (`sales_register`, `gstin_summary`); return **filing** is not automated. | Approve per-GSTIN return mapping and filing process. ☐ |

## Deferred engineering (reuses the Stage 10 pattern, pending the above)

These are mechanics, not policy, but are listed so they are not mistaken for done:

- Purchase/GRN **recipient-GSTIN** selection + snapshot (same `validate_selection` + snapshot pattern).
- Trading-invoice and yarn-sales GSTIN selection.
- Credit-/debit-note GSTIN linkage (currently included only in the consolidated register).
- E-invoice / e-way-bill GSTIN plumbing driven by the approved applicability (G7/G8).

## Status

All decisions **G1–G10 are UNANSWERED** as of this commit. Until they are approved, Stage 10 provides
multi-GSTIN **mechanics and configuration** only and must **not** be represented as statutory
compliance or production-ready. No GST rate, HSN, place-of-supply rule, RCM, ITC, exemption or
e-invoice/e-way policy was invented or changed by Stage 10.
