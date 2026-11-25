from datetime import date

from fastapi import APIRouter, Depends, Query

from src import container
from src.core.schemas import ListOut
from src.modules.alert.rules import AlertConfig
from src.modules.alert.schemas import AlertOut, AlertRunIn, AlertRunOut
from src.modules.alert.service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=ListOut[AlertOut])
def list_alerts(date: date | None = None, level: str | None = Query(None, pattern="^(high|medium|low)$"),
                symbol: str | None = None, sector: str | None = None,
                days: int = Query(1, ge=1, le=365, description="số ngày lịch tính lùi từ `date`"),
                service: AlertService = Depends(container.alert_service)):
    """Bỏ trống `date` = ngày có cảnh báo mới nhất."""
    return service.list(date, level, symbol, sector, days)


@router.post("/run", response_model=AlertRunOut)
def run_alerts(body: AlertRunIn = AlertRunIn(), service: AlertService = Depends(container.alert_service)):
    return service.run(body.date, body.start, body.end)


@router.get("/config", response_model=AlertConfig)
def alert_config(service: AlertService = Depends(container.alert_service)):
    return service.config
