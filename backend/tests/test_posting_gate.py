"""CFO control A-1 — company accounting posting gate (default OFF, fail-closed).

These tests exercise the REAL gate (module marker ``real_posting_gate`` opts out of the
suite-wide auto-enable fixture), so they prove: posting and reversal are refused when the gate
is OFF or unconfigured; enabling an isolated company permits posting; one company's gate never
affects another; blocking creates no voucher/GL change; idempotent re-posting still returns the
existing voucher; and the enable/disable API is permissioned and audited.
"""
from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import func, select

from app.core.security import hash_password
from app.models.accounting import Voucher
from app.models.audit import AuditLog
from app.models.core import Permission, Role, User
from app.services.accounting import posting_engine as pe
from app.services.accounting import posting_gate as gate

pytestmark = pytest.mark.real_posting_gate
VD = date(2026, 6, 15)


def _vt_code(db):
    from app.models.accounting import VoucherType
    return db.execute(select(VoucherType.code)).scalars().first()


def _req(cid, vt, ref):
    return pe.PostingRequest(
        company_id=cid, voucher_type_code=vt, voucher_date=VD, posting_reference=ref,
        narration="gate test",
        lines=[pe.PostingLine("1020", debit=100), pe.PostingLine("3010", credit=100)])


# ----------------------------- enforcement ----------------------------------

def test_posting_refused_when_gate_off_by_default(db, company):
    cid = company.id
    assert gate.is_posting_enabled(db, cid) is False          # default OFF, unconfigured
    v0 = db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar()
    with pytest.raises(gate.PostingDisabledError):
        pe.post_voucher(db, _req(cid, _vt_code(db), "GATE-OFF-1"))
    # nothing posted
    assert db.execute(select(func.count()).select_from(Voucher).where(Voucher.company_id == cid)).scalar() == v0


def test_missing_company_context_is_fail_closed(db):
    assert gate.is_posting_enabled(db, None) is False
    with pytest.raises(gate.PostingDisabledError):
        gate.require_posting_enabled(db, None)
    with pytest.raises(gate.PostingDisabledError):
        gate.require_posting_enabled(db, uuid.uuid4())         # unknown company → no row → OFF


def test_enable_permits_posting_then_disable_re_arms(db, company):
    cid = company.id
    vt = _vt_code(db)
    gate.enable_posting(db, cid, actor_id=uuid.uuid4(), reason="UAT company, approvals complete")
    assert gate.is_posting_enabled(db, cid) is True
    v = pe.post_voucher(db, _req(cid, vt, "GATE-ON-1"))        # now permitted
    assert v.id is not None
    # disable re-arms the control
    gate.disable_posting(db, cid, actor_id=uuid.uuid4(), reason="pause")
    assert gate.is_posting_enabled(db, cid) is False
    with pytest.raises(gate.PostingDisabledError):
        pe.post_voucher(db, _req(cid, vt, "GATE-ON-2"))


def test_enable_requires_reason(db, company):
    with pytest.raises(ValueError):
        gate.enable_posting(db, company.id, actor_id=uuid.uuid4(), reason="   ")


def test_reversal_is_gated_too(db, company):
    cid = company.id; vt = _vt_code(db)
    gate.enable_posting(db, cid, actor_id=uuid.uuid4(), reason="enable to create a voucher")
    v = pe.post_voucher(db, _req(cid, vt, "REV-SRC"))
    gate.disable_posting(db, cid, actor_id=uuid.uuid4(), reason="now block")
    with pytest.raises(gate.PostingDisabledError):               # reversal is a NEW posting → gated
        pe.reverse_voucher(db, v.id, reason="try reverse while off")


def test_idempotent_repost_returns_existing_even_when_off(db, company):
    cid = company.id; vt = _vt_code(db)
    gate.enable_posting(db, cid, actor_id=uuid.uuid4(), reason="post once")
    v1 = pe.post_voucher(db, _req(cid, vt, "IDEMP-1"))
    gate.disable_posting(db, cid, actor_id=uuid.uuid4(), reason="off")
    v2 = pe.post_voucher(db, _req(cid, vt, "IDEMP-1"))           # same reference → returns existing
    assert v2.id == v1.id                                        # no error, no new voucher


def test_enable_disable_are_audited(db, company):
    cid = company.id
    gate.enable_posting(db, cid, actor_id=uuid.uuid4(), reason="go-live approved")
    gate.disable_posting(db, cid, actor_id=uuid.uuid4(), reason="maintenance")
    db.flush()
    actions = db.execute(select(AuditLog.action).where(AuditLog.company_id == cid)).scalars().all()
    assert "POSTING_GATE_ENABLED" in actions and "POSTING_GATE_DISABLED" in actions


# ----------------------------- isolation ------------------------------------

def test_one_company_gate_does_not_affect_another(db):
    from app.models.core import Company
    a = db.execute(select(Company).where(Company.code == "DEMO")).scalar_one()
    b = Company(code="GATEB", name="Gate B Co", state_code="03", currency="INR")
    db.add(b); db.flush()
    gate.enable_posting(db, a.id, actor_id=uuid.uuid4(), reason="A only")
    assert gate.is_posting_enabled(db, a.id) is True
    assert gate.is_posting_enabled(db, b.id) is False            # B unaffected


# ------------------------------- API ----------------------------------------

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


def test_api_status_default_and_enable_disable(client, auth_headers, db, company):
    s = client.get("/api/accounting/posting-gate", headers=auth_headers)
    assert s.status_code == 200 and s.json()["enabled"] is False and s.json()["configured"] is False
    en = client.post("/api/accounting/posting-gate/enable", headers=auth_headers,
                     json={"reason": "approvals complete"})
    assert en.status_code == 200 and en.json()["enabled"] is True
    dis = client.post("/api/accounting/posting-gate/disable", headers=auth_headers, json={"reason": "pause"})
    assert dis.status_code == 200 and dis.json()["enabled"] is False


def test_api_enable_requires_permission(client, db, company):
    # unauthenticated
    assert client.post("/api/accounting/posting-gate/enable", json={"reason": "x"}).status_code == 401
    # authenticated but without admin.manage
    tok = _user_token(client, db, company.id, "noperm", ["report.read"])
    h = {"Authorization": f"Bearer {tok}"}
    assert client.post("/api/accounting/posting-gate/enable", headers=h, json={"reason": "x"}).status_code == 403
    assert client.get("/api/accounting/posting-gate", headers=h).status_code == 403
