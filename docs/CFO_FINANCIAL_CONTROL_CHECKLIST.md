# CFO Financial Control Checklist

Operating controls for running the ERP reliably once live posting is approved. Each control names the
system support that exists today. Controls marked **(gate)** must be in place **before** live posting.

## 0. Pre-go-live gates (one-time, blocking)
- [ ] **(gate)** CA has signed the GL mapping pack (`CA_GL_MAPPING_EVIDENCE.md`) incl. the §3
      trading/yarn accounts and the §2 manufacturing defaults.
- [ ] **(gate)** Company-level **posting-enabled** control turned on only after sign-off
      (see action plan A-1; today only trading/yarn are fail-closed).
- [ ] **(gate)** Conversion-accrual (Expenses Payable 2020) treatment approved and clearing
      configured (F-COST-1 / F-GL-2).
- [ ] **(gate)** Opening stock **physically counted**, valued (CA basis), reconciled, and the cutover
      snapshot taken (Stage 6F preflight + hash-chained snapshot).
- [ ] **(gate)** Employee UAT signed off (25 scenarios — `EMPLOYEE_UAT_PACKAGE.md`).

## 1. Daily controls
- [ ] Every production/dispatch/GRN transaction posts a **balanced** voucher (engine enforces Σ Dr=Σ Cr).
- [ ] **No negative stock** anywhere (engine prevents; review any `InsufficientStockError` rejections).
- [ ] New masters (suppliers/customers/items) created under the correct **company/factory**.
- [ ] Review audit log for POST/REVERSE actions (actor + timestamp + company/factory — Stage 7C).

## 2. Weekly controls
- [ ] **Stock sub-ledger == GL** per stage (`stock_ledger_reconciliation`) — investigate any drift.
- [ ] **Production reconciliation** (`production_ledger_reconciliation`): WIP/greige/finished tie to GL.
- [ ] Vendor-custody (job-work) balances reconcile to issued-minus-received (no double count).
- [ ] Debtor/creditor **ageing** review (`_ageing`); flag overdue.
- [ ] Open production orders vs BOM snapshot — confirm each order still on its approved version.

## 3. Monthly controls / close
- [ ] **Trial balance balanced** (`trial_balance`).
- [ ] **Conversion-accrual reconciliation**: Expenses Payable (2020) nets to actual conversion
      incurred; post the approved clearing entry (F-COST-1). **Do not close until this ties.**
- [ ] **Standard-vs-actual variance** reviewed per bath/order (and the period dashboard once built).
- [ ] **GST reconciliation**: GSTR-2A/2B import vs purchase register; ITC eligibility/defer/reclaim;
      output vs sales register; RCM self-assessment where applicable. (Filing is **manual** — GSP off.)
- [ ] Inventory valuation report vs GL inventory accounts (yarn/greige/dyed/finished/chemical/dye).
- [ ] P&L, balance sheet, cash flow reviewed (`financial_statements`); COGS vs cost-per-kg sanity.
- [ ] Fixed-asset depreciation posted; asset register ties to GL.
- [ ] Bank/cash reconciled to statements.
- [ ] Factory-wise and company-wise (consolidation) results reviewed.

## 4. Reconciliations register (what ties to what)
| Reconciliation | System support | Frequency |
|---|---|---|
| Stock sub-ledger ↔ GL | `stock_ledger_reconciliation` | Weekly + close |
| Production WIP/greige/finished ↔ GL | `production_ledger_reconciliation` | Weekly |
| Conversion accrual (2020) ↔ actual labour | **to build (F-COST-1)** | Monthly (gate) |
| GST 2A/2B ↔ purchase register + ITC | gst_portal reconciliation | Monthly |
| AR/AP ↔ party statements + ageing | `statements`, `_ageing` | Weekly |
| Opening ↔ physical + valuation | opening reconciliation (Stage 6F) | Cutover |
| Trial balance | `trial_balance` | Close |

## 5. Closing procedure (month/year)
1. Post all production/dispatch/GRN/returns for the period; confirm none in draft.
2. Run weekly reconciliations; clear all drift.
3. Post conversion-accrual clearing (F-COST-1); confirm 2020 ties.
4. Post depreciation, accruals, payroll; GST adjustments/RCM/ITC.
5. Trial balance balanced → P&L, balance sheet, cash flow.
6. Year-end: `year_end` closes P&L to Retained Earnings (3030).
7. Archive statements + reconciliation evidence (audit pack).

## 6. Audit evidence to retain (Companies Act 2013 s.128 / Rules 2014 r.3(1))
- [ ] Append-only audit log export (actor/time/company/factory/before-after) — note: tamper-**evidence**,
      not tamper-proof; reinforce with least-privilege DB access + independent backups.
- [ ] Monthly reconciliation outputs (stock↔GL, 2020 clearing, GST).
- [ ] Posted-voucher register + reversal history.
- [ ] Daily backups with retention + restore rehearsal evidence (`SECURITY_AND_OPS_READINESS.md`).
- [ ] Signed CA GL mapping pack + any policy memos.
- [ ] Cutover snapshot (hash-chained) + opening reconciliation pack.

## 7. Segregation of duties (recommended)
- Maker ≠ checker on postings/approvals (returns already enforce this; extend the discipline to
  vouchers and masters via roles).
- Separate who configures GL mappings (controller) from who posts (accounts) from who approves
  (CA/management). DB-admin access restricted and logged.
