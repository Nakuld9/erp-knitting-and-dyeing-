"""Stage 14 — multi-GSTIN workflow completion: GSTIN selection, validation, immutable snapshots and
backward compatibility for purchase GRN, trading sales, yarn sales, credit notes and debit notes.

Tax fixtures are DEVELOPMENT ASSUMPTIONS (illustrative states/rates), not approved statutory policy.
Posting uses the suite-wide gate auto-enable (test scaffolding only); no real company enabled, the
A-1 gate is not weakened.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.models.commercial import (CreditNote, CreditNoteLine, DebitNote, DebitNoteLine,
                                    GoodsReceiptNote, GRNLine)
from app.models.core import Company
from app.models.masters import Customer
from app.models.tenancy import GSTRegistration
from app.services import credit_debit_notes as cdn, gst_registration as gstreg
from app.services import trading_invoice, yarn_sales_invoice
from app.services.accounting import gst as gstrep
from app.services.procurement import post_chemical_grn

ND = date(2026, 11, 8)


def _reg(db, cid, gstin, state, *, active=True):
    g = GSTRegistration(company_id=cid, gstin=gstin, state_code=state, is_active=active)
    db.add(g); db.flush()
    return g


def _customer(db, cid, state="27", code="C-GST"):
    c = Customer(company_id=cid, code=code, name="GST Cust", state_code=state,
                 gstin=f"{state}AAAAA0000A1Z5")
    db.add(c); db.flush()
    return c


def _credit_note(db, cid, cust, reg, number, tax_id):
    n = CreditNote(company_id=cid, customer_id=cust.id, number=number, note_date=ND,
                   gst_registration_id=reg.id if reg else None)
    n.lines.append(CreditNoteLine(line_no=1, qty=D(1), rate=D(10000), tax_code_id=tax_id))
    db.add(n); db.flush()
    return n


# ---------------------- credit notes (full e2e) -----------------------------

def test_credit_note_snapshot_and_intra_inter(db, demo):
    cid = demo["company_id"]
    reg27 = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    reg24 = _reg(db, cid, "24AAAAA0000A1Z5", "24")
    cust = _customer(db, cid, state="27")
    cdn.post_sales_credit_note(db, _credit_note(db, cid, cust, reg27, "CN-INTRA", demo["tax_id"]))
    cdn.post_sales_credit_note(db, _credit_note(db, cid, cust, reg24, "CN-INTER", demo["tax_id"]))
    rep = gstrep.sales_register(db, cid, ND, ND)
    rows = {r["document"]: r for r in rep["rows"]}
    assert rows["CN-INTRA"]["supply_type"] == "INTRA" and rows["CN-INTRA"]["seller_gstin"] == "27AAAAA0000A1Z5"
    assert rows["CN-INTER"]["supply_type"] == "INTER" and rows["CN-INTER"]["seller_gstin"] == "24AAAAA0000A1Z5"


def test_credit_note_validation_fail_closed(db, demo):
    cid = demo["company_id"]
    dead = _reg(db, cid, "27AAAAA0000A1Z5", "27", active=False)
    cust = _customer(db, cid)
    with pytest.raises(gstreg.GstRegistrationError):
        cdn.post_sales_credit_note(db, _credit_note(db, cid, cust, dead, "CN-DEAD", demo["tax_id"]))


def test_credit_note_backward_compatible_without_registration(db, demo):
    cid = demo["company_id"]
    cust = _customer(db, cid)
    n = _credit_note(db, cid, cust, None, "CN-BC", demo["tax_id"])
    cdn.post_sales_credit_note(db, n)                     # no registration → legacy path
    assert n.seller_gstin is None and n.status.value == "POSTED"


def test_credit_note_snapshot_immutable_after_deactivate(db, demo):
    cid = demo["company_id"]
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    cust = _customer(db, cid, state="27")
    n = _credit_note(db, cid, cust, reg, "CN-IMM", demo["tax_id"])
    cdn.post_sales_credit_note(db, n)
    assert n.seller_gstin == "27AAAAA0000A1Z5"
    gstreg.set_active(db, reg.id, active=False, actor_id=uuid.uuid4())
    db.refresh(n)
    assert n.seller_gstin == "27AAAAA0000A1Z5"            # history retained


# ---------------------- chemical GRN + debit note (full e2e) ----------------

def _grn(db, demo, reg, number):
    g = GoodsReceiptNote(company_id=demo["company_id"], supplier_id=demo["supplier_id"],
                         number=number, grn_date=ND,
                         gst_registration_id=reg.id if reg else None)
    g.lines.append(GRNLine(line_no=1, chemical_id=demo["chemicals"]["RB-01"],
                           chemical_lot_id=demo["lots"]["RB-01"], warehouse_id=demo["warehouses"]["chem"],
                           qty=D(50), unit_cost=D(1200), tax_code_id=demo["tax_id"]))
    db.add(g); db.flush()
    return g


def test_chemical_grn_recipient_snapshot(db, demo):
    cid = demo["company_id"]
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    post_chemical_grn(db, _grn(db, demo, reg, "GRN-GST"))
    g = db.execute(select(GoodsReceiptNote).where(GoodsReceiptNote.number == "GRN-GST")).scalar_one()
    assert g.recipient_gstin == "27AAAAA0000A1Z5" and g.recipient_state_code == "27"


def test_chemical_grn_validation_fail_closed(db, demo):
    cid = demo["company_id"]
    dead = _reg(db, cid, "27AAAAA0000A1Z5", "27", active=False)
    with pytest.raises(gstreg.GstRegistrationError):
        post_chemical_grn(db, _grn(db, demo, dead, "GRN-DEAD"))


def test_debit_note_recipient_snapshot(db, demo):
    cid = demo["company_id"]
    # receive stock first (no registration) so there is something to return
    post_chemical_grn(db, _grn(db, demo, None, "GRN-FOR-DN"))
    reg = _reg(db, cid, "27AAAAA0000A1Z5", "27")
    note = DebitNote(company_id=cid, supplier_id=demo["supplier_id"], number="DN-GST", note_date=ND,
                     gst_registration_id=reg.id)
    note.lines.append(DebitNoteLine(line_no=1, chemical_id=demo["chemicals"]["RB-01"],
                                    chemical_lot_id=demo["lots"]["RB-01"],
                                    warehouse_id=demo["warehouses"]["chem"], qty=D(10),
                                    tax_code_id=demo["tax_id"]))
    db.add(note); db.flush()
    cdn.post_purchase_debit_note(db, note)
    assert note.recipient_gstin == "27AAAAA0000A1Z5" and note.recipient_state_code == "27"


# ---------------------- trading / yarn create-time validation ---------------

def test_trading_invoice_create_rejects_invalid_registration(db, company):
    dead = _reg(db, company.id, "27AAAAA0000A1Z5", "27", active=False)
    with pytest.raises(gstreg.GstRegistrationError):
        trading_invoice.create_trading_invoice(
            db, company.id, customer_id=uuid.uuid4(), number="TI-X", invoice_date=ND,
            lines=[{"dispatch_line_id": uuid.uuid4()}], gst_registration_id=dead.id)


def test_yarn_invoice_create_rejects_invalid_registration(db, company):
    other = Company(code="YC2", name="Y Co 2", state_code="29", currency="INR")
    db.add(other); db.flush()
    foreign = _reg(db, other.id, "29AAAAA0000A1Z5", "29")       # belongs to another company
    with pytest.raises(gstreg.GstRegistrationError):
        yarn_sales_invoice.create_yarn_invoice(
            db, company.id, customer_id=uuid.uuid4(), number="YI-X", invoice_date=ND,
            lines=[{"dispatch_line_id": uuid.uuid4()}], gst_registration_id=foreign.id)


# ---------------------- shared helper + isolation ---------------------------

def test_resolve_own_state_helper(db, company):
    cid = company.id
    reg = _reg(db, cid, "24AAAAA0000A1Z5", "24")
    assert gstreg.resolve_own_state(db, cid, None, as_of=ND, default_state="27") == ("27", None, None)
    assert gstreg.resolve_own_state(db, cid, reg.id, as_of=ND, default_state="27") == ("24", "24AAAAA0000A1Z5", "24")
    dead = _reg(db, cid, "27AAAAA0000A1Z5", "27", active=False)
    with pytest.raises(gstreg.GstRegistrationError):
        gstreg.resolve_own_state(db, cid, dead.id, as_of=ND, default_state="27")


def test_cross_company_registration_rejected(db, demo):
    a = demo["company_id"]
    b = Company(code="WFB", name="WF Co B", state_code="29", currency="INR")
    db.add(b); db.flush()
    b_reg = _reg(db, b.id, "29AAAAA0000A1Z5", "29")
    cust = _customer(db, a)
    with pytest.raises(gstreg.GstRegistrationError):               # A cannot use B's registration
        cdn.post_sales_credit_note(db, _credit_note(db, a, cust, b_reg, "CN-XC", demo["tax_id"]))
