"""Nội bộ: dùng cho script và quản trị. Gọi đồng bộ, VN30 × 1 năm mất khoảng 10 giây, chỉ số × 1 năm ~1 phút."""
from fastapi import APIRouter, Depends

from src import container
from src.modules.ingest.schemas import (IngestDailyIn, IngestDailyOut, IngestIndexIn, IngestIndexOut,
                                        IngestSecuritiesIn, IngestSecuritiesOut)
from src.modules.ingest.service import IngestService

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/securities", response_model=IngestSecuritiesOut)
def ingest_securities(body: IngestSecuritiesIn = IngestSecuritiesIn(),
                      service: IngestService = Depends(container.ingest_service)):
    return service.ingest_securities(body.board, body.basket)


@router.post("/daily", response_model=IngestDailyOut)
def ingest_daily(body: IngestDailyIn, service: IngestService = Depends(container.ingest_service)):
    return service.ingest_daily(body.start, body.end, body.symbols, body.basket)


@router.post("/index", response_model=IngestIndexOut)
def ingest_index(body: IngestIndexIn, service: IngestService = Depends(container.ingest_service)):
    return service.ingest_index(body.index, body.start, body.end)
