"""Báo cáo PDF: endpoint (repo memory), chữ tiếng Việt đọc ngược được, ngày không có dữ liệu, nút trên dashboard."""
import io
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from src import container
from src.api.main import app
from src.app import common
from src.app.api_client import ApiError
from src.core.config import VN_TZ
from src.domain.models import Alert, DailyForeign, Security
from src.modules.alert.service import AlertService
from src.modules.anomaly.service import AnomalyService
from src.modules.flow.service import FlowService
from src.modules.report.service import ReportService
from src.repositories.memory.alerts import MemoryAlertRepository
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.index import MemoryIndexRepository
from src.repositories.memory.model_runs import MemoryModelRunRepository
from src.repositories.memory.securities import MemorySecurityRepository

DAY = date(2026, 11, 16)          # thứ Hai
SATURDAY = date(2026, 11, 14)
SSI_BLANK = date(2026, 11, 13)    # có phiên nhưng SSI để trống khối ngoại (như 09/04/2025)
ROOT = Path(__file__).resolve().parents[1]


def _row(symbol, day, buy, sell, deal=0):
    return DailyForeign(date=day, symbol=symbol, close_adj=50000.0, pct_change=1.0, match_val=500_000_000_000,
                        fbuy_val=buy, fsell_val=sell, deal_val=deal, room_total=1_000_000, room_left=400_000)


def make_service(tmp_path, quality=None) -> ReportService:
    securities = MemorySecurityRepository([
        Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
        Security("ACB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True),
        Security("GVR", "HOSE", "stock", sector="Hoá chất", in_vn30=True),
    ])
    daily = MemoryDailyForeignRepository([
        _row("FPT", DAY, 25_000_000_000, 5_000_000_000, deal=1_000_000_000),
        _row("ACB", DAY, 10_000_000_000, 47_380_200_000),
        DailyForeign(date=DAY, symbol="GVR", close_adj=29000.0, match_val=1_000_000_000),   # SSI để trống
        DailyForeign(date=SSI_BLANK, symbol="FPT", close_adj=50000.0, match_val=1),          # cả phiên trống
    ])
    alerts = MemoryAlertRepository()
    alerts.replace_range(DAY, DAY, ["zscore"], [Alert(
        date=DAY, symbol="FPT", level="high", source="zscore", direction="buy", score=3.2,
        reasons=[{"indicator": "zscore", "value": 3.2, "threshold": 2.0, "level": "high",
                  "text": "Ròng 20.000.000.000 đ, z = 3,20 so với 20 phiên trước"}])])
    anomaly = AnomalyService(daily, MemoryIndexRepository(), securities, MemoryModelRunRepository(), alerts, tmp_path)
    return ReportService(daily, securities, FlowService(daily, securities), AlertService(daily, securities, alerts),
                         anomaly, quality or (lambda d: {"messages": 0}),
                         clock=lambda: datetime(2026, 11, 16, 16, 5, tzinfo=VN_TZ))


@pytest.fixture
def client(tmp_path):
    def use(**kwargs):
        app.dependency_overrides[container.report_service] = lambda: make_service(tmp_path, **kwargs)
        return TestClient(app)
    yield use
    app.dependency_overrides.clear()


def _text(content: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)


def test_daily_pdf_is_a_pdf_with_vietnamese_text(client):
    res = client().get("/report/daily.pdf", params={"date": str(DAY)})
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert 'filename="ffr_2026-11-16.pdf"' in res.headers["content-disposition"]
    assert res.content.startswith(b"%PDF")
    text = _text(res.content)
    for expected in ("Báo cáo khối ngoại VN30", "Khối ngoại mua", "Khối ngoại ròng", "Thứ Hai, 16/11/2026",
                     "Top 5 mã được mua ròng", "Công nghệ", "Ngân hàng", "Thống kê (z-score)",
                     "Ròng 20.000.000.000 đ, z = 3,20", "chưa có mô hình học máy", "Mã thiếu số liệu khối ngoại: GVR",
                     "Tạo lúc 16:05 16/11/2026"):
        assert expected in text, expected
    # giải thích con số: dấu, đơn vị, bối cảnh dài hạn, bảng cách đọc (cùng nội dung với dashboard)
    for expected in ("số âm (đỏ) là bán ròng", "Đơn vị: đồng", "Bối cảnh: Từ", "Cách đọc số liệu", "Room đã dùng",
                     "Khối ngoại trên rổ VN30 theo từng năm"):
        assert expected in text, expected
    # số đồng đầy đủ kiểu Việt Nam, cùng helper với dashboard (GVR trống không tính)
    assert "35.000.000.000 đ" in text and "52.380.200.000 đ" in text and "−17.380.200.000 đ" in text


def test_latest_day_when_date_omitted(client):
    res = client().get("/report/daily.pdf")
    assert res.status_code == 200 and 'ffr_2026-11-16.pdf' in res.headers["content-disposition"]


def test_no_data_day_returns_404_in_vietnamese(client):
    res = client().get("/report/daily.pdf", params={"date": str(SATURDAY)})
    assert res.status_code == 404
    error = res.json()["error"]
    assert error["code"] == "no_data" and "cuối tuần" in error["message"] and "14/11/2026" in error["message"]
    res = client().get("/report/daily.pdf", params={"date": "2026-11-17"})
    assert res.status_code == 404 and "ngày nghỉ hoặc chưa cập nhật" in res.json()["error"]["message"]
    res = client().get("/report/daily.pdf", params={"date": str(SSI_BLANK)})
    assert res.status_code == 404 and "SSI để trống số liệu khối ngoại" in res.json()["error"]["message"]


def test_broken_quality_check_does_not_break_report(client):
    def boom(day):
        raise OSError("không đọc được thư mục")

    res = client(quality=boom).get("/report/daily.pdf", params={"date": str(DAY)})
    assert res.status_code == 200 and "Bản tin trong phiên: không đọc được" in _text(res.content)


def test_intraday_quality_section(client):
    q = {"messages": 7570, "symbols_received": 29, "symbols_expected": 30, "missing": ["GVR"], "disconnects": [{}],
         "end_of_day": [{"net_diff_pct": 0.0}, {"net_diff_pct": -0.4}]}
    text = _text(client(quality=lambda d: q).get("/report/daily.pdf", params={"date": str(DAY)}).content)
    assert "7570 bản tin, 29/30 mã, mã thiếu: GVR; mất kết nối 1 lần" in text
    assert "lệch ròng lớn nhất 0,40%" in text


# ---------------------------------------------------------------------- dashboard
class FakeApi:
    """Thay ApiClient trong AppTest: trả dữ liệu tối thiểu cho trang Tổng quan."""

    def __init__(self, pdf_error: ApiError | None = None):
        self.pdf_error, self.pdf_calls = pdf_error, 0

    def get(self, path, **params):
        row = {"symbol": "FPT", "sector": "Công nghệ", "net_val": 20e9, "net_intensity": 4.0, "streak": 2,
               "room_used_pct": 60.0}
        return {
            "/flow/summary": {"date": str(DAY), "total_net_val": -17.4e9, "total_deal_val": 1e9, "net_buy_count": 1,
                              "net_sell_count": 1, "symbols": 2, "top_buy_sector": None, "top_sell_sector": None},
            "/flow/ranking": {"data": [row] if params.get("side") == "buy" else []},
            "/flow/sector-heatmap": {"sectors": [], "dates": [], "values": []},
            "/flow/net-history": {"as_of": str(DAY), "start": str(DAY), "end": str(DAY), "sessions": 1,
                                  "net_sell_sessions": 1, "net_buy_sessions": 0, "total_net_val": -17.4e9,
                                  "years": [{"year": 2026, "sessions": 1, "net_sell_sessions": 1,
                                             "net_buy_sessions": 0, "total_net_val": -17.4e9}]},
        }.get(path, {"data": []})

    def get_bytes(self, path, **params):
        self.pdf_calls += 1
        if self.pdf_error:
            raise self.pdf_error
        assert path == "/report/daily.pdf" and params == {"date": str(DAY)}
        return b"%PDF-1.4 test"


def _overview(monkeypatch, fake):
    monkeypatch.setattr(common, "api", lambda: fake)
    common.fetch.clear()
    at = AppTest.from_file(str(ROOT / "src/app/views/overview.py"), default_timeout=30)
    at.session_state["day"] = str(DAY)
    return at.run()


def test_overview_pdf_button_then_download(monkeypatch):
    fake = FakeApi()
    at = _overview(monkeypatch, fake)
    assert not at.exception
    assert fake.pdf_calls == 0                                  # không tạo PDF khi chỉ mở trang
    at.button(key=f"make-pdf-{DAY}").click().run()
    assert not at.exception and fake.pdf_calls == 1
    downloads = at.get("download_button")
    assert len(downloads) == 1 and "Tải báo cáo PDF" in downloads[0].proto.label
    at.run()                                                    # chạy lại: dùng PDF đã tạo, không gọi API lần nữa
    assert fake.pdf_calls == 1 and len(at.get("download_button")) == 1


def test_overview_pdf_error_is_vietnamese_without_traceback(monkeypatch):
    fake = FakeApi(pdf_error=ApiError("Không có số liệu khối ngoại phiên 16/11/2026", 404, "no_data"))
    at = _overview(monkeypatch, fake)
    at.button(key=f"make-pdf-{DAY}").click().run()
    assert not at.exception
    assert any("Không tạo được báo cáo PDF: Không có số liệu khối ngoại" in e.value for e in at.error)
    assert len(at.get("download_button")) == 0
