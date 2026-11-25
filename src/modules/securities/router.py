from fastapi import APIRouter, Depends, Query

from src import container
from src.core.schemas import ListOut
from src.modules.securities.schemas import SectorOut, SecurityOut
from src.modules.securities.service import SecuritiesService

router = APIRouter(tags=["securities"])


@router.get("/securities", response_model=ListOut[SecurityOut])
def list_securities(basket: str | None = Query(None, examples=["VN30"]), sector: str | None = None,
                    service: SecuritiesService = Depends(container.securities_service)):
    return service.list(basket, sector)


@router.get("/sectors", response_model=ListOut[SectorOut])
def list_sectors(basket: str | None = Query("VN30"),
                 service: SecuritiesService = Depends(container.securities_service)):
    return service.sectors(basket)
