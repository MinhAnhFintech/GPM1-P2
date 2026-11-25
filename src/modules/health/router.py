from datetime import date

from fastapi import APIRouter, Depends

from src import container
from src.modules.health.schemas import DataQualityOut, HealthOut
from src.modules.health.service import HealthService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(service: HealthService = Depends(container.health_service)) -> HealthOut:
    return service.check()


@router.get("/health/data-quality", response_model=DataQualityOut)
def data_quality(date: date | None = None, service: HealthService = Depends(container.health_service)):
    """Chất lượng bản tin room của một ngày (mặc định hôm nay), tính từ file thô của bộ ghi."""
    return service.data_quality(date)
