# C3 — Physical Stock-Count & Opening-Balance SOP

**Branch:** feat/multi-company-production-ready · **Base commit:** 8144fab · **Date:** 2026-12-23
**Status:** Procedure / preparation only. **No opening balances are imported or posted; no existing
balance is altered.** Actual figures must come from the company's own records, physical verification
and approval. This SOP tells finance/operations **how** to produce verified opening data; it does not
contain any real quantities, costs or balances.

Companion templates (blank, to be filled by finance/operations — do **not** invent values):
`docs/C3_INVENTORY_VALUATION_WORKSHEET.xlsx`, `docs/C3_OPENING_BALANCE_TEMPLATE.xlsx`.
Reconciliation process: `docs/C3_OPENING_TRIAL_BALANCE_RECONCILIATION.md`.

---

## 1. Cutover date & count instructions

- Management + CA set a **cutover date** (the opening-balance "as at" date). All counts are taken as
  at that date; no stock movements between physical count and cutover without documented adjustment.
- Freeze transactions during the count window (or record movements separately and reconcile to the
  frozen snapshot). In the ERP, opening entry is governed by the cutover lifecycle (P7); **do not**
  post opening balances until counts are verified and the valuation basis is CA-approved.
- Each count sheet records: company, factory, warehouse, date/time, count team, and is signed.

## 2. Factory & warehouse coverage

- Enumerate **every** company → factory → warehouse/location (including bonded, job-worker and
  third-party-held stock). The count plan must show 100% coverage with no warehouse omitted.
- Vendor-held / job-work custody stock (goods with external processors) is counted via confirmations
  from the holder and reconciled to the custody sub-ledger.

## 3. Count teams & independent verification

- Two-person count teams; **counter ≠ recorder**. A second, **independent** team re-counts a sample
  (and 100% of high-value items). Material differences trigger a full re-count of that location.
- The person who maintains the book stock does **not** count their own area alone.

## 4. Item, batch, lot & location identification

- Every counted line is keyed by: item type, item code, description, UoM, **batch/lot** where lotted
  (yarn lots, dye lots, roll IDs), and **location** (factory/warehouse/bin).
- Use existing identifiers (yarn internal lot no, fabric roll ID / legacy label) so counts map to the
  ERP sub-ledger for reconciliation.

## 5. Inventory categories to count

Count and classify separately: **raw materials, yarn, grey fabric, finished (dyed) fabric, chemicals
& dyes, packing material, WIP (on machines / in dyeing), scrap/waste, and any other inventory**
(stores, spares). WIP is recorded at stage with enough detail to value it (yarn issued + conversion
to date), consistent with the ERP's WIP (1080) treatment.

## 6. Damaged, obsolete & unidentified stock

- Flag **damaged / obsolete / slow-moving** stock separately; do not value at full cost — valuation
  basis for these requires CA approval (e.g. NRV, provision). Record condition and evidence (photos).
- **Unidentified** stock (no item master / no cost) is listed on an exceptions sheet for
  investigation; it is **not** given an invented cost.

## 7. Variance investigation & approval

- For each line, compute **book qty − physical qty** (book from the ERP sub-ledger as at cutover).
- Differences beyond a CA/management-set tolerance are **investigated** (recount, document cause) and
  **approved** before any adjustment. No adjustment is posted in the ERP under this SOP — adjustments
  to opening are part of the approved opening-balance entry, under the A-1 gate and cutover controls.

## 8. Evidence retention & sign-off

- Retain: count sheets, re-count sheets, variance investigation notes, condition evidence, holder
  confirmations, and the final valuation worksheet. Each is **counted-by / reviewed-by / approved-by**
  signed and dated.
- The completed, signed valuation worksheet is the **only** acceptable source for inventory opening
  values; its per-line "approval status" must be *Approved* before the figure is used.

## 9. Valuation method (CA-approved, not chosen here)

- The **valuation method** (e.g. FIFO / weighted average / standard, and NRV for impaired stock) is a
  **CA decision**. The worksheet has a "valuation method" column to record the approved basis per line
  or category. Engineering does **not** select a method. The ERP sub-ledger currently values moving
  stock on **FIFO** (for reference only); opening values must follow the CA-approved basis.

## 10. Hand-off to opening-balance entry (controlled)

- Verified inventory value (from the worksheet) feeds the **Inventory** lines of
  `C3_OPENING_BALANCE_TEMPLATE.xlsx`. Opening balances are entered into the ERP **only** through the
  approved cutover process, with the A-1 posting gate and finance/CA approval — **after** this
  programme, and **not** by engineering.
