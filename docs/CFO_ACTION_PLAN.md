# CFO Action Plan

Prioritised corrections from the CFO review. **No code was changed in this review.** Nothing below is
authorised yet — the user/management must review and authorise before implementation. Items are
sequenced so nothing changes accounting policy without CA approval.

Legend — Owner: DEV (developer) · CA · MGMT (management) · CTRL (controller). Approval: whose sign-off
is required first. Blocks: Pilot / Posting / Production.

## P0 — before ANY live accounting posting

| ID | Action | Owner | Approval | Depends on | Blocks | Done = |
|---|---|---|---|---|---|---|
| A-1 | Add a company-level **posting-enabled gate** (off by default) so NO event posts until explicitly enabled per company; keep trading/yarn fail-closed as-is | DEV | CA+MGMT to enable | — | Posting | Gate off by default; test proves posting refused when off; enabled only post-sign-off |
| A-2 | Obtain **CA sign-off** on the GL mapping pack (§2 defaults + §3 trading/yarn accounts) | CA | CA | pack (done) | Posting | Signed sheet returned; mappings configured per company |
| A-3 | Decide & configure **conversion-accrual (2020) treatment** (absorption contra OR accrual+clearing) + build the monthly clearing posting & reconciliation report (F-COST-1/F-GL-2) | CA→DEV | CA | A-2 | Correct P&L/BS | 2020 reconciles monthly; test asserts no double-count |
| A-4 | **Opening valuation**: physical count + CA valuation basis + reconcile + cutover snapshot (rehearsed in Stage 6F; do it for real) | MGMT+CA | CA+MGMT | — | Cutover | Opening TB signed; snapshot taken |

## P1 — before production go-live

| ID | Action | Owner | Approval | Blocks |
|---|---|---|---|---|
| A-5 | **Employee UAT** of the 25 scenarios with sign-off (not developer-executed) | MGMT | MGMT | Production |
| A-6 | Confirm **tax policy**: GST rates, place-of-supply, **RCM applicability**, **ITC eligibility**, return-GST treatment; keep e-filing manual (GSP off) or engage a GSP | CA | CA | Statutory |
| A-7 | **Audit-trail & backup** adequacy review (Companies Act s.128 / Rules r.3(1)); implement scheduled daily backups + retention + restore rehearsal; least-privilege DB access | CA+IT | CA+MGMT | Production |
| A-8 | Confirm F-GL-3 (**purchase-debit-note inventory** account) and INTERCOMPANY control-account mapping populated/approved | CA | CA | Posting of those flows |
| A-9 | **Cash-flow statement format** (direct/indirect) + statutory presentation review | CA | CA | Statutory reporting |

## P2 — important, schedulable (no accounting-policy change)

| ID | Action | Owner | Blocks |
|---|---|---|---|
| A-10 | Build a **consolidated standard-vs-actual variance dashboard** across stages (per product/factory/period) | DEV | — (reporting) |
| A-11 | Optional **manufactured-COGS / product-line split** for profitability (reporting only; keep 5150 as control) | DEV+CTRL | — |
| A-12 | **Factory-wise P&L** (extend existing factory costing to a full factory income statement) | DEV | — |
| A-13 | UI for **trading returns + operational reports** (currently API-only; needs the protected frontend — separate authorisation) | DEV | operational usability |

## P3 — enhancements

| ID | Action | Owner |
|---|---|---|
| A-14 | Live GSP/ASP e-filing integration (GSTR-1/3B) | DEV+CA |
| A-15 | Machine-telemetry-driven conversion time (pilot-dependent; Stage 7E) | DEV+supplier |
| A-16 | Segregation-of-duties role hardening on vouchers/masters | DEV+CTRL |

## Dependencies (critical path to live posting)
```
A-2 (CA signs mappings) ─┬─> A-3 (conversion treatment) ─┐
A-1 (posting gate)       ─┘                               ├─> enable posting (per company)
A-4 (opening valuation + cutover) ───────────────────────┘
A-5 (employee UAT) + A-6/A-7 (tax + audit/backup) ─> production go-live
```

## What is safe to implement now (no policy change, no real posting)
- A-1 posting-enabled gate (default off) — a **control that only restricts**, never changes a mapping.
- A-10/A-11/A-12 reporting additions (read-only).
- A reconciliation **report** for the 2020 accrual (read-only) ahead of A-3's posting change.

All implementation must: follow approved accounting policy, preserve the existing costing
architecture (no duplicate engines), include automated tests, preserve audit trails and company/
factory isolation, use isolated test data (no real postings), and be documented. **Await the user's
authorisation before starting any of the above.**
