"""Stage 10 — Multi-GSTIN: multiple active registrations, selection, isolation, intra/inter,
numbering, lifecycle, and GSTIN-wise reporting.

Tax fixtures here are DEVELOPMENT ASSUMPTIONS (illustrative rates/states), not approved statutory
policy. Posting uses the suite-wide gate auto-enable (test scaffolding only); no real company is
enabled and the A-1 gate is not weakened.
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models.core import Company, Permission, Role, User
from app.models.commercial import DocStatus, SalesInvoice, SalesInvoiceLine
from app.models.masters import Customer, TaxCode
from app.models.tenancy import GSTRegistration
from app.services import gst_registration as gstreg
from app.services import sales
from app.services.accounting import gst as gstrep

VD = date(2026, 6, 15)
ACTOR = uuid.uuid4()


def _reg(db, company_id, gstin, state, *, primary=False, active=True, eff_from=None, eff_to=None):
    g = GSTRegistration(company_id=company_id, gstin=gstin, state_code=state, is_primary=primary,
                        is_active=active, effective_from=eff_from, effective_to=eff_to)
    db.add(g); db.flush()
    return g


def _customer(db, cid, state="27", code="CUST-GST"):
    c = Customer(company_id=cid, code=code, name="GST Customer", state_code=state,
                 gstin=f"{state}AAAAA0000A1Z5")
    db.add(c); db.flush()
    return c


def _taxcode(db, cid):
    tc = TaxCode(company_id=cid, code="GST18", name="GST 18%",
                 cgst_rate=9, sgst_rate=9, igst_rate=18)
    db.add(tc); db.flush()
    return tc


def _invoice(db, cid, cust, tc, reg, number):
    inv = SalesInvoice(company_id=cid, customer_id=cust.id, number=number, invoice_date=VD,
                       source="MANUFACTURED", gst_registration_id=reg.id if reg else None)
    inv.lines = [SalesInvoiceLine(line_no=1, qty=10, rate=100, tax_code_id=tc.id)]
    db.add(inv); db.flush()
    return inv


# ----------------------- registrations & isolation --------------------------

def test_multiple_active_registrations_per_company(db, company):
    _reg(db, company.id, "27AAAAA0000A1Z5", "27", primary=True)
    _reg(db, company.id, "24AAAAA0000A1Z5", "24")
    active = gstreg.active_registrations(db, company.id)
    assert len(active) == 2 and {r.state_code for r in active} == {"27", "24"}


def test_registration_isolation_between_companies(db):
    a = db.execute(select(Company).where(Company.code == "DEMO")).scalar_one()
    b = Company(code="GSTB", name="GST Co B", state_code="29", currency="INR")
    db.add(b); db.flush()
    ra = _reg(db, a.id, "27AAAAA0000A1Z5", "27")
    assert gstreg.active_registrations(db, b.id) == []          # B sees none of A's
    with pytest.raises(gstreg.GstRegistrationError):            # cannot select A's reg under B
        gstreg.validate_selection(db, b.id, ra.id)


def test_validate_selection_fail_closed(db, company):
    good = _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    inactive = _reg(db, company.id, "24AAAAA0000A1Z5", "24", active=False)
    assert gstreg.validate_selection(db, company.id, good.id).id == good.id
    with pytest.raises(gstreg.GstRegistrationError):            # unknown
        gstreg.validate_selection(db, company.id, uuid.uuid4())
    with pytest.raises(gstreg.GstRegistrationError):            # inactive
        gstreg.validate_selection(db, company.id, inactive.id)


def test_effective_date_window(db, company):
    future = _reg(db, company.id, "27AAAAA0000A1Z5", "27",
                  eff_from=date(2027, 1, 1), eff_to=None)
    assert gstreg.validate_selection(db, company.id, future.id) is future   # no as_of → ok
    with pytest.raises(gstreg.GstRegistrationError):            # dated before effective_from
        gstreg.validate_selection(db, company.id, future.id, as_of=date(2026, 6, 15))
    assert future not in gstreg.active_registrations(db, company.id, as_of=date(2026, 6, 15))
    assert future in gstreg.active_registrations(db, company.id, as_of=date(2027, 6, 15))


def test_resolve_for_state(db, company):
    _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    _reg(db, company.id, "24AAAAA0000A1Z5", "24")
    assert gstreg.resolve_for_state(db, company.id, "24").gstin == "24AAAAA0000A1Z5"
    with pytest.raises(gstreg.GstRegistrationError):            # no registration for that state
        gstreg.resolve_for_state(db, company.id, "99")


# ----------------------------- numbering ------------------------------------

def test_gst_doc_number_scoped_per_gstin(db, company):
    g1 = "27AAAAA0000A1Z5"; g2 = "24AAAAA0000A1Z5"
    n1a = gstreg.gst_doc_number(db, company_id=company.id, gstin=g1, doc_type="SI", fiscal_year="2026-2027")
    n1b = gstreg.gst_doc_number(db, company_id=company.id, gstin=g1, doc_type="SI", fiscal_year="2026-2027")
    n2a = gstreg.gst_doc_number(db, company_id=company.id, gstin=g2, doc_type="SI", fiscal_year="2026-2027")
    assert n1a != n1b                                           # same GSTIN increments
    assert n1a.endswith("00001") and n1b.endswith("00002")
    assert n2a.endswith("00001")                               # separate GSTIN = separate series
    assert "2026-2027".replace("-", "")[2:6] in n1a            # FY embedded (existing format)


# --------------------- sales: intra vs inter by registration ----------------

def test_sales_invoice_intra_vs_inter_by_registration(db, company):
    reg27 = _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    reg24 = _reg(db, company.id, "24AAAAA0000A1Z5", "24")
    cust = _customer(db, company.id, state="27")               # customer in state 27
    tc = _taxcode(db, company.id)
    sales.post_sales_invoice(db, _invoice(db, company.id, cust, tc, reg27, "SI-INTRA"))
    sales.post_sales_invoice(db, _invoice(db, company.id, cust, tc, reg24, "SI-INTER"))
    rep = gstrep.sales_register(db, company.id, VD, VD)
    by_doc = {r["document"]: r for r in rep["rows"]}
    # seller 27 vs customer 27 -> INTRA (cgst+sgst); seller 24 vs customer 27 -> INTER (igst)
    assert by_doc["SI-INTRA"]["supply_type"] == "INTRA"
    assert by_doc["SI-INTRA"]["cgst"] > 0 and by_doc["SI-INTRA"]["igst"] == 0
    assert by_doc["SI-INTER"]["supply_type"] == "INTER"
    assert by_doc["SI-INTER"]["igst"] > 0 and by_doc["SI-INTER"]["cgst"] == 0


def test_sales_invoice_snapshots_gstin_and_history(db, company):
    reg = _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    cust = _customer(db, company.id, state="27"); tc = _taxcode(db, company.id)
    inv = _invoice(db, company.id, cust, tc, reg, "SI-SNAP")
    sales.post_sales_invoice(db, inv)
    assert inv.seller_gstin == "27AAAAA0000A1Z5" and inv.seller_state_code == "27"
    # deactivating the registration does NOT change the historical invoice's GSTIN
    gstreg.set_active(db, reg.id, active=False, actor_id=ACTOR)
    db.refresh(inv)
    assert inv.seller_gstin == "27AAAAA0000A1Z5"               # history retained


def test_deactivated_registration_cannot_be_selected_for_new_invoice(db, company):
    reg = _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    cust = _customer(db, company.id); tc = _taxcode(db, company.id)
    gstreg.set_active(db, reg.id, active=False, actor_id=ACTOR)
    inv = _invoice(db, company.id, cust, tc, reg, "SI-DEAD")
    with pytest.raises(gstreg.GstRegistrationError):           # inactive reg rejected at posting
        sales.post_sales_invoice(db, inv)


# --------------------------- GSTIN-wise reporting ---------------------------

def test_gstin_wise_and_consolidated_reporting(db, company):
    reg27 = _reg(db, company.id, "27AAAAA0000A1Z5", "27")
    reg24 = _reg(db, company.id, "24AAAAA0000A1Z5", "24")
    cust = _customer(db, company.id, state="27"); tc = _taxcode(db, company.id)
    sales.post_sales_invoice(db, _invoice(db, company.id, cust, tc, reg27, "SI-A"))
    sales.post_sales_invoice(db, _invoice(db, company.id, cust, tc, reg24, "SI-B"))
    only27 = gstrep.sales_register(db, company.id, VD, VD, gst_registration_id=reg27.id)
    assert [r["document"] for r in only27["rows"]] == ["SI-A"]  # scoped to one GSTIN
    summ = gstrep.gstin_summary(db, company.id, VD, VD)
    by_gstin = {g["gstin"]: g for g in summ["by_gstin"]}
    assert by_gstin["27AAAAA0000A1Z5"]["totals"]["taxable"] > 0        # each GSTIN has its own total
    # consolidated taxable == sum of the two GSTIN groups (both 1000 taxable)
    consolidated = summ["company_consolidated"]["taxable"]
    grouped = sum(g["totals"]["taxable"] for g in summ["by_gstin"])
    assert consolidated == grouped and consolidated > 0


# --------------------------------- API --------------------------------------

def _limited_token(client, db, cid, username, perms):
    ps = db.execute(select(Permission).where(Permission.code.in_(perms))).scalars().all()
    role = Role(code=f"R_{username}", name=username)
    for p in ps:
        role.permissions.append(p)
    u = User(username=username, email=f"{username}@demo.local", full_name=username,
             hashed_password=hash_password("passpass123"), is_active=True, is_superuser=False,
             company_id=cid)
    u.roles.append(role); db.add(u); db.commit()
    return client.post("/api/auth/login", data={"username": username, "password": "passpass123"}).json()["access_token"]


def test_api_allows_multiple_active_registrations(client, auth_headers, db, company):
    # multi-GSTIN is opt-in: enable it for this company first
    opt = client.post(f"/api/admin/companies/{company.id}/allow-multiple-gstin",
                      json={"allow": True}, headers=auth_headers)
    assert opt.status_code == 200 and opt.json()["allow_multiple_gstin"] is True
    base = {"company_id": str(company.id), "state_code": "27"}
    r1 = client.post("/api/admin/gst-registrations", headers=auth_headers,
                     json={**base, "gstin": "27AAAAA0000A1Z5", "is_primary": True})
    r2 = client.post("/api/admin/gst-registrations", headers=auth_headers,
                     json={"company_id": str(company.id), "state_code": "24",
                           "gstin": "24AAAAA0000A1Z5"})
    assert r1.status_code == 201 and r2.status_code == 201     # no more "one active" 409
    lst = client.get(f"/api/admin/gst-registrations?company_id={company.id}", headers=auth_headers)
    assert sum(1 for g in lst.json() if g["is_active"]) == 2


def test_api_lifecycle_activate_deactivate_effective(client, auth_headers, db, company):
    rid = client.post("/api/admin/gst-registrations", headers=auth_headers,
                      json={"company_id": str(company.id), "gstin": "27AAAAA0000A1Z5",
                            "state_code": "27"}).json()["id"]
    assert client.post(f"/api/admin/gst-registrations/{rid}/deactivate",
                       headers=auth_headers).json()["is_active"] is False
    assert client.post(f"/api/admin/gst-registrations/{rid}/activate",
                       headers=auth_headers).json()["is_active"] is True
    eff = client.patch(f"/api/admin/gst-registrations/{rid}/effective", headers=auth_headers,
                       json={"effective_from": "2026-04-01", "effective_to": "2027-03-31"})
    assert eff.status_code == 200 and eff.json()["effective_from"] == "2026-04-01"
    # invalid window rejected
    bad = client.patch(f"/api/admin/gst-registrations/{rid}/effective", headers=auth_headers,
                       json={"effective_from": "2027-04-01", "effective_to": "2026-04-01"})
    assert bad.status_code == 422


def test_api_registration_requires_admin_permission(client, db, company):
    assert client.post("/api/admin/gst-registrations",
                       json={"company_id": str(company.id), "gstin": "27AAAAA0000A1Z5"}).status_code == 401
    tok = _limited_token(client, db, company.id, "gstnoperm", ["master.read"])
    h = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/admin/gst-registrations", headers=h,
                       json={"company_id": str(company.id), "gstin": "27AAAAA0000A1Z5",
                             "state_code": "27"}).status_code == 403
