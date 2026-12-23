# CFO Manufacturing Cost Audit

Stage-wise costing review, standard-vs-actual governance, WIP/FG valuation, losses/wastage/
reprocessing and cost reconciliation. Verified against `bom/production.py`, `dyeing/service.py`,
`dyeing_cost.py`, `quality.py`, `inventory/service.py`, and the tests cited. **No code changed.**

## 1. Stage-wise costing (verified)

| Stage | Actual cost captured | Valuation | Evidence |
|---|---|---|---|
| Yarn purchase | lot unit cost → FIFO layer | Inventory 1060 | test_e2e, inventory suites |
| Yarn issue | FIFO draw to WIP | WIP 1080 | test_e2e (100 kg @240 = 24,000) |
| Knitting / grey | yarn FIFO + **actual** knitting conversion (independent) | Greige 1070 = yarn + conversion | test_e2e (24,600 = 24,000+600); test_stage8_9_acceptance |
| Dyeing | grey FIFO + dyeing/chemical/jobwork/finishing/testing/other/reprocess (each nullable) | Finished 1085 = grey + charges | test_e2e (29,100); test_dyeing_cost |
| Finishing | greige→FG value transfer; conversion charge on cost record | Finished 1085 | test_finishing_transfer |
| Reprocess/rejection | reprocess_cost; rejection_kg; process_loss_kg | finished GL | test_e2e partial (28,900; 85+3+4 kg) |
| Job-work | vendor charges allocated to lots/challans; over-alloc + double-count guarded | AP / inventory | test_jobwork_billing_hardening |
| COGS | actual carried cost relieved on dispatch | COGS 5150 | test_e2e (COGS = total dyed cost) |

## 2. Standard vs actual — PASS (governance verified)

- Standard costs are **snapshotted** on the approved `FabricBomVersion` at approval
  (`approve_version` → `compute_cost_rollup`); versions immutable; non-overlapping effective windows.
- `ProductionOrder.bom_version_id` **never repoints** after a BOM revision — the order keeps its
  applicable snapshot (asserted in `test_stage8_9_acceptance.py`).
- Actuals are recorded **independently** (`actual_knitting_conversion_cost`, nullable) and **never
  derived from standard**; recording actuals does not mutate the standard snapshot.
- A **missing** actual is **flagged (None), never defaulted** from standard — grey then carries yarn
  cost only (asserted). This is the correct, conservative behaviour.

## 3. WIP & finished-goods valuation — traceable

WIP (1080) holds issued-yarn + accrued conversion until the next handoff clears it; greige (1070) and
finished (1085) carry actual accumulated cost; dyed output (`DyeingOutput.dyed_item_id`) traces to its
`DyeingJob` and grey source; roll genealogy (append-only edges) links yarn→greige→dyed→finished;
`dyed_actual_cost` reconstructs the full cost stack. Sub-ledger value == GL at each stage.

## 4. Losses, wastage, reprocessing — correct

- **Knitting wastage** is absorbed: producing < planned leaves the genuine cost on the good output
  (no phantom value) — e2e partial (92 kg good from 100 kg yarn).
- **Dyeing loss/rejection/reprocess**: `process_loss_kg`, `rejection_kg`, `reprocess_qty_kg` tracked;
  `dyed_actual_cost` returns saleable/rejection/loss kg; reconciliation holds (92 = 85 + 3 + 4).
- A **rejected/rework roll is never received into finished goods** (quality gate).

## 5. No double counting within the chain — verified

Each handoff **clears the source** as it debits the destination (yarn→WIP→greige→dyeing WIP→finished→
COGS). e2e asserts WIP == 0 after each handoff and COGS on full dispatch == exactly the total dyed
cost. Job-work billing blocks over-allocation. Two dyeing workflows coexist (dispensing vs DyeingJob);
**no third engine**; DyeingJob does not auto-consume chemicals.

## 6. The one material costing finding — F-COST-1 (HIGH)

**Conversion-cost accrual to Expenses Payable (2020) has no automated clearing** against the actual
labour/overhead paid via payroll (see `CFO_GL_AND_ACCOUNTING_AUDIT.md` F-GL-2). Within the *inventory*
sub-ledger the costing is correct and reconciles; the risk is at the **P&L/balance-sheet** level:
internal conversion capitalised into inventory via a *liability* (2020) will double-count against
payroll expense unless the treatment and a monthly clearing/reconciliation are defined.

- **Recommended correction (CA to choose):**
  1. **Absorption model:** credit a *conversion-applied* contra-expense (not a payable) when
     capitalising; true-up to actual labour/overhead at period close (standard-costing norm); **or**
  2. **Accrual + clearing:** keep 2020 but post a monthly `Dr 2020 / Cr labour-absorbed` clearing with
     a reconciliation report proving 2020 nets to the actual conversion incurred.
- **Status:** needs CA approval of the treatment, then developer implementation + a reconciliation
  test. Until resolved, treat capitalised-conversion P&L figures as provisional.

## 7. Verdict

Manufacturing costing: **CONDITIONAL — PASS on the costing engine, inventory valuation, standard-vs-
actual governance, loss/wastage/reprocess, and no-double-count within the chain; conditional on the
F-COST-1 conversion-clearing treatment (CA) before live financial statements.**
