"""Nơi duy nhất lắp ráp phụ thuộc (composition root).

Router chỉ gọi các hàm ở đây qua FastAPI Depends, nên tầng api không import SSI hay SQL trực tiếp.
Test thay thế bằng app.dependency_overrides[container.<hàm>].
"""
from functools import lru_cache

from sqlalchemy import Engine

from src.core.config import get_settings
from src.core.errors import AppError
from src.modules.alert.service import AlertService
from src.modules.anomaly.service import AnomalyService
from src.modules.flow.service import FlowService
from src.modules.health.service import HealthService
from src.modules.ingest.sectors import load_sector_overrides
from src.modules.ingest.service import IngestService
from src.modules.market.service import MarketService
from src.modules.recorder.process import RawProcessor
from src.modules.recorder.quality import check_day
from src.modules.recorder.raw import read_status, tail_records
from src.modules.report.service import ReportService
from src.modules.securities.service import SecuritiesService
from src.repositories.sql.alerts import SqlAlertRepository
from src.repositories.sql.daily_foreign import SqlDailyForeignRepository
from src.repositories.sql.db import make_engine, ping
from src.repositories.sql.index import SqlIndexRepository
from src.repositories.sql.intraday import SqlIndexIntradayRepository, SqlIntradayRoomRepository
from src.repositories.sql.model_runs import SqlModelRunRepository
from src.repositories.sql.securities import SqlSecurityRepository
from src.ssi.client import SSIClient


@lru_cache
def engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def ssi_client() -> SSIClient | None:
    settings = get_settings()
    return SSIClient(settings) if settings.has_ssi_credentials else None


def _ssi_token_ok() -> bool:
    client = ssi_client()
    return client is not None and bool(client.access_token())


def _quality_check(daily: SqlDailyForeignRepository, securities: SqlSecurityRepository):
    """Chất lượng bản tin room một ngày (từ file thô của bộ ghi), dùng cho /health/data-quality và báo cáo PDF."""
    raw_dir = get_settings().raw_dir

    def quality(day):
        expected = [s.symbol for s in securities.list(in_vn30=True)]
        return check_day(raw_dir, day, expected, daily)

    return quality


def health_service() -> HealthService:
    settings = get_settings()
    db = engine()
    daily, securities = SqlDailyForeignRepository(db), SqlSecurityRepository(db)
    return HealthService(
        db_ping=lambda: ping(db),
        ssi_token_ok=_ssi_token_ok,
        recorder_status=lambda: read_status(settings.raw_dir),
        daily_repo=daily,
        quality=_quality_check(daily, securities),
        recent_room=lambda day, limit: tail_records(settings.raw_dir, day, "room", limit),
    )


def ingest_service() -> IngestService:
    client = ssi_client()
    if client is None:
        raise AppError("ssi_not_configured", "Thiếu SSI_API_KEY/SSI_API_SECRET trong .env", 503)
    db = engine()
    return IngestService(client, SqlSecurityRepository(db), SqlDailyForeignRepository(db), SqlIndexRepository(db),
                         load_sector_overrides())


def securities_service() -> SecuritiesService:
    return SecuritiesService(SqlSecurityRepository(engine()))


def flow_service() -> FlowService:
    db = engine()
    return FlowService(SqlDailyForeignRepository(db), SqlSecurityRepository(db), SqlIntradayRoomRepository(db))


def market_service() -> MarketService:
    db = engine()
    return MarketService(SqlIndexRepository(db), SqlIndexIntradayRepository(db))


def alert_service() -> AlertService:
    db = engine()
    return AlertService(SqlDailyForeignRepository(db), SqlSecurityRepository(db), SqlAlertRepository(db))


def anomaly_service() -> AnomalyService:
    db = engine()
    return AnomalyService(SqlDailyForeignRepository(db), SqlIndexRepository(db), SqlSecurityRepository(db),
                          SqlModelRunRepository(db), SqlAlertRepository(db), get_settings().model_dir)


def report_service() -> ReportService:
    db = engine()
    daily, securities = SqlDailyForeignRepository(db), SqlSecurityRepository(db)
    return ReportService(daily, securities, flow_service(), alert_service(), anomaly_service(),
                         _quality_check(daily, securities))


def raw_processor() -> RawProcessor:
    db = engine()
    return RawProcessor(get_settings().raw_dir, SqlIntradayRoomRepository(db), SqlIndexIntradayRepository(db))
