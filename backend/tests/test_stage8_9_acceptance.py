"""Stage 8/9 acceptance — actual costing kept separate from standard, BOM snapshot
retained, and actual conversion cost recorded independently of the standard.

These assert the Stage 9 costing-governance requirements that the full-chain e2e test
(test_e2e_grey_to_dyed_sales.py) does not isolate:
  * the approved BOM version's STANDARD costs are snapshotted and never mutated by
    recording ACTUAL costs;
  * a production order keeps its BOM version snapshot even after the BOM is revised;
  * grey output is valued from the ACTUAL conversion cost entered (not the standard);
  * actual conversion cost is independent — absent means excluded/flagged, not defaulted.
Reconciliation (stock-ledger == GL, balanced TB) holds throughout.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models.inventory import ItemType
from app.services.accounting.stock_reconciliation import _ledger_balance, stock_ledger_reconciliation
from app.services.accounting.trial_balance import trial_balance
from app.services.bom import production, service as bom
from app.services.inventory import service as inventory
from app.services import yarn as yarn_svc

VD = date(2026, 6, 15)


def _gl(db, cid, code):
    return _ledger_balance(db, cid, code, None)


def _reconciled(db, cid):
    assert stock_ledger_reconciliation(db, cid)["is_reconciled"] is True
    assert trial_balance(db, cid)["is_balanced"] is True


def _approved_bom(db, cid, yarn_id, *, code, std_knit):
    b = bom.create_bom(db, company_id=cid, code=code, name=code)
    v = b.versions[0]
    bom.set_yarns(db, v.id, [{"yarn_id": yarn_id, "blend_percent": Decimal("100"),
                              "std_consumption_per_kg": Decimal("1.0"), "std_unit_cost": Decimal("240")}])
    bom.set_spec(db, v.id, std_knitting_cost=std_knit)   # STANDARD conversion cost
    bom.approve_version(db, version_id=v.id, approved_by=None)
    return b, v


def test_standard_snapshot_unchanged_by_actual_and_retained_after_revision(db, demo):
    cid, yarn_id = demo["company_id"], demo["yarn_id"]
    _reconciled(db, cid)
    yarn_svc.receive_yarn_lot(db, cid, yarn_id=yarn_id, internal_lot_no="YL-S89", qty=Decimal("200"),
                              unit_cost=Decimal("240"), supplier_id=demo["supplier_id"], received_date=VD)

    b, v = _approved_bom(db, cid, yarn_id, code="S89", std_knit=Decimal("5"))
    # STANDARD snapshot captured at approval
    std_knit_at_approval = Decimal(str(v.std_knitting_cost))
    std_total_at_approval = Decimal(str(v.std_total_cost_per_kg))
    assert std_knit_at_approval == Decimal("5")

    o = production.create_order(db, company_id=cid, bom_version_id=v.id,
                                planned_qty_kg=Decimal("100"), number="PO-S89", order_date=VD)
    order_version_id = o.bom_version_id
    r = o.reservations[0]
    production.issue_material(db, order_id=o.id, reservation_id=r.id, qty=Decimal("100"), voucher_date=VD)

    # Record an ACTUAL knitting conversion cost that DIFFERS from the standard.
    production.complete_order(db, order_id=o.id, produced_qty_kg=Decimal("100"))
    production.record_actual_knitting_conversion_cost(db, order_id=o.id, amount=Decimal("600"))  # 6/kg actual vs 5/kg std
    production.value_grey_output(db, order_id=o.id, voucher_date=VD)

    # 1) grey valued from ACTUAL conversion (600), not the standard (5*100=500)
    grey = inventory.balance(db, company_id=cid, item_type=ItemType.FABRIC, item_id=o.id)
    assert grey["value"] == Decimal("24600.00")                 # 24000 yarn FIFO + 600 ACTUAL
    assert Decimal(str(o.actual_knitting_conversion_cost)) == Decimal("600")

    # 2) the BOM version STANDARD snapshot is unchanged by recording actuals
    db.refresh(v)
    assert Decimal(str(v.std_knitting_cost)) == std_knit_at_approval
    assert Decimal(str(v.std_total_cost_per_kg)) == std_total_at_approval

    # 3) revise the BOM (new version) — the order keeps its original snapshot
    v2 = bom.add_version(db, bom_id=b.id, clone_from_version_id=v.id, revision_notes="rev")
    bom.set_yarns(db, v2.id, [{"yarn_id": yarn_id, "blend_percent": Decimal("100"),
                               "std_consumption_per_kg": Decimal("1.0"), "std_unit_cost": Decimal("999")}])
    bom.set_spec(db, v2.id, std_knitting_cost=Decimal("50"))
    bom.approve_version(db, version_id=v2.id, approved_by=None, effective_from=date(2027, 1, 1))
    db.refresh(o)
    assert o.bom_version_id == order_version_id                # snapshot retained, not repointed
    assert v2.id != order_version_id
    db.refresh(v)
    assert Decimal(str(v.std_knitting_cost)) == std_knit_at_approval   # old version still intact
    _reconciled(db, cid)


def test_actual_conversion_absent_is_not_defaulted_from_standard(db, demo):
    """If no actual knitting conversion cost is entered, grey output carries ONLY the
    genuine FIFO yarn cost — the standard is never silently substituted."""
    cid, yarn_id = demo["company_id"], demo["yarn_id"]
    yarn_svc.receive_yarn_lot(db, cid, yarn_id=yarn_id, internal_lot_no="YL-S89B", qty=Decimal("100"),
                              unit_cost=Decimal("240"), supplier_id=demo["supplier_id"], received_date=VD)
    b, v = _approved_bom(db, cid, yarn_id, code="S89B", std_knit=Decimal("5"))
    o = production.create_order(db, company_id=cid, bom_version_id=v.id,
                                planned_qty_kg=Decimal("100"), number="PO-S89B", order_date=VD)
    r = o.reservations[0]
    production.issue_material(db, order_id=o.id, reservation_id=r.id, qty=Decimal("100"), voucher_date=VD)
    production.complete_order(db, order_id=o.id, produced_qty_kg=Decimal("100"))
    # NO record_actual_knitting_conversion_cost call
    production.value_grey_output(db, order_id=o.id, voucher_date=VD)
    grey = inventory.balance(db, company_id=cid, item_type=ItemType.FABRIC, item_id=o.id)
    assert grey["value"] == Decimal("24000.00")                 # yarn only; standard 500 NOT added
    assert o.actual_knitting_conversion_cost is None            # flagged as not entered
    _reconciled(db, cid)
