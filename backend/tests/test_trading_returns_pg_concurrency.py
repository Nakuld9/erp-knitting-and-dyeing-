"""Stage 6E — PostgreSQL concurrency acceptance for trading-return approval.

SQLite implements neither advisory locks nor row-level FOR UPDATE, so these proofs
need a real PostgreSQL server. They run ONLY when PG_TEST_URL points at one;
otherwise they are skipped. A disposable cluster must be approved first:

    PG_TEST_URL='postgresql+psycopg2://erp@/erp_test?host=/tmp/pgtest/sock&port=54329' \
        pytest tests/test_trading_returns_pg_concurrency.py

Invariants proven:
* Two simultaneous approvals of the SAME submitted purchase return reverse stock
  ONCE and post ONE debit-note voucher (return row lock + voucher-ref idempotency).
* Two DISTINCT purchase returns on the same GRN line that together exceed the
  received quantity cannot both approve (eligibility re-checked under lock), so the
  item is never over-returned below zero.
"""
from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

PG_URL = os.environ.get("PG_TEST_URL")
pytestmark = pytest.mark.skipif(not PG_URL, reason="PG_TEST_URL not set (needs a real PostgreSQL)")

OD = date(2026, 11, 14)
D = Decimal


def _engine_session():
    from app.models import Base
    engine = create_engine(PG_URL, future=True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, future=True)


def _seeded(Session):
    from app.seed.seed import run_seed
    from app.models.core import Company
    from app.models.accounting import AccountType, ChartOfAccount, PostingRule
    from app.models.masters import Supplier, Warehouse
    from app.models.hybrid import WarehouseCategory
    from app.services import trading
    with Session() as s:
        run_seed(s, fy_start_year=2026)
        cid = s.execute(select(Company)).scalars().first().id
        s.add(ChartOfAccount(company_id=cid, code="1105", name="Trading Fabric Inventory",
                             account_type=AccountType.ASSET.value, is_group=False,
                             allow_posting=True, is_active=True, is_control=True))
        # TRADING_GRN + TRADING_PURCHASE_RETURN mappings (reuse seeded GST/payable accounts)
        for event in ("TRADING_GRN", "TRADING_PURCHASE_RETURN"):
            for slot, code in {"inventory": "1105", "input_cgst": "1121", "input_sgst": "1122",
                               "input_igst": "1123", "payable": "2010"}.items():
                s.add(PostingRule(company_id=cid, event_type=event, role=slot, account_code=code))
        sup = Supplier(company_id=cid, code="PGSUP", name="PG Supplier", state_code="03")
        wh = Warehouse(company_id=cid, code="PG-RWH", name="PG Trading", kind="STORE",
                       category=WarehouseCategory.TRADING.value)
        s.add_all([sup, wh]); s.flush()
        item = trading.create_trading_item(s, cid, code="PG-TR", name="PG Trading Fabric")
        s.commit()
        return cid, sup.id, item.id, wh.id


def _approved_grn(Session, cid, sup_id, item_id, wh_id, number, qty, rate):
    from app.services import trading_purchase as tp
    with Session() as s:
        g = tp.create_trading_grn(s, cid, supplier_id=sup_id, number=number, grn_date=OD,
                                  supplier_invoice_no="INV-" + number,
                                  lines=[{"trading_item_id": item_id, "warehouse_id": wh_id,
                                          "qty_received": qty, "rate": rate, "tax_code_id": None}])
        tp.submit_trading_grn(s, cid, g.id)
        tp.approve_trading_grn(s, cid, g.id)
        s.commit()
        return g.id, g.lines[0].id


def _submitted_pret(Session, cid, grn_id, grn_line_id, number, qty):
    from app.services import trading_returns as tr
    with Session() as s:
        r = tr.create_purchase_return(s, cid, return_number=number, grn_id=grn_id, return_date=OD,
                                      lines=[{"grn_line_id": grn_line_id, "quantity": qty}],
                                      created_by=uuid.uuid4())
        tr.submit_purchase_return(s, cid, r.id, submitted_by=r.created_by)
        s.commit()
        return r.id


def _balance(Session, cid, item_id):
    from app.services import inventory
    from app.models.inventory import ItemType
    with Session() as s:
        return inventory.balance(s, company_id=cid, item_type=ItemType.TRADING_FABRIC,
                                 item_id=item_id)["qty_on_hand"]


def test_concurrent_same_return_approves_once(Session=None):
    from app.services import trading_returns as tr
    from app.models.accounting import Voucher
    engine, Session = _engine_session()
    cid, sup_id, item_id, wh_id = _seeded(Session)
    grn_id, gl_id = _approved_grn(Session, cid, sup_id, item_id, wh_id, "GRN-PGC", "100", "100")
    rid = _submitted_pret(Session, cid, grn_id, gl_id, "PR-PGC", "100")

    def _approve():
        with Session() as s:
            try:
                tr.approve_purchase_return(s, cid, rid, approved_by=uuid.uuid4())
                s.commit()
                return "ok"
            except Exception as exc:                      # noqa: BLE001
                s.rollback()
                return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(lambda _: _approve(), range(2)))

    # exactly one debit-note voucher, stock reversed exactly once (100 -> 0)
    with Session() as s:
        vcount = s.execute(select(func.count()).select_from(Voucher).where(
            Voucher.company_id == cid, Voucher.posting_reference == "TPRET:PR-PGC")).scalar()
    assert vcount == 1
    assert _balance(Session, cid, item_id) == D("0.000000")
    engine.dispose()


def test_concurrent_distinct_returns_cannot_over_return(Session=None):
    from app.services import trading_returns as tr
    engine, Session = _engine_session()
    cid, sup_id, item_id, wh_id = _seeded(Session)
    grn_id, gl_id = _approved_grn(Session, cid, sup_id, item_id, wh_id, "GRN-PGO", "100", "100")
    # two returns of 60 each on the same GRN line; only 100 was received
    r1 = _submitted_pret(Session, cid, grn_id, gl_id, "PR-PGO1", "60")
    r2 = _submitted_pret(Session, cid, grn_id, gl_id, "PR-PGO2", "60")

    def _approve(rid):
        with Session() as s:
            try:
                tr.approve_purchase_return(s, cid, rid, approved_by=uuid.uuid4())
                s.commit()
                return "ok"
            except Exception as exc:                      # noqa: BLE001
                s.rollback()
                return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(_approve, [r1, r2]))

    # at most one can succeed (60+60 > 100); the other is blocked as over-return
    assert results.count("ok") == 1
    bal = _balance(Session, cid, item_id)
    assert bal == D("40.000000")                          # exactly one 60-unit reversal applied
    engine.dispose()
