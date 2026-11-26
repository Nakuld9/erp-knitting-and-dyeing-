# Stage 7 — External Approval & Dependency Register

Things the implementation **cannot** decide. None of these is marked approved; each is an open
dependency. "Blocks" = the gate it stands in front of: **UAT** / **Posting** (real accounting) /
**Pilot** (machine) / **Production** (go-live).

## A. CA (Chartered Accountant) decisions

| # | Decision required | Why it matters | Evidence engineering can prepare | Decision-maker | Blocks |
|---|---|---|---|---|---|
| CA1 | Opening inventory valuation basis (yarn, greige, SF, FG, trading) | Sets opening stock value and all downstream COGS | Valuation schedule per item/lot from opening templates | CA + management | Posting, Production (not UAT rehearsal) |
| CA2 | Company GL account mappings (`TRADING_GRN`, `TRADING_DELIVERY`, `TRADING_*_RETURN`, manufacturing, yarn sales) | Posting is fail-closed until mapped; wrong mapping mis-states accounts | Event→account mapping sheet for sign-off | CA | Posting of affected flows |
| CA3 | Job-work accounting & **Direct Expenses** treatment (conversion, TDS) | P&L classification + TDS compliance | Current posting matrix + sample vouchers | CA | Job-work posting |
| CA4 | Job-work **freight / charge capitalisation** policy | Capitalise into inventory vs expense | Options + numeric impact example | CA | Job-work costing accuracy |
| CA5 | Trading Fabric **return GST** treatment (debit/credit note, intra/inter, time of supply) | GST correctness on returns | Worked examples from the returns engine | CA | Return posting |
| CA6 | Inventory & WIP **account mappings** per stage | Correct inventory/WIP classification | Posting matrix extract | CA | Posting |
| CA7 | AR/AP & **financial opening balances** | Opening trial balance correctness | Opening financial templates + reconciliation | CA + management | Cutover, Production |
| CA8 | Fixed assets & **depreciation** (opening WDV, method) | Asset accounting correctness | Asset register schema + sample | CA | FA accounting |
| CA9 | GST/ITC statutory treatment (ITC eligibility, **ITC-04**, RCM where applicable) | Statutory compliance | ITC reconciliation output + ITC-04 status note | CA | Statutory filing (manual today) |
| CA10 | **Audit-trail compliance** review (Companies Act 2013 s.128; Accounts Rules 2014 r.3(1): audit trail + daily backup) | Legal requirement; note the tamper-evidence (not tamper-proof) limitation and historical attribution gaps | `docs/AUDIT_TRAIL_COMPLIANCE_NOTE.md` + audit export + backup drill output | CA + legal | Production sign-off |
| CA11 | Final **cutover & opening-voucher authorisation** | Irreversible go-live step | Cutover preflight + snapshot + reconciliation pack | CA + management | Production |

## B. Supplier (machine cloud) dependencies

| # | Dependency | Why | Evidence engineering can prepare | Owner | Blocks |
|---|---|---|---|---|---|
| SUP1 | Machine supplier **API documentation** (endpoints, payloads, units, timestamps) | Can't build the connector without the real contract | Integration spec skeleton (`MACHINE_PILOT_READINESS.md`) | Supplier | Pilot, Production (manufacturing-stable) |
| SUP2 | API **base URL + environments** (test/prod) | Connect safely to a test env first | — | Supplier | Pilot |
| SUP3 | **Authentication** method + secure credentials | Secure connection | Credential handling design (secrets, not DB) | Supplier + management | Pilot |
| SUP4 | **Machine & scale identifiers** | Machine↔factory mapping | Mapping table design | Supplier | Pilot |
| SUP5 | **Event cadence / transport** (webhook/polling/streaming), ordering, retry, backfill | Reliable, idempotent ingestion + outage recovery | Idempotency + stale-detection already in place | Supplier | Pilot |
| SUP6 | **Hardware & scale accuracy / calibration** spec | Reconciliation tolerance | Pilot acceptance criteria (±tolerance) | Supplier | Pilot |

## C. Management decisions

| # | Decision | Why | Evidence engineering can prepare | Owner | Blocks |
|---|---|---|---|---|---|
| MG1 | **Employee UAT participants** + schedule | Run the UAT package | `docs/EMPLOYEE_UAT_PACKAGE.md` | Management | UAT |
| MG2 | **UAT acceptance** criteria & sign-off | Decide UAT passed | Scenario pass/fail + defect log | Management | Production gate |
| MG3 | **Physical stock count** (opening) | Ground-truth opening quantities | Opening-stock reconciliation templates | Management + CA | Cutover |
| MG4 | **Production environment** approval (infra, backups, TLS, monitoring, DB access) | Operational readiness | `docs/SECURITY_AND_OPS_READINESS.md` checklist | Management + IT | Production |
| MG5 | **Final go-live authorisation** | Point of no return | Full Stage 7 report + readiness pack | Management + CA | Production |
| MG6 | Pilot machine/factory + confirming **supervisors** + weight **tolerance** | Run the one-machine pilot | Pilot plan (`MACHINE_PILOT_READINESS.md`) | Management | Pilot |

**No assumption in this register is to be treated as an approved policy.** Engineering can prepare
the listed evidence on request; the decisions remain with the named parties.
