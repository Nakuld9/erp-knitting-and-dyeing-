# Employee UAT Package — Textile Knitting/Dyeing/Trading ERP (Stage 7H)

**Purpose:** structured User Acceptance Testing for employees. This is **UAT, not a production
launch.** Run on an **isolated UAT database** (SQLite dev DB or a dedicated provisioned DB) seeded
with sample masters. **Do not use real production cutover data, do not post real opening vouchers.**

**How to use:** each scenario has a role, preconditions, steps, expected result, inventory impact,
accounting impact, documents produced, evidence to collect, and pass/fail criteria. Record results
in the defect log (§ end). Where a workflow has no UI screen (Trading returns, operational reports),
use the REST API / the built-in `/docs` console (see `TRADING_RETURNS_REPORTS_FRONTEND.md`) and mark
it **API-verified**.

Legend — Inventory impact: ↑ increases, ↓ decreases, ↔ moves/no net, – none. Accounting: lists the
expected voucher legs (actual account codes come from the company's CA-approved mappings).

---

### S1 — Yarn purchase & GRN
- **Role:** Purchase / Stores. **Pre:** supplier, yarn master, warehouse exist; GRN GL mappings configured.
- **Steps:** Create purchase order → receive GRN → approve.
- **Expected:** GRN approved; yarn stock created at FIFO cost.
- **Inventory:** ↑ yarn (Yarn Store) by received qty. **Accounting:** Dr Inventory, Dr Input GST, Cr Payable.
- **Docs:** GRN. **Evidence:** stock register shows the lot; voucher balanced.
- **Pass/Fail:** stock qty = received; voucher balances; duplicate GRN number rejected.

### S2 — Yarn lot creation & FIFO
- **Role:** Stores. **Pre:** two yarn receipts at different rates.
- **Steps:** Receive lot A (rate r1) then lot B (rate r2); consume part.
- **Expected:** consumption draws lot A first (FIFO).
- **Inventory:** ↓ from oldest lot first. **Accounting:** per consuming document.
- **Evidence:** stock movement register shows FIFO order; valuation = remaining layers.
- **Pass/Fail:** oldest layer consumed first; no negative stock.

### S3 — Direct Yarn Sales
- **Role:** Sales. **Pre:** yarn lots on hand; customer exists; sales mappings configured.
- **Steps:** Create yarn sales order selecting existing lot(s) → dispatch → invoice.
- **Expected:** original supplier lot reference retained (no new lot/Roll ID); FIFO allocation; overselling blocked.
- **Inventory:** ↓ yarn by sold qty. **Accounting:** Dr Receivable, Cr Yarn Sales, Cr Output GST; Dr COGS, Cr Inventory.
- **Docs:** invoice / challan. **Evidence:** invoice line shows original `yarn_lot_id`.
- **Pass/Fail:** overselling rejected; lot reference unchanged; TB balances.

### S4 — Internal knitting
- **Role:** Knitting. **Pre:** yarn on hand; knitting machine (e.g. K-01).
- **Steps:** Create knitting production → consume yarn (FIFO) → record actual wastage → produce greige roll.
- **Expected:** greige roll gets a Roll ID from the authoritative generator; genealogy edge recorded (yarn→roll).
- **Inventory:** ↓ yarn, ↑ greige roll. **Accounting:** yarn issue → WIP/greige per posting matrix.
- **Docs:** production record; roll label (printing). **Evidence:** Roll ID, genealogy edge, stock movement.
- **Pass/Fail:** exactly one Roll ID per roll; wastage recorded; no negative yarn.

### S5 — Outsourced knitting
- **Role:** Knitting / Job-work. **Pre:** knitting vendor; yarn to issue.
- **Steps:** Job-work order → issue yarn to vendor (custody) → receive greige back → record.
- **Expected:** yarn in vendor custody (not double counted); greige received with Roll ID.
- **Inventory:** yarn ↓ from store, ↑ vendor custody; on receipt ↑ greige.
- **Accounting:** GL-neutral custody move; conversion charge per job-work treatment.
- **Evidence:** vendor custody balance; challan; genealogy. **Pass/Fail:** custody not double counted; Roll ID issued once.

### S6 — Greige receipt & roll identity
- **Role:** Stores. **Pre:** S4/S5 produced greige.
- **Steps:** Receive/annotate greige roll.
- **Expected:** physical Roll ID preserved across receipt; no renumbering.
- **Inventory:** ↑ greige warehouse. **Evidence:** same Roll ID pre/post. **Pass/Fail:** identity unchanged.

### S7 — Internal dyeing
- **Role:** Dyeing. **Pre:** greige rolls; dye masters; jet machine.
- **Steps:** Issue greige to dye batch → record dye lot/shade → receive semi-finished → record loss/rejection/reprocess.
- **Expected:** SF received; dye-lot/shade traceable; actual loss captured; cost allocated.
- **Inventory:** ↓ greige, ↑ semi-finished. **Accounting:** greige issue → dyeing WIP → SF per matrix.
- **Evidence:** SF stock; dyed cost/kg report; genealogy (greige→dyed). **Pass/Fail:** SF qty + losses reconcile; cost allocated.

### S8 — Outsourced dyeing
- **Role:** Dyeing / Job-work. **Pre:** dyeing vendor (distinct from finishing vendor).
- **Steps:** Issue greige to dye vendor (custody) → receive SF → record charges.
- **Expected:** vendor custody tracked; SF received with identity; charges posted per treatment.
- **Evidence:** vendor balance; challan. **Pass/Fail:** custody correct; no double count.

### S9 — Different vendors for dyeing and finishing
- **Role:** Job-work. **Pre:** two distinct vendors.
- **Steps:** Dye at vendor D, finish at vendor F.
- **Expected:** separate custody + balances per vendor; correct outstanding material each.
- **Evidence:** per-vendor custody/billing. **Pass/Fail:** balances isolated per vendor.

### S10 — Internal finishing
- **Role:** Finishing. **Pre:** SF rolls.
- **Steps:** Issue SF → finish → receive finished goods → record shrinkage/loss/rejection.
- **Expected:** FG received; **roll identity preserved** through finishing; cost allocated.
- **Inventory:** ↓ SF, ↑ FG. **Accounting:** SF issue → finishing WIP → FG per matrix.
- **Evidence:** FG roll (same identity), genealogy. **Pass/Fail:** identity preserved; losses recorded.

### S11 — Outsourced finishing
- **Role:** Finishing / Job-work. **Pre:** finishing vendor.
- **Steps:** Issue SF to vendor → receive FG → charges.
- **Expected:** custody + FG receipt with identity; charges posted.
- **Evidence:** vendor custody/billing. **Pass/Fail:** custody correct; identity preserved.

### S12 — Vendor custody & partial return
- **Role:** Job-work. **Pre:** material issued to a vendor.
- **Steps:** Partial receipt of processed goods; return unused material.
- **Expected:** partial receipt + unused-return reduce vendor-held balance correctly.
- **Inventory:** vendor custody ↓; store ↑ on return. **Evidence:** custody reconciliation. **Pass/Fail:** balances reconcile; no double count.

### S13 — Trading Fabric purchase & GRN
- **Role:** Trading Purchase. **Pre:** trading SKU; supplier; TRADING_GRN mappings.
- **Steps:** Trading PO → GRN → approve.
- **Expected:** trading stock ↑ aggregate (no roll identity); FIFO cost.
- **Inventory:** ↑ trading fabric (aggregate). **Accounting:** Dr Inventory, Dr Input GST, Cr Payable.
- **Evidence:** trading stock tab; GRN register. **Pass/Fail:** aggregate qty correct; no FabricRoll/YarnLot created.

### S14 — Trading Fabric sales & dispatch
- **Role:** Trading Sales. **Pre:** trading stock; customer; TRADING_DELIVERY mappings.
- **Steps:** Trading SO → dispatch → approve (COGS) → invoice.
- **Expected:** FIFO COGS posted; stock ↓; invoice billed.
- **Inventory:** ↓ trading fabric. **Accounting:** Dr COGS, Cr Inventory; Dr Receivable, Cr Sales, Cr Output GST.
- **Evidence:** dispatch + sales-invoice registers. **Pass/Fail:** COGS = FIFO; TB balances.

### S15 — Trading Fabric purchase return (API-verified)
- **Role:** Trading Purchase (maker) + approver (checker). **Pre:** approved trading GRN with stock on hand; TRADING_PURCHASE_RETURN mappings.
- **Steps (API/`/docs`):** `POST /api/trading/purchase-returns` (partial/full, multi-line) → submit → approve (different user).
- **Expected:** stock reversed (FIFO cost); debit note posted; over-return rejected; maker≠checker enforced; **409 if mappings absent**.
- **Inventory:** ↓ trading fabric by returned qty. **Accounting:** Dr Payable, Cr Inventory, Cr Input GST.
- **Evidence:** purchase-return register; voucher; API responses. **Pass/Fail:** over-return 409; mapping-gate 409; stock + GL correct.

### S16 — Trading Fabric sales return (API-verified)
- **Role:** Trading Sales (maker) + approver (checker). **Pre:** approved dispatch; TRADING_SALES_RETURN mappings.
- **Steps (API/`/docs`):** `POST /api/trading/sales-returns` with disposition RESTOCK vs DAMAGED/REJECTED → submit → approve.
- **Expected:** RESTOCK returns stock (FIFO cost) + reverses COGS; DAMAGED/REJECTED **not** restocked; credit note posts revenue reversal; maker-checker + CA-gate enforced.
- **Inventory:** ↑ trading fabric for RESTOCK only. **Accounting:** Dr Sales Return + Dr Output GST, Cr Receivable; (RESTOCK) Dr Inventory, Cr COGS.
- **Evidence:** sales-return register; voucher. **Pass/Fail:** damaged not restocked; restock reverts COGS; TB balances.

### S17 — Customer invoice & payment
- **Role:** Accounts Receivable. **Pre:** an approved dispatch/invoice.
- **Steps:** Raise invoice (if separate) → record customer receipt.
- **Expected:** receivable reduced on payment.
- **Accounting:** Dr Bank, Cr Receivable. **Evidence:** customer balance; receipt voucher. **Pass/Fail:** balance reduces by payment.

### S18 — Supplier bill & payment
- **Role:** Accounts Payable. **Pre:** approved GRN/bill.
- **Steps:** Record supplier bill → payment.
- **Expected:** payable reduced on payment. **Accounting:** Dr Payable, Cr Bank.
- **Evidence:** supplier balance; payment voucher. **Pass/Fail:** balance reduces by payment.

### S19 — Inventory reconciliation
- **Role:** Stores / Accounts. **Pre:** transactions from S1–S16.
- **Steps:** Run inventory reconciliation (sub-ledger vs GL) per stage incl. trading aggregate.
- **Expected:** sub-ledger value == inventory GL per stage; trading aggregate shows no roll fields.
- **Evidence:** reconciliation report. **Pass/Fail:** no drift; aggregate has no roll/lot columns.

### S20 — Job-work billing & allocation
- **Role:** Job-work / Accounts. **Pre:** job-work issues/receipts with charges.
- **Steps:** Create vendor bill against lots/challans; allocate; apply TDS if applicable.
- **Expected:** charges allocated without duplicate; over-allocation blocked; TDS posted (Dr Input GST / Cr TDS Payable / Cr Payable) and does not touch inventory.
- **Evidence:** job-work billing report; voucher. **Pass/Fail:** no duplicate allocation; TDS correct.

### S21 — GST & ITC reconciliation
- **Role:** Accounts / GST. **Pre:** GSTR-2A/2B sample import file.
- **Steps:** Import 2A/2B → reconcile against purchase register → review ITC defer/reclaim.
- **Expected:** matched/unmatched classified; ITC lifecycle updates. **Note:** statutory **filing is manual** (no live GSP).
- **Evidence:** reconciliation + ITC reports. **Pass/Fail:** matches reconcile; no live-filing claimed.

### S22 — Financial reports
- **Role:** Accounts / Owner. **Pre:** postings from above.
- **Steps:** Run trial balance + financial statements; company-wise and factory-wise.
- **Expected:** TB balances (debits == credits); reports reconcile to vouchers; exports (Excel/PDF) produced.
- **Evidence:** TB; P&L/BS; export files. **Pass/Fail:** TB balanced; factory/company filters correct.

### S23 — Opening stock & cutover rehearsal
- **Role:** Accounts / CA (rehearsal only). **Pre:** opening templates (sample data).
- **Steps:** Load opening stock/financial templates → reconcile → run cutover **preflight + snapshot in rehearsal**. **Do not authorise real opening vouchers.**
- **Expected:** reconciliation pack; immutable snapshot with content hash; hash-chained events.
- **Evidence:** snapshot hash; reconciliation report. **Pass/Fail:** preflight passes on sample; no real voucher posted.

### S24 — Company/factory access restrictions
- **Role:** Admin + two test users. **Pre:** user A (company 1 / factory X), user B (company 2 or factory Y).
- **Steps:** A attempts to read/post in B's company/factory.
- **Expected:** denied (403/422); data not visible across company/factory; `factory.access_all` behaves as designed.
- **Evidence:** denied responses; isolation screenshots. **Pass/Fail:** no cross-company/factory access or data leak.

### S25 — Audit-history review
- **Role:** Admin / Auditor. **Pre:** actions from S1–S24.
- **Steps:** Review audit log for create/approve/post/reverse; filter by company/factory (new Stage 7C columns); inspect before/after + reversal history.
- **Expected:** actor + timestamp + company/factory + action present; posted records show controlled reversal; append-only (no edits).
- **Evidence:** audit export. **Pass/Fail:** key actions logged with attribution; no in-place edits.

---

## UAT instructions

1. Use a dedicated UAT database and the seeded sample masters; never production cutover data.
2. Ensure the company's CA-approved **GL mappings** are configured before posting scenarios; where a
   mapping is intentionally absent, the expected result is a **409 posting-blocked** (that is a pass).
3. For Trading returns and the 12 operational reports, use the REST API or `/docs` (API-verified).
4. Capture evidence (report exports, voucher numbers, screenshots, API responses) per scenario.
5. Log every deviation in the defect log below; triage P0/P1/P2/P3.

## Defect log template

| # | Date | Scenario | Role/User | Severity (P0–P3) | Steps to reproduce | Expected | Actual | Evidence ref | Status | Owner | Resolution |
|---|------|----------|-----------|------------------|--------------------|----------|--------|--------------|--------|-------|------------|
| 1 | | | | | | | | | Open | | |

Severity guide: **P0** data integrity/security/cannot proceed · **P1** blocks the scenario, workaround hard · **P2** works with workaround · **P3** cosmetic/enhancement.

---

## Annex — Stage 8A developer-executed status (NOT employee acceptance)

No factory employees participated in this session, so the scenarios below are **developer-executed
UAT preparation** validated by automated tests on isolated test databases. This is **not**
employee acceptance (E1/E2 in `STAGE8_9_DECISION_REGISTER.md` remain open). "Covered by" names the
automated suite(s) that exercise the scenario; all named suites are green in the Stage 8/9
regression (see `STAGE8_9_UAT_COSTING_REPORT.md`).

| # | Scenario | Dev-exec status | Covered by |
|---|---|---|---|
| S1 | Yarn purchase & GRN | PASS (dev) | test_e2e_grey_to_dyed_sales, test_stage2_knitting, trading/purchase suites |
| S2 | Yarn lot & FIFO | PASS (dev) | inventory/FIFO suites, test_e2e |
| S3 | Direct Yarn Sales | PASS (dev) | test_yarn_sales*, yarn_sales_pg_concurrency |
| S4 | Internal knitting | PASS (dev) | test_stage2_knitting, test_e2e, test_stage8_9_acceptance |
| S5 | Outsourced knitting / job work | PASS (dev) | test_jobwork*, custody/receipts |
| S6 | Greige receipt & roll identity | PASS (dev) | roll identity/genealogy suites, test_e2e |
| S7 | Internal dyeing | PASS (dev) | test_dyeing_cost, test_dyeing_api, test_e2e |
| S8 | Outsourced dyeing | PASS (dev) | test_dyeing_cost (JOBWORK mode), jobwork suites |
| S9 | Distinct dye/finish vendors | PASS (dev) | jobwork billing/custody suites |
| S10 | Internal finishing | PASS (dev) | test_finishing_transfer, quality suites |
| S11 | Outsourced finishing | PASS (dev) | jobwork billing + finishing suites |
| S12 | Vendor custody & partial return | PASS (dev) | test_jobwork_custody, test_jobwork_receipts |
| S13 | Trading purchase & GRN | PASS (dev) | test_trading_purchase*, trading PG concurrency |
| S14 | Trading sales & dispatch | PASS (dev) | test_trading_dispatch*, test_trading_sales* |
| S15 | Trading purchase return (API) | PASS (dev, API) | test_trading_returns*, returns PG concurrency |
| S16 | Trading sales return (API) | PASS (dev, API) | test_trading_returns* |
| S17 | Customer invoice & payment | PASS (dev) | accounting/AR suites, test_e2e dispatch→COGS |
| S18 | Supplier bill & payment | PASS (dev) | accounting/AP suites |
| S19 | Inventory reconciliation | PASS (dev) | stock/production reconciliation in test_e2e, test_stage8_9_acceptance |
| S20 | Job-work billing & allocation | PASS (dev) | test_jobwork_billing, test_jobwork_billing_hardening |
| S21 | GST & ITC reconciliation | PASS (dev) | test_gst*, gst_itc PG concurrency |
| S22 | Financial reports | PASS (dev) | trial_balance / reports suites |
| S23 | Opening stock & cutover rehearsal | PASS (dev, rehearsal) | opening P1–P7 suites (no real voucher posted) |
| S24 | Company/factory access restriction | PASS (dev) | test_tenancy*, test_costing_by_factory, company_db_routing |
| S25 | Audit-history review | PASS (dev) | test_audit_attribution + audit coverage in domain suites |

**Note on verdict:** "PASS (dev)" means the automated workflow passed; it is not a substitute for
employee UAT sign-off or CA/finance validation.
