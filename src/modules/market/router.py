from datetime import date

from fastapi import APIRouter, Depends

from src import container
from src.core.schemas import ListOut
from src.modules.market.schemas import IndexPointOut, LiveIndexOut
from src.modules.market.service import MarketService

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/index", response_model=ListOut[IndexPointOut])
def index_series(index: str = "VNINDEX", start: date | None = None, end: date | None = None,
                 service: MarketService = Depends(container.market_service)):
    return service.index_series(index, start, end)


@router.get("/live", response_model=LiveIndexOut)
def live(index: str = "VNINDEX", date: date | None = None,
         service: MarketService = Depends(container.market_service)):
    """Giá trị chỉ số mới nhất trong phiên (từ bản tin indexsummary của bộ ghi)."""
    return service.live(index, date)
