# Cover Note — GL Mapping Approval Pack (for the Chartered Accountant)

**To:** [CA name / firm] **From:** [Your name], [Company name] **Date:** ____________
**Re:** Chart-of-accounts posting mappings for the new ERP — review and sign-off requested

Dear [CA name],

We are preparing our knitting / dyeing / trading ERP for controlled use. Before any real
accounting entries are posted, we need your review and sign-off on **which ledger account each
business event posts to**. The system is deliberately built **fail-closed**: for the trading and
direct-yarn-sale flows it will **refuse to post** until you confirm the accounts, so nothing can be
booked to a wrong or assumed account in the meantime.

## What is attached (2 sheets)

1. **GL Mapping Evidence Sheet** (`CA_GL_MAPPING_EVIDENCE.md`) — every posting event, the ledger
   "slots" it uses, and the account currently configured. It separates:
   - **§2 developer-set defaults** — please **confirm or correct** each; and
   - **§3 fail-closed events** (trading fabric + direct yarn sales) — these have **no default** and
     need you to **supply the account codes** before those flows can post.
2. **Worked Examples Sheet** (`CA_GL_WORKED_EXAMPLES.md`) — a sample **balanced voucher** for each
   event (the manufacturing examples are the system's actual output on test data), so you can see
   the debit/credit effect of each mapping before approving it.

## The decisions we specifically need from you

- **Confirm the standard account mappings** in §2 (or give us the correct codes).
- **Supply the trading & yarn-sale accounts** in §3 — we recommend **separate** revenue / COGS /
  inventory accounts so trading and yarn-sale results don't mix with manufactured fabric. Please
  tell us whether to reuse existing codes or open new ledgers, and give the codes.
- **Policy confirmations** (these change how cost flows to the P&L / balance sheet):
  1. **Conversion cost capitalisation** — recorded knitting/dyeing conversion is currently
     *capitalised into inventory* (via Expenses Payable), not expensed. Is this correct?
  2. **Job-work charges** — treat vendor processing/freight as *Direct Expenses* or *capitalise*
     into inventory value?
  3. **GST treatment on sales/purchase returns** (credit/debit notes) — confirm the treatment.
  4. **Purchase debit note** — which inventory account a debit note should relieve.
  5. **Opening inventory valuation basis** and **opening financial balances** (separate schedules
     to follow) — these drive opening stock value and all later cost of goods sold.
- **Audit-trail & backup adequacy** under Companies Act 2013 s.128 and Accounts Rules 2014 r.3(1)
  — a short technical note (`AUDIT_TRAIL_COMPLIANCE_NOTE.md`) is available on request.

## How to respond

- Mark each row in the Mapping Evidence Sheet (write the account in the **"CA account"** column, or
  tick to confirm), initial each section's **sign-off block**, and note any per-company exceptions.
- Return the marked-up sheet (or your corrections in any format) and we will configure the accounts
  exactly as approved.

## What this is / isn't

- These sheets are a **draft for your review** — nothing in them is approved, and no amount shown is
  a real posting. The manufacturing figures are illustrative test data.
- Until you sign off and the §3 accounts are set, **real posting for the affected flows stays
  disabled**. We will not enable live accounting, post opening balances, or go to production without
  your approval.

We're happy to walk through any event or produce additional worked examples (specific transactions,
GST scenarios, returns) on request.

With thanks,
[Your name]
[Company name] · [contact]

---
*Attachments: `CA_GL_MAPPING_EVIDENCE.md`, `CA_GL_WORKED_EXAMPLES.md`. Related: `STAGE8_9_DECISION_REGISTER.md`
(full list of approvals), `ACTUAL_PRODUCTION_COSTING.md`, `COST_RECONCILIATION.md`.*
