# Actual Production Costing — Methodology & Validation (Stage 8B/9)

This documents the **existing** actual-costing implementation across the production
lifecycle and how Stage 8/9 validated it. No new costing engine was built (mandatory rule
#9); the engines below already existed and were audited, exercised and documented.

**Core principle (verified):** actual cost is captured from genuine events (FIFO material
cost + independently-entered actual conversion charges), kept **separate from standard
(BOM) cost**, and carried on inventory so that sub-ledger value == GL at every handoff
(drift-free). Costs that are "not recorded" are **flagged, never defaulted from standard**.

---

## 1. Standard vs actual (governance)

- **Standard** lives on the approved `FabricBomVersion`: `std_knitting_cost`, `std_dyeing_cost`,
  `std_finishing_cost`, `std_labour_cost`, `std_overhead_cost`, and the rolled-up
  `std_yarn_cost` / `std_dye_chem_cost` / `std_total_cost_per_kg`, **snapshotted at approval**
  (`approve_version` → `compute_cost_rollup`). BOM versions are immutable once approved and
  carry non-overlapping effective windows.
- **A production order pins its BOM version** (`ProductionOrder.bom_version_id`) and **never
  repoints it** when the BOM is later revised — the order keeps its applicable snapshot.
- **Actual** is recorded independently and never derived from standard, e.g.
  `ProductionOrder.actual_knitting_conversion_cost` (nullable → "not entered" → excluded &
  flagged). Recording actuals does **not** mutate the standard snapshot.
- **Validated:** `tests/test_stage8_9_acceptance.py` — standard snapshot unchanged after
  recording actuals; order retains its version after a BOM revision; grey valued from the
  *actual* conversion (600) not the standard (500); absent actual ⇒ grey carries yarn only.

## 2. Yarn costing

- **Actual purchase cost:** `yarn.receive_yarn_lot` posts the lot at its unit cost into yarn
  inventory (GL 1060) as a FIFO layer.
- **FIFO lot-level consumption:** `production.issue_material` consumes yarn FIFO; physical qty,
  FIFO value and GL move together; issued value sits in WIP (GL 1080).
- **Returns/adjustments & reconciliation:** inventory reconciliation (`stock_ledger_reconciliation`)
  asserts yarn sub-ledger == GL. Covered by `test_e2e_grey_to_dyed_sales.py` step 1–2,
  `test_stage2_knitting.py`, inventory/FIFO suites.

## 3. Knitting costing

- **Actual yarn consumed** (FIFO) + **actual knitting conversion cost** recorded independently
  (`record_actual_knitting_conversion_cost`) → **grey output valued** at yarn FIFO + actual
  conversion (`value_grey_output`), moved WIP→greige (GL 1070). Production wastage is absorbed:
  producing < planned leaves the genuine cost on the good output (no phantom value).
- **Cost per kg / per order** derivable from the valued grey output; standard-vs-actual variance
  via `costing.bath_standard_vs_actual` / BOM standard snapshot.
- **Validated:** `test_e2e_grey_to_dyed_sales.py` (100 kg → greige 24,600 = 24,000 yarn + 600
  conversion; partial 92 kg variant), `test_stage8_9_acceptance.py`.

## 4. Dyeing costing — TWO coexisting workflows (documented, not merged)

The request warns against a third engine. Two workflows exist **by design**; Stage 8/9 keeps
both and does not add a third:

| Workflow | Model/service | Purpose | Chemicals |
|---|---|---|---|
| **Dispensing batch/bath/recipe** | `DyeBatch`/bath/`RecipeVersion`/chemical dispensing; `costing.batch_cost`, `bath_standard_vs_actual` | Operational dyeing: recipe scaling, chemical dispensing, bath-level standard-vs-actual | Dispensed/consumed in this workflow |
| **DyeingJob (cost-focused)** | `models/dyeing_cost.DyeingJob` + `services/dyeing` | Grey→dyed actual cost & valuation across the manufacturing chain | **Does NOT auto-reserve/consume chemicals** (chemical cost entered manually when available) |

**DyeingJob captures** (all actual; each nullable → "not recorded", never defaulted):
`grey_cost_consumed` (Σ FIFO grey input), `dyeing_charge` (internal), `jobwork_charge`
(outside), `chemical_cost` (manual), `finishing_cost`, `testing_cost`, `other_cost`,
`reprocess_cost`; plus `input_qty_kg`, `output_qty_kg`, `process_loss_kg`, `rejection_kg`,
`reprocess_qty_kg`, `dye_lot`, `shade_id`, and `dyed_inventory_value`.

- **Internal vs job-work:** `DyeingMode.INTERNAL` (dyeing_charge) vs `JOBWORK` (jobwork_charge
  billed by `jobwork_supplier_id`).
- **Loss/rejection/reprocess:** `complete_job(rejection_kg=, reprocess_qty_kg=)`;
  `dyed_actual_cost` returns saleable/rejection/process-loss kg and the total that landed in the
  finished-fabric GL (1085).
- **Mandatory rule honoured:** the DyeingJob workflow does **not** automatically reserve or
  consume chemicals; chemical cost is manual. No approved business rule to auto-consume was
  added in Stage 8/9.
- **Validated:** `test_dyeing_cost.py`, `test_dyeing_api.py`, `test_stage34_dyeing_dispensing.py`,
  and the e2e (dyed = grey 24,600 + dyeing 3,000 + chemical 1,500 = 29,100; reprocess variant
  = 28,900).

## 5. Finishing costing

- All seven processes exist: `FinishingProcess` = HYDRO, SLITTING, DRYING, STENTER, COMPACTING,
  RAISING, HEAT_SETTING (`FINISHING_PROCESSES` mark the roll FINISHED).
- `quality.record_finishing` records input/output weight, width, gsm, shrinkage, operator,
  machine, accept/rework/reject; on first finishing of a greige roll it transfers the carried
  fabric cost greige→finished (value-preserving, no value created) and moves the accepted roll
  to the FG warehouse; a rejected/rework roll is never received into finished goods.
- Actual finishing **conversion charge** is captured on the dyeing/job-work cost record
  (`DyeingJob.finishing_cost`) or through job-work billing when outsourced (§6).
- **Validated:** `test_finishing_transfer.py`; finishing process coverage in quality suites.

## 6. Outsourced job-work costing

- **Vendor processing + approved charges:** `jobwork_billing` allocates vendor bills to
  job-work lots/challans; `jobwork_custody` tracks issued/held/returned material (GL-neutral
  custody). Transport/other charges are captured where the business rule allows (Direct Expenses
  vs capitalisation is a **CA decision** — see decision register; not assumed here).
- **Partial receipts, rejected/reprocessed qty, multiple bills per lot:** supported; billing
  guards against **over-allocation** and **double-counting** (`test_jobwork_billing_hardening.py`).
- **Cost allocation to the correct lots/rolls:** allocations reference the job-work issue and its
  lot; vendor cost is counted once.
- **Validated:** `test_jobwork.py`, `test_jobwork_billing.py`, `test_jobwork_billing_hardening.py`,
  `test_jobwork_custody.py`, `test_jobwork_receipts.py`.

## 7. Overhead & labour

- `overhead.allocate_overhead` allocates an overhead pool over a period on an equal/other basis
  across machines; standard labour/overhead per kg live on the BOM version. Actual overhead
  allocation is period-based and kept distinct from material/conversion actuals.
- **Validated:** `test_overhead.py`.

## 8. No double counting (verified)

At every handoff the source inventory/WIP is cleared as the destination is debited — yarn→WIP,
WIP→greige, greige→dyeing WIP→finished, finished→COGS on dispatch — so the same material or
conversion cost is never counted twice. The e2e asserts WIP = 0 after each handoff and that
COGS on full dispatch equals exactly the total dyed cost (29,100). Job-work billing blocks
over-allocation. Reconciliation (`stock_ledger_reconciliation` + `trial_balance`) holds
throughout.

## 9. Cost traceability

- Grey output is keyed to the production order; dyed output (`DyeingOutput.dyed_item_id`) traces
  to its `DyeingJob` and its grey source order; roll genealogy edges
  (`roll_genealogy_edges`, append-only) link yarn→greige→dyed→finished; dispatch COGS references
  the dispatched dyed item. `dyed_actual_cost` reconstructs the full cost stack for a job.

## 10. Known limitations / external dependencies

- **GL mappings & opening valuations require CA approval** before real posting (fail-closed).
- **Machine/labour time-based conversion** is captured as entered actual charges, not derived
  from live machine telemetry (telemetry remains monitoring-only — Stage 7E).
- **Direct Expenses vs capitalisation** for job-work freight/charges is a CA policy decision.
- Chemical **cost** in the DyeingJob workflow is manual; automatic chemical consumption there is
  intentionally not implemented (no approved rule).
