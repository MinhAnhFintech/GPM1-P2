"""Cảnh báo trong phiên: ròng từ đầu phiên so với mức thường ngày (số cuối ngày các phiên TRƯỚC)."""
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.core.config import VN_TZ
from src.domain.models import DailyForeign, IntradayRoom, Security
from src.modules.flow import intraday_alerts as ia
from src.modules.flow.service import FlowService
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.intraday import MemoryIntradayRoomRepository
from src.repositories.memory.securities import MemorySecurityRepository

DAY = date(2026, 11, 18)
TY = 1_000_000_000


def _t(h, m):
    return datetime(2026, 11, 18, h, m, tzinfo=VN_TZ)


def test_baseline_uses_last_20_sessions_with_data():
    nets = [1000 * TY] * 5 + [None] + [10 * TY if i % 2 else -10 * TY for i in range(20)]
    b = ia.baseline(nets)
    assert (b.avg_abs, b.max_abs, b.sessions) == (10 * TY, 10 * TY, 20)   # 5 phiên cũ (1000 tỷ) nằm ngoài cửa sổ
    assert ia.baseline([10 * TY] * (ia.MIN_SESSIONS - 1)) is None           # quá ít phiên
    assert ia.baseline([0] * 20) is None


def test_level_thresholds_and_minimum_value():
    assert ia.level(35 * TY, 3.5) == ia.STRONG
    assert ia.level(-25 * TY, -2.5) == ia.WATCH
    assert ia.level(15 * TY, 1.5) is None
    assert ia.level(8 * TY, 40.0) is None                                   # < 10 tỷ: bỏ qua dù tỷ lệ lớn


def _service():
    days = [DAY - timedelta(days=i) for i in range(1, 31)]
    daily = [DailyForeign(d, s, fbuy_val=base, fsell_val=0) for d in days for s, base in
             (("FPT", 10 * TY), ("ACB", 10 * TY), ("GVR", TY // 10))]
    daily.append(DailyForeign(DAY, "FPT", fbuy_val=0, fsell_val=900 * TY))   # số cuối ngày của chính DAY: không dùng
    rooms = MemoryIntradayRoomRepository([
        IntradayRoom("FPT", _t(9, 30), fbuy_val=0, fsell_val=5 * TY),
        IntradayRoom("FPT", _t(10, 5), fbuy_val=0, fsell_val=22 * TY),         # chạm 2 lần lúc 10:05
        IntradayRoom("FPT", _t(10, 40), fbuy_val=0, fsell_val=35 * TY),
        IntradayRoom("ACB", _t(10, 40), fbuy_val=12 * TY, fsell_val=0),        # 1,2 lần: bình thường
        IntradayRoom("GVR", _t(10, 40), fbuy_val=8 * TY, fsell_val=0),         # 80 lần nhưng < 10 tỷ
        IntradayRoom("XYZ", _t(10, 40), fbuy_val=90 * TY, fsell_val=0),        # ngoài VN30
    ])
    securities = MemorySecurityRepository([Security(s, "HOSE", "stock", in_vn30=True) for s in ("FPT", "ACB", "GVR")])
    return FlowService(MemoryDailyForeignRepository(daily), securities, rooms, clock=lambda: _t(10, 41))


def test_service_flags_against_previous_sessions_only():
    out = _service().intraday_alerts(DAY)
    [fpt] = out.data
    assert (fpt.symbol, fpt.side, fpt.net_val, fpt.level) == ("FPT", "sell", -35 * TY, ia.STRONG)
    assert fpt.baseline_abs_net == 10 * TY and fpt.ratio == -3.5 and fpt.exceeds_max   # không dính 900 tỷ của DAY
    assert fpt.first_crossed == _t(10, 5) and fpt.sessions == 20 and not fpt.crossed_at_start
    assert out.as_of == _t(10, 40)


def test_late_start_marks_crossed_at_start():
    service = _service()
    service._rooms.rows = {k: v for k, v in service._rooms.rows.items() if v.ts >= _t(10, 40)}  # máy bật lúc 10:40
    [fpt] = service.intraday_alerts(DAY).data
    assert fpt.first_crossed == _t(10, 40) and fpt.crossed_at_start


def test_service_include_all_and_api():
    service = _service()
    rows = service.intraday_alerts(DAY, include_all=True).data
    assert [r.symbol for r in rows] == ["GVR", "FPT", "ACB"]                 # theo |tỷ lệ| giảm dần
    assert [r.level for r in rows] == [None, ia.STRONG, None] and rows[2].first_crossed is None
    app.dependency_overrides[container.flow_service] = lambda: service
    try:
        body = TestClient(app).get("/flow/intraday-alerts", params={"date": "2026-11-18"}).json()
    finally:
        app.dependency_overrides.clear()
    assert [a["symbol"] for a in body["data"]] == ["FPT"] and body["data"][0]["level"] == "Mạnh"
