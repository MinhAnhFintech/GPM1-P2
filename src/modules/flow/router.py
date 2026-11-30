from datetime import date

from fastapi import APIRouter, Depends, Query

from src import container
from src.core.schemas import ListOut
from src.modules.flow.schemas import (FlowPointOut, FlowSummaryOut, HeatmapOut, IntradayAlertOut, IntradayPointOut,
                                      NetHistoryOut, RankingRow)
from src.modules.flow.service import FlowService

router = APIRouter(prefix="/flow", tags=["flow"])


@router.get("/summary", response_model=FlowSummaryOut)
def summary(date: date | None = None, service: FlowService = Depends(container.flow_service)):
    """3 KPI cho dashboard. Bỏ trống `date` = phiên mới nhất."""
    return service.summary(date)


@router.get("/net-history", response_model=NetHistoryOut)
def net_history(end: date | None = None, service: FlowService = Depends(container.flow_service)):
    """Bối cảnh dài hạn: ròng cả rổ VN30 từng phiên từ đầu dữ liệu tới `end` (mặc định phiên mới nhất):
    số phiên mua / bán ròng và tổng ròng, cả giai đoạn và từng năm."""
    return service.net_history(end)


@router.get("/ranking", response_model=ListOut[RankingRow])
def ranking(date: date | None = None, side: str = Query("buy", pattern="^(buy|sell)$"),
            limit: int = Query(10, ge=1, le=30), window: int = Query(1, description="1, 5 hoặc 20 phiên"),
            service: FlowService = Depends(container.flow_service)):
    return service.ranking(date, side, limit, window)


@router.get("/symbol/{symbol}", response_model=ListOut[FlowPointOut])
def symbol_series(symbol: str, start: date | None = None, end: date | None = None,
                  service: FlowService = Depends(container.flow_service)):
    return service.symbol_series(symbol, start, end)


@router.get("/intraday-days", response_model=ListOut[date])
def intraday_days(start: date | None = None, end: date | None = None,
                  service: FlowService = Depends(container.flow_service)):
    """Các ngày có dữ liệu trong phiên (bộ ghi có chạy lúc đó), mới nhất trước. Dữ liệu trong phiên là tuỳ chọn."""
    return service.intraday_days(start, end)


@router.get("/intraday", response_model=ListOut[IntradayPointOut])
def intraday_snapshot(date: date | None = None, service: FlowService = Depends(container.flow_service)):
    """Luỹ kế trong phiên mới nhất của từng mã VN30 (mặc định hôm nay)."""
    return service.intraday_snapshot(date)


@router.get("/intraday-alerts", response_model=ListOut[IntradayAlertOut])
def intraday_alerts(date: date | None = None, include_all: bool = False,
                    service: FlowService = Depends(container.flow_service)):
    """Mã có ròng từ đầu phiên ≥ 2 lần (Chú ý) / 3 lần (Mạnh) TB |ròng| một ngày của 20 phiên trước, và ≥ 10 tỷ.
    Mức thường ngày lấy từ số cuối ngày nên không cần lịch sử dữ liệu trong phiên. `include_all` = trả mọi mã."""
    return service.intraday_alerts(date, include_all)


@router.get("/intraday/{symbol}", response_model=ListOut[IntradayPointOut])
def intraday_symbol(symbol: str, date: date | None = None, service: FlowService = Depends(container.flow_service)):
    return service.intraday_symbol(symbol, date)


@router.get("/sector-heatmap", response_model=HeatmapOut)
def sector_heatmap(start: date | None = None, end: date | None = None,
                   service: FlowService = Depends(container.flow_service)):
    return service.sector_heatmap(start, end)
