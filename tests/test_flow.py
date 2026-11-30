from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.core.errors import AppError
from src.domain.models import DailyForeign, IndexDaily, Security
from src.modules.flow import indicators
from src.modules.flow.service import FlowService
from src.modules.market.service import MarketService
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.index import MemoryIndexRepository
from src.repositories.memory.securities import MemorySecurityRepository

D0 = date(2026, 10, 1)


def day(i: int) -> date:
    return D0 + timedelta(days=i)


def row(symbol, i, net, match=1000, deal=0, room_total=100, room_left=50):
    buy, sell = (net, 0) if net >= 0 else (0, -net)
    return DailyForeign(date=day(i), symbol=symbol, close_adj=10.0, fbuy_val=buy, fsell_val=sell, match_val=match,
                        deal_val=deal, room_total=room_total, room_left=room_left)


# ---------------------------------------------------------------------- công thức
def test_net_intensity_uses_match_plus_deal():
    p = indicators.compute([row("FPT", 0, 50, match=800, deal=200)])[0]
    assert p.net_val == 50 and p.total_val == 1000 and p.net_intensity == 5.0


def test_cumulative_needs_full_window():
    points = indicators.compute([row("FPT", i, 10) for i in range(6)])
    assert [p.cum_net_5 for p in points] == [None, None, None, None, 50, 50]
    assert all(p.cum_net_20 is None for p in points)


def test_cumulative_is_none_when_a_session_is_missing_data():
    rows = [row("FPT", i, 10) for i in range(5)]
    rows[2] = DailyForeign(date=day(2), symbol="FPT")  # thiếu khối ngoại
    assert indicators.compute(rows)[4].cum_net_5 is None


def test_streak_counts_consecutive_sessions_and_resets():
    nets = [5, 7, -1, -2, -3, 0, 4]
    assert [p.streak for p in indicators.compute([row("FPT", i, n) for i, n in enumerate(nets)])] == \
        [1, 2, -1, -2, -3, 0, 1]


def test_room_used_and_speed():
    rows = [row("FPT", i, 1, room_total=200, room_left=100 - i * 2) for i in range(7)]
    points = indicators.compute(rows)
    assert points[0].room_used_pct == 50.0
    assert points[4].room_speed_5 is None
    assert points[5].room_speed_5 == pytest.approx(5.0)  # (110−100)/200 = 5 điểm %


def test_no_lookahead():
    """Chỉ báo ở phiên t không đổi khi thêm dữ liệu sau t."""
    base = [row("FPT", i, (-1) ** i * (i + 1)) for i in range(25)]
    before = indicators.compute(base[:21])[20]
    after = indicators.compute(base)[20]
    assert before == after


# ---------------------------------------------------------------------- service
def make_service():
    securities = MemorySecurityRepository([
        Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
        Security("ACB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True),
        Security("VCB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True),
        Security("GDT", "HOSE", "stock", sector="Hàng cá nhân & gia dụng", in_vn30=False),
    ])
    rows = []
    for i in range(25):
        rows += [row("FPT", i, 100), row("ACB", i, -30, deal=500), row("VCB", i, 20 if i % 2 else -10),
                 row("GDT", i, 999)]
    return FlowService(MemoryDailyForeignRepository(rows), securities)


def test_summary_latest_day_vn30_only():
    s = make_service().summary()
    assert s.date == day(24) and s.as_of == day(24)
    assert s.symbols == 3  # GDT không thuộc VN30
    assert s.total_net_val == 100 - 30 - 10
    assert (s.net_buy_count, s.net_sell_count) == (1, 2)
    assert s.top_buy_sector.sector == "Công nghệ" and s.top_buy_sector.net_val == 100
    assert s.top_sell_sector.sector == "Ngân hàng" and s.top_sell_sector.net_val == -40
    assert s.total_deal_val == 500


def test_ranking_window_and_side():
    service = make_service()
    buy = service.ranking(side="buy", window=5).data
    assert [r.symbol for r in buy] == ["FPT", "VCB"]
    assert buy[0].net_val == 500 and buy[0].streak == 25 and buy[0].sector == "Công nghệ"
    assert buy[1].net_val == 20 - 10 + 20 - 10 - 10  # phiên 20..24
    sell = service.ranking(side="sell", window=20).data
    assert [r.symbol for r in sell] == ["ACB"] and sell[0].net_val == -600


def test_ranking_rejects_bad_window():
    with pytest.raises(AppError):
        make_service().ranking(window=3)


def test_symbol_series_uses_lookback_for_indicators():
    data = make_service().symbol_series("fpt", start=day(22), end=day(24)).data
    assert [p.date for p in data] == [day(22), day(23), day(24)]
    assert data[0].cum_net_20 == 2000  # tính được nhờ lấy thêm dữ liệu trước start


def test_sector_heatmap():
    h = make_service().sector_heatmap(day(23), day(24))
    assert h.sectors == ["Công nghệ", "Ngân hàng"]
    assert h.dates == [day(23), day(24)]
    assert h.values == [[100, 100], [-30 + 20, -30 - 10]]


def test_unknown_symbol_is_404():
    with pytest.raises(AppError) as err:
        make_service().symbol_series("XXX")
    assert err.value.status == 404


def test_net_history_counts_net_sell_sessions_per_year():
    """Bối cảnh dài hạn: ròng CẢ RỔ mỗi phiên (cộng các mã VN30), đếm phiên mua / bán ròng, tổng ròng, theo năm."""
    securities = MemorySecurityRepository([Security("FPT", "HOSE", "stock", in_vn30=True),
                                           Security("ACB", "HOSE", "stock", in_vn30=True),
                                           Security("GDT", "HOSE", "stock", in_vn30=False)])

    def r(d, symbol, net):
        return DailyForeign(date=d, symbol=symbol, fbuy_val=max(net, 0), fsell_val=max(-net, 0))

    rows = [r(date(2025, 12, 30), "FPT", -50), r(date(2025, 12, 30), "ACB", 20),    # cả rổ −30: bán ròng
            r(date(2025, 12, 31), "FPT", 40), r(date(2025, 12, 31), "ACB", -10),    # +30: mua ròng
            r(date(2026, 1, 2), "FPT", -5), r(date(2026, 1, 2), "GDT", 999),        # GDT ngoài VN30: bỏ
            r(date(2026, 1, 5), "FPT", -7), DailyForeign(date=date(2026, 1, 5), symbol="ACB"),   # ACB trống: bỏ
            DailyForeign(date=date(2026, 1, 6), symbol="FPT"),                       # cả phiên trống: không tính
            r(date(2026, 1, 7), "FPT", 3)]                                           # sau `end`: không tính
    h = FlowService(MemoryDailyForeignRepository(rows), securities).net_history(date(2026, 1, 6))
    assert (h.start, h.end, h.sessions) == (date(2025, 12, 30), date(2026, 1, 5), 4)
    assert (h.net_sell_sessions, h.net_buy_sessions, h.total_net_val) == (3, 1, -30 + 30 - 5 - 7)
    assert [(y.year, y.sessions, y.net_sell_sessions, y.net_buy_sessions, y.total_net_val) for y in h.years] == \
        [(2025, 2, 1, 1, 0), (2026, 2, 2, 0, -12)]
    with pytest.raises(AppError) as err:
        FlowService(MemoryDailyForeignRepository([]), securities).net_history(date(2026, 1, 6))
    assert err.value.status == 404


def test_market_index_series():
    repo = MemoryIndexRepository([IndexDaily("VNINDEX", day(i), 1700 + i, pct=0.1) for i in range(5)])
    out = MarketService(repo).index_series("vnindex", start=day(3))
    assert [p.close for p in out.data] == [1703, 1704] and out.as_of == day(4)


def test_flow_api_routes():
    app.dependency_overrides[container.flow_service] = make_service
    try:
        c = TestClient(app)
        assert c.get("/flow/summary").json()["total_net_val"] == 60
        body = c.get("/flow/ranking", params={"side": "sell", "window": 1}).json()
        assert body["as_of"] == day(24).isoformat() and body["data"][0]["symbol"] == "ACB"
        assert c.get("/flow/ranking", params={"side": "hold"}).status_code == 422
        assert len(c.get("/flow/symbol/FPT").json()["data"]) == 25
        assert c.get("/flow/sector-heatmap").json()["sectors"][0] == "Công nghệ"
        hist = c.get("/flow/net-history").json()
        assert hist["sessions"] == 25 and hist["net_buy_sessions"] == 25 and hist["years"][0]["year"] == 2026
    finally:
        app.dependency_overrides.clear()
