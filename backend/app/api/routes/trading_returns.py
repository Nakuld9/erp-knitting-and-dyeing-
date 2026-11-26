"""Trading-fabric purchase & sales return API (Stage 6E closure).

Dedicated return documents with maker-checker approval. Permissions reuse the existing
trading RBAC: ``purchase.manage`` / ``sales.manage`` for create/submit/cancel,
``voucher.post`` to approve (which reverses stock + posts the debit/credit note, fail-
closed on missing GL mappings), ``voucher.reverse`` to reverse an approved return.
Company scoping is authoritative; posting stays blocked until the company's
TRADING_*_RETURN GL mappings are configured.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import get_company_db, require_permission
from app.models.core import User
from app.services import trading_returns as svc

router = APIRouter(prefix="/api/trading", tags=["trading-returns"])


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _raise(exc: Exception):
    msg = str(exc)
    if isinstance(exc, (svc.TradingReturnStateError, svc.TradingReturnOverReturn,
                        svc.TradingReturnPostingBlocked)):
        raise HTTPException(status.HTTP_409_CONFLICT, msg)
    if msg.strip().lower().endswith("not found"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, msg)
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, msg)


def _row(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        v = getattr(obj, col.name)
        if v is None:
            out[col.name] = None
        elif isinstance(v, uuid.UUID):
            out[col.name] = str(v)
        elif isinstance(v, (date, datetime)):
            out[col.name] = v.isoformat()
        else:
            out[col.name] = str(v) if type(v).__name__ == "Decimal" else v
    return out


def _full(obj) -> dict:
    d = _row(obj)
    d["lines"] = [_row(l) for l in obj.lines]
    return d


class PurchaseReturnLineIn(_Strict):
    grn_line_id: uuid.UUID
    quantity: float | str
    reason_code: str | None = None
    remarks: str | None = None


class PurchaseReturnIn(_Strict):
    return_number: str
    grn_id: uuid.UUID
    return_date: date
    reason: str | None = None
    factory_id: uuid.UUID | None = None
    lines: list[PurchaseReturnLineIn]


class CancelIn(_Strict):
    reason: str | None = None


class ReverseIn(_Strict):
    reason: str


# ------------------------------ purchase returns ----------------------------

@router.post("/purchase-returns", status_code=status.HTTP_201_CREATED)
def create_purchase_return(payload: PurchaseReturnIn, db: Session = Depends(get_company_db),
                           user: User = Depends(require_permission("purchase.manage"))):
    try:
        ret = svc.create_purchase_return(
            db, user.company_id, return_number=payload.return_number, grn_id=payload.grn_id,
            return_date=payload.return_date, reason=payload.reason, factory_id=payload.factory_id,
            lines=[l.model_dump() for l in payload.lines], created_by=user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "purchase return number already exists")
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _full(ret)


@router.get("/purchase-returns")
def list_purchase_returns(status_filter: str | None = None, grn_id: uuid.UUID | None = None,
                          limit: int = 100, offset: int = 0, db: Session = Depends(get_company_db),
                          user: User = Depends(require_permission("purchase.manage"))):
    rows = svc.list_purchase_returns(db, user.company_id, status=status_filter, grn_id=grn_id,
                                     limit=limit, offset=offset)
    return {"items": [_row(r) for r in rows]}


@router.get("/purchase-returns/{return_id}")
def get_purchase_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                        user: User = Depends(require_permission("purchase.manage"))):
    try:
        return _full(svc._get_pret(db, user.company_id, return_id))
    except svc.TradingReturnError as exc:
        _raise(exc)


@router.post("/purchase-returns/{return_id}/submit")
def submit_purchase_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                           user: User = Depends(require_permission("purchase.manage"))):
    try:
        ret = svc.submit_purchase_return(db, user.company_id, return_id, submitted_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/purchase-returns/{return_id}/approve")
def approve_purchase_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                            user: User = Depends(require_permission("voucher.post"))):
    try:
        ret = svc.approve_purchase_return(db, user.company_id, return_id, approved_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/purchase-returns/{return_id}/cancel")
def cancel_purchase_return(return_id: uuid.UUID, payload: CancelIn | None = None,
                           db: Session = Depends(get_company_db),
                           user: User = Depends(require_permission("purchase.manage"))):
    try:
        ret = svc.cancel_purchase_return(db, user.company_id, return_id,
                                         reason=(payload.reason if payload else None), cancelled_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/purchase-returns/{return_id}/reverse")
def reverse_purchase_return(return_id: uuid.UUID, payload: ReverseIn,
                            db: Session = Depends(get_company_db),
                            user: User = Depends(require_permission("voucher.reverse"))):
    try:
        ret = svc.reverse_purchase_return(db, user.company_id, return_id, reason=payload.reason,
                                          reversed_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


# ------------------------------- sales returns ------------------------------

class SalesReturnLineIn(_Strict):
    dispatch_line_id: uuid.UUID
    quantity: float | str
    unit_price: float | str = 0
    disposition: str | None = None
    tax_code_id: uuid.UUID | None = None
    remarks: str | None = None


class SalesReturnIn(_Strict):
    return_number: str
    dispatch_id: uuid.UUID
    return_date: date
    reason: str | None = None
    factory_id: uuid.UUID | None = None
    lines: list[SalesReturnLineIn]


@router.post("/sales-returns", status_code=status.HTTP_201_CREATED)
def create_sales_return(payload: SalesReturnIn, db: Session = Depends(get_company_db),
                        user: User = Depends(require_permission("sales.manage"))):
    try:
        ret = svc.create_sales_return(
            db, user.company_id, return_number=payload.return_number, dispatch_id=payload.dispatch_id,
            return_date=payload.return_date, reason=payload.reason, factory_id=payload.factory_id,
            lines=[l.model_dump() for l in payload.lines], created_by=user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "sales return number already exists")
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _full(ret)


@router.get("/sales-returns")
def list_sales_returns(status_filter: str | None = None, dispatch_id: uuid.UUID | None = None,
                       limit: int = 100, offset: int = 0, db: Session = Depends(get_company_db),
                       user: User = Depends(require_permission("sales.manage"))):
    rows = svc.list_sales_returns(db, user.company_id, status=status_filter, dispatch_id=dispatch_id,
                                  limit=limit, offset=offset)
    return {"items": [_row(r) for r in rows]}


@router.get("/sales-returns/{return_id}")
def get_sales_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                     user: User = Depends(require_permission("sales.manage"))):
    try:
        return _full(svc._get_sret(db, user.company_id, return_id))
    except svc.TradingReturnError as exc:
        _raise(exc)


@router.post("/sales-returns/{return_id}/submit")
def submit_sales_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                        user: User = Depends(require_permission("sales.manage"))):
    try:
        ret = svc.submit_sales_return(db, user.company_id, return_id, submitted_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/sales-returns/{return_id}/approve")
def approve_sales_return(return_id: uuid.UUID, db: Session = Depends(get_company_db),
                         user: User = Depends(require_permission("voucher.post"))):
    try:
        ret = svc.approve_sales_return(db, user.company_id, return_id, approved_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/sales-returns/{return_id}/cancel")
def cancel_sales_return(return_id: uuid.UUID, payload: CancelIn | None = None,
                        db: Session = Depends(get_company_db),
                        user: User = Depends(require_permission("sales.manage"))):
    try:
        ret = svc.cancel_sales_return(db, user.company_id, return_id,
                                      reason=(payload.reason if payload else None), cancelled_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)


@router.post("/sales-returns/{return_id}/reverse")
def reverse_sales_return(return_id: uuid.UUID, payload: ReverseIn,
                         db: Session = Depends(get_company_db),
                         user: User = Depends(require_permission("voucher.reverse"))):
    try:
        ret = svc.reverse_sales_return(db, user.company_id, return_id, reason=payload.reason,
                                       reversed_by=user.id)
        db.commit()
    except svc.TradingReturnError as exc:
        db.rollback(); _raise(exc)
    return _row(ret)
