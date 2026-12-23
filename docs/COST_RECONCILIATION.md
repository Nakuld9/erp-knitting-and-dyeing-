# Inventory & Financial Cost Reconciliation (Stage 8C)

How inventory quantity, valuation, WIP and finished-goods value reconcile to the general
ledger, and how standard and actual costing stay separate. Validated against the existing
reconciliation services; no engine was added.

## 1. Reconciliation services (existing)

| Check | Service | Asserts |
|---|---|---|
| Stock sub-ledger == GL | `accounting.stock_reconciliation.stock_ledger_reconciliation` | Σ inventory-layer value per stage == the stage's GL control account |
| Trial balance balanced | `accounting.trial_balance.trial_balance` | Σ debits == Σ credits |
| Production ledger | `accounting.production_reconciliation.production_ledger_reconciliation` | WIP / greige / finished movements reconcile to GL |
| Opening reconciliation | `services.opening_reconciliation` | Opening stock/financial vs computed (Stage 6F) |

## 2. Stage ledger map (manufactured chain)

| Stage | Inventory GL | Moves |
|---|---|---|
| Yarn store | 1060 | GRN debits; FIFO issue credits |
| WIP (yarn issued) | 1080 | issue debits; cleared on grey valuation |
| Greige fabric | 1070 | grey valuation debits; cleared on dye issue |
| Dyeing WIP → finished fabric | 1080 → 1085 | grey consumed; dyed output + costs land in 1085 |
| COGS on dispatch | 5150 | finished (1085) credited, COGS debited at actual carried cost |

Each handoff **clears the source** as it debits the destination, so no cost is double-counted
(see ACTUAL_PRODUCTION_COSTING §8).

## 3. Standard vs actual separation (Stage 9)

- Standard cost is a **snapshot** on the approved BOM version; it is reporting/variance data and
  never posts to inventory.
- Inventory and GL carry **actual** cost only (FIFO material + independently-entered actual
  conversion). Variance = actual (carried) − standard (snapshot) is a **report**, computed, never
  posted into stock value.
- A production order keeps its BOM snapshot even after the BOM is revised.
- **Validated:** `tests/test_stage8_9_acceptance.py`.

## 4. Reconciliation invariants validated (developer-executed)

Run on isolated test databases (SQLite in-memory + disposable PostgreSQL); no live business data.

1. **Baseline reconciles** before any transaction (demo opening stock): `is_reconciled` + balanced TB.
2. **Every manufacturing handoff reconciles**: after GRN, FIFO issue, grey valuation, dye issue,
   dyed output, and each dispatch — asserted in `test_e2e_grey_to_dyed_sales.py`.
3. **Partial production / rejection / reprocess reconciles**: `test_e2e...::test_partial_production_and_rejection_reprocess`
   (92 kg grey; 85 saleable + 3 rejected + 4 loss; finished GL = 28,900).
4. **Full dispatch empties finished stock**: finished GL → 0, COGS == total dyed cost (no residue).
5. **No double counting**: WIP == 0 after each handoff; job-work billing blocks over-allocation.
6. **Company/factory isolation**: costing/stock reconciliation is company-scoped; factory-scoped
   costing in `test_costing_by_factory.py`; tenancy isolation suites.

## 5. Financial controls (fail-closed, pre-posting)

Before any real accounting posting is enabled, the following must hold (none assumed here):
- CA-approved GL mappings per company (posting is fail-closed until configured).
- Validated opening stock & opening valuations.
- Confirmed GST treatment incl. returns.
- Debit/credit balancing (trial balance) and voucher reversal + audit trail (verified mechanisms).
- Company/factory attribution on vouchers and audit (Stage 7C).
- Posting failure behaviour when configuration/approvals are missing (fail-closed verified in
  trading returns and dispatch gates).

**Developer validation does not substitute for CA approval or a finance sign-off.** See
`STAGE8_9_DECISION_REGISTER.md`.

## 6. Known limitations

- Reconciliation is validated on **test/UAT data**, not on real opening balances.
- Standard-vs-actual **variance reporting** exists at bath/order level; a consolidated
  period variance dashboard across all stages is a reporting enhancement, not a blocker.
