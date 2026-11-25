"""Chạy: uvicorn src.api.main:app --port 8001"""
from fastapi import FastAPI

from src.core.config import get_settings
from src.core.errors import install_error_handlers
from src.core.log import setup_logging
from src.modules.alert.router import router as alert_router
from src.modules.anomaly.router import router as anomaly_router
from src.modules.flow.router import router as flow_router
from src.modules.health.router import router as health_router
from src.modules.ingest.router import router as ingest_router
from src.modules.market.router import router as market_router
from src.modules.report.router import router as report_router
from src.modules.securities.router import router as securities_router


def create_app() -> FastAPI:
    setup_logging(get_settings().log_level)
    app = FastAPI(title="Foreign Flow Radar", version="0.1.0")
    install_error_handlers(app)
    for router in (health_router, ingest_router, securities_router, flow_router, market_router, alert_router,
                   anomaly_router, report_router):
        app.include_router(router)
    return app


app = create_app()
