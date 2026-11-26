"""Stage 6E — trading returns & reports HTTP API (lifecycle + backend-enforced RBAC)."""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select

from app.core.security import hash_password
from app.models.core import Permission, Role, User
from app.services import trading_returns as tr
from tests.test_trading_returns import (
    _trade_wh, _item, _approved_grn, _bal,
    _configure_grn_accounts, _configure_pret_accounts, OD,
)

ODS = "2026-11-14"


def _user_token(client, db, cid, username, perm_codes):
    perms = db.execute(select(Permission).where(Permission.code.in_(perm_codes))).scalars().all()
    role = Role(code=f"R_{username}", name=username)
    for p in perms:
        role.permissions.append(p)
    u = User(username=username, email=f"{username}@demo.local", full_name=username,
             hashed_password=hash_password("passpass123"), is_active=True, is_superuser=False, company_id=cid)
    u.roles.append(role); db.add(u); db.commit()
    return client.post("/api/auth/login",
                       data={"username": username, "password": "passpass123"}).json()["access_token"]


def test_unauthenticated_endpoints_rejected(client):
    assert client.get("/api/trading/reports").status_code == 401
    assert client.get("/api/trading/purchase-returns").status_code == 401
    assert client.get("/api/trading/sales-returns").status_code == 401


def test_purchase_return_lifecycle_via_api(client, db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "API-PR"); wh = _trade_wh(db, cid, "WH-APIPR")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-APIPR", qty="100", rate="100", tax_id=tax)
    db.commit()
    # maker-checker: distinct users (approver must differ from submitter)
    maker = {"Authorization": f"Bearer {_user_token(client, db, cid, 'apr_maker', ['purchase.manage'])}"}
    checker = {"Authorization": f"Bearer {_user_token(client, db, cid, 'apr_checker', ['voucher.post'])}"}

    # create
    r = client.post("/api/trading/purchase-returns", headers=maker, json={
        "return_number": "APR-1", "grn_id": str(g.id), "return_date": ODS,
        "lines": [{"grn_line_id": str(g.lines[0].id), "quantity": "40", "reason_code": "DAMAGED"}]})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["status"] == "DRAFT" and len(r.json()["lines"]) == 1
    # duplicate number -> 409 (unique violation surfaced cleanly)
    dup = client.post("/api/trading/purchase-returns", headers=maker, json={
        "return_number": "APR-1", "grn_id": str(g.id), "return_date": ODS,
        "lines": [{"grn_line_id": str(g.lines[0].id), "quantity": "1"}]})
    assert dup.status_code == 409
    # submit (maker) then approve (checker)
    assert client.post(f"/api/trading/purchase-returns/{rid}/submit", headers=maker).status_code == 200
    ap = client.post(f"/api/trading/purchase-returns/{rid}/approve", headers=checker)
    assert ap.status_code == 200, ap.text
    assert ap.json()["status"] == "APPROVED"
    db.expire_all()
    assert _bal(db, cid, it.id) == 60  # 100 - 40 reversed

    # list + get
    lst = client.get("/api/trading/purchase-returns", headers=maker)
    assert lst.status_code == 200 and any(x["return_number"] == "APR-1" for x in lst.json()["items"])
    got = client.get(f"/api/trading/purchase-returns/{rid}", headers=maker)
    assert got.status_code == 200 and got.json()["cost_reversed"] == "4000.00"


def test_missing_mapping_returns_409_via_api(client, db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid)                       # NO return mappings
    it = _item(db, cid, "API-GATE"); wh = _trade_wh(db, cid, "WH-APIGATE")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-APIGATE", qty="50", rate="100", tax_id=tax)
    db.commit()
    maker = {"Authorization": f"Bearer {_user_token(client, db, cid, 'gate_maker', ['purchase.manage'])}"}
    checker = {"Authorization": f"Bearer {_user_token(client, db, cid, 'gate_checker', ['voucher.post'])}"}
    r = client.post("/api/trading/purchase-returns", headers=maker, json={
        "return_number": "APR-GATE", "grn_id": str(g.id), "return_date": ODS,
        "lines": [{"grn_line_id": str(g.lines[0].id), "quantity": "50"}]})
    rid = r.json()["id"]
    client.post(f"/api/trading/purchase-returns/{rid}/submit", headers=maker)
    blocked = client.post(f"/api/trading/purchase-returns/{rid}/approve", headers=checker)
    assert blocked.status_code == 409, blocked.text       # fail-closed CA gate
    assert "mapping" in blocked.json()["detail"].lower()


def test_rbac_enforced_on_returns(client, db, demo):
    cid = demo["company_id"]; sup = demo["supplier_id"]; tax = demo["tax_id"]
    _configure_grn_accounts(db, cid); _configure_pret_accounts(db, cid)
    it = _item(db, cid, "API-RBAC"); wh = _trade_wh(db, cid, "WH-APIRBAC")
    g = _approved_grn(db, cid, sup, it, wh, number="GRN-APIRBAC", qty="30", rate="100", tax_id=tax)
    db.commit()
    # a user with purchase.manage but NOT voucher.post
    tok = _user_token(client, db, cid, "pr_maker", ["purchase.manage"])
    h = {"Authorization": f"Bearer {tok}"}
    r = client.post("/api/trading/purchase-returns", headers=h, json={
        "return_number": "RBAC-1", "grn_id": str(g.id), "return_date": ODS,
        "lines": [{"grn_line_id": str(g.lines[0].id), "quantity": "30"}]})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post(f"/api/trading/purchase-returns/{rid}/submit", headers=h).status_code == 200
    # approval requires voucher.post -> 403
    assert client.post(f"/api/trading/purchase-returns/{rid}/approve", headers=h).status_code == 403
    # and this user cannot read reports (needs report.read)
    assert client.get("/api/trading/reports/stock", headers=h).status_code == 403


def test_reports_endpoints_and_exports(client, auth_headers, db, demo):
    cid = demo["company_id"]
    cat = client.get("/api/trading/reports", headers=auth_headers)
    assert cat.status_code == 200 and len(cat.json()["reports"]) >= 12
    js = client.get("/api/trading/reports/stock", headers=auth_headers)
    assert js.status_code == 200 and "columns" in js.json()
    xl = client.get("/api/trading/reports/stock?format=excel", headers=auth_headers)
    assert xl.status_code == 200 and xl.content[:2] == b"PK"
    pdf = client.get("/api/trading/reports/purchase_return?format=pdf", headers=auth_headers)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # unknown report -> 404
    assert client.get("/api/trading/reports/bogus", headers=auth_headers).status_code == 404
    # bad format -> 422
    assert client.get("/api/trading/reports/stock?format=xml", headers=auth_headers).status_code == 422
