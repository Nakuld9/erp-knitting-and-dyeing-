# Stage 8/9 — External Approval & Sign-off Register

Items Stage 8/9 **cannot** self-certify. Nothing here is approved; each blocks a specific gate.
"Blocks": UAT sign-off / Posting (real accounting) / Financial validation / Production.

## A. Employee & management sign-off

| # | Item | Why | Decision-maker | Blocks |
|---|---|---|---|---|
| E1 | Employee participation in the 25 UAT scenarios | Developer-executed UAT is preparation, not acceptance | Factory employees + management | UAT sign-off |
| E2 | UAT acceptance decision + defect triage | Confirms the workflow is usable by staff | Management | Production gate |
| E3 | Physical stock count vs system (opening) | Ground-truth opening quantities/valuation | Management + CA | Financial validation, cutover |

## B. CA / finance approval (unchanged from Stage 7, still open)

| # | Item | Why | Decision-maker | Blocks |
|---|---|---|---|---|
| F1 | GL account mappings per company | Posting fail-closed until mapped | CA | Posting |
| F2 | Opening inventory valuation basis | Sets opening value + downstream COGS | CA + management | Financial validation |
| F3 | Job-work **Direct Expenses vs capitalisation** (freight/charges) | P&L classification + inventory value | CA | Costing accuracy, posting |
| F4 | GST treatment incl. returns | Statutory correctness | CA | Posting |
| F5 | AR/AP & financial opening balances | Opening trial balance | CA + management | Financial validation, cutover |
| F6 | Standard cost sign-off (variance baseline) | Confirms the BOM standard used for variance | CA + production | Variance reporting trust |
| F7 | Opening-voucher & cutover authorisation | Irreversible go-live step | CA + management | Production |

## C. Costing policy decisions (needed for trustworthy actuals)

| # | Item | Why | Decision-maker | Blocks |
|---|---|---|---|---|
| C1 | Treatment of unrecorded actual costs | Today they are flagged/excluded (never defaulted). Confirm this is the accepted policy | CA + production | Financial validation |
| C2 | Overhead/labour allocation basis | Equal/other basis per machine; confirm the driver | CA + production | Full absorbed cost |
| C3 | Whether DyeingJob should ever auto-consume chemicals | Intentionally not automated; needs an explicit, tested business rule if wanted | Production + management | (enhancement only) |
| C4 | Process-loss / rejection accounting treatment | How loss/rejection value is expensed vs absorbed | CA | Financial validation |

## D. External dependencies (from Stage 7, still open)

| # | Item | Decision-maker | Blocks |
|---|---|---|---|
| D1 | Machine supplier API docs + credentials; one-machine pilot | Supplier + management | Manufacturing-stable claim |
| D2 | Production infra sign-off (backups schedule, TLS, monitoring, DB network) | Management + IT | Production |
| D3 | Independent security review (pen test, CVE scan) | Security reviewer | Production |

**No assumption here is an approval.** Engineering can prepare evidence (costing worked
examples, reconciliation output, variance reports, audit exports) to support each decision.
