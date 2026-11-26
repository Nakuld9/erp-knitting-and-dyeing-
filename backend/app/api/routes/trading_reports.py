"""Operational trading-fabric reports & registers API (Stage 6E closure).

Twelve read-only registers over the trading-native tables, rendered to JSON, Excel or
PDF through the shared exporters. Read-only: guarded by ``report.read``. Company scoping
is authoritative (``get_company_db`` + ``user.company_id``); optional filters narrow the
result without widening visibility across companies/factories.
"""
from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.deps import get_company_db, require_permission
from app.models.core import User
from app.services import trading_reports as svc

router = APIRouter(prefix="/api/trading/reports", tags=["trading-reports"])

_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("")
def list_reports(user: User = Depends(require_permission("report.read"))):
    """The available operational trading registers (keys usable in /{report_key})."""
    return {"reports": sorted(svc.REPORTS)}


@router.get("/{report_key}")
def report(report_key: str, format: str = "json",
           factory_id: uuid.UUID | None = None,
           warehouse_id: uuid.UUID | None = None,
           date_from: date | None = None, date_to: date | None = None,
           item_id: uuid.UUID | None = None, supplier_id: uuid.UUID | None = None,
           customer_id: uuid.UUID | None = None, status_filter: str | None = None,
           db: Session = Depends(get_company_db),
           user: User = Depends(require_permission("report.read"))):
    try:
        rep = svc.build(
            db, user.company_id, report_key, factory_id=factory_id, warehouse_id=warehouse_id,
            date_from=date_from, date_to=date_to, item_id=item_id, supplier_id=supplier_id,
            customer_id=customer_id, status=status_filter)
    except svc.TradingReportError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    if format == "json":
        return rep
    if format == "excel":
        return Response(content=svc.to_excel(rep), media_type=_XLSX, headers={
            "Content-Disposition": f'attachment; filename="trading_{report_key}.xlsx"'})
    if format == "pdf":
        return Response(content=svc.to_pdf(rep), media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="trading_{report_key}.pdf"'})
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "format must be json, excel or pdf")
