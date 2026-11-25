from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.domain.models import DailyForeign, Security
from src.modules.alert import rules
from src.modules.alert.rules import AlertConfig
from src.modules.alert.service import AlertService
from src.modules.flow import indicators
from src.repositories.memory.alerts import MemoryAlertRepository
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.securities import MemorySecurityRepository

D0 = date(2026, 9, 1)
CFG = AlertConfig()


def row(i, net, symbol="FPT", match=1_000, deal=0, room_total=100, room_left=50):
    buy, sell = (net, 0) if net >= 0 else (0, -net)
    return DailyForeign(date=D0 + timedelta(days=i), symbol=symbol, fbuy_val=buy, fsell_val=sell, match_val=match,
                        deal_val=deal, room_total=room_total, room_left=room_left)


def noisy(n):
    """Ròng dao động quanh 0, không có chuỗi dài: 10, −10, 20, −20, ..."""
    return [((-1) ** i) * (10 + 10 * (i % 2)) for i in range(n)]


def points(nets, **kw):
    return indicators.compute([row(i, v, **kw) for i, v in enumerate(nets)])


def test_zscore_uses_only_previous_sessions():
    nets = noisy(20) + [500]
    p = points(nets)
    history = nets[:20]
    mean = sum(history) / 20
    std = (sum((v - mean) ** 2 for v in history) / 19) ** 0.5
    assert rules.zscore(p, 20, 20) == pytest.approx((500 - mean) / std)
    # Thay đổi phiên SAU t không làm đổi z ở t; thay đổi phiên t không làm đổi trung bình/độ lệch dùng cho t.
    assert rules.zscore(points(nets + [-9999]), 20, 20) == rules.zscore(p, 20, 20)


def test_zscore_needs_full_window_and_variance():
    assert rules.zscore(points(noisy(15)), 14, 20) is None
    assert rules.zscore(points([10] * 25), 24, 20) is None  # std = 0


def test_zscore_levels():
    alerts = rules.evaluate(points(noisy(20) + [500]), CFG)
    assert len(alerts) == 1
    a = alerts[0]
    assert a.level == "high" and a.source == "zscore" and a.direction == "buy" and a.score > 3
    assert a.reasons[0]["indicator"] == "zscore" and "z =" in a.reasons[0]["text"]


def test_streak_rule_fires_at_milestones_only():
    alerts = rules.evaluate(points([-5] * 16), CFG)
    assert [(a.date.day - D0.day + 1, a.level) for a in alerts] == [(5, "low"), (10, "medium"), (15, "medium")]
    assert all(a.source == "rule" and a.direction == "sell" for a in alerts)


def test_room_rule_needs_rising_room():
    full_and_flat = rules.evaluate(points(noisy(8), room_total=100, room_left=0), CFG)
    assert full_and_flat == []  # đã kín room, không đổi → không báo mỗi ngày
    slow = [row(i, v, room_total=1000, room_left=40 - i) for i, v in enumerate(noisy(8))]
    assert [a.level for a in rules.evaluate(indicators.compute(slow), CFG)] == ["low"] * 3  # +0,5 điểm % / 5 phiên
    fast = [row(i, v, room_total=100, room_left=10 - i) for i, v in enumerate(noisy(8))]
    last = rules.evaluate(indicators.compute(fast), CFG)[-1]  # 97%, +5 điểm % sau 5 phiên
    assert last.level == "medium" and "tăng 5,00 điểm %" in last.reasons[0]["text"]


def test_two_reasons_at_medium_become_high():
    nets = [5] * 10  # chuỗi chạm mốc 10 → medium
    rows = [row(i, v, room_total=100, room_left=10 - i) for i, v in enumerate(nets)]  # room lấp nhanh → medium
    a = rules.evaluate(indicators.compute(rows), CFG)[-1]
    assert {r["indicator"] for r in a.reasons} == {"streak", "room_used_pct"}
    assert a.level == "high"


def test_pt_dominated_flag():
    a = rules.evaluate(points(noisy(20) + [500], match=400, deal=600), CFG)[0]
    assert a.pt_dominated


def test_start_filters_dates():
    assert [a.date for a in rules.evaluate(points([5] * 12), CFG)] == [D0 + timedelta(days=4), D0 + timedelta(days=9)]
    assert [a.date for a in rules.evaluate(points([5] * 12), CFG, start=D0 + timedelta(days=6))] == \
        [D0 + timedelta(days=9)]


# ---------------------------------------------------------------------- service + API
def make_service():
    securities = MemorySecurityRepository([Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
                                           Security("ACB", "HOSE", "stock", sector="Ngân hàng", in_vn30=True)])
    rows = [row(i, v) for i, v in enumerate(noisy(20) + [500])]
    rows += [row(i, 5, symbol="ACB") for i in range(1, 21)]  # mua ròng 20 phiên, chạm mốc ở phiên cuối
    return AlertService(MemoryDailyForeignRepository(rows), securities, MemoryAlertRepository())


def test_run_is_idempotent_and_list_filters():
    service = make_service()
    last = D0 + timedelta(days=20)
    first = service.run()
    assert (first.start, first.end) == (last, last)
    # FPT: z > 3 → high. ACB: chuỗi chạm mốc 20 phiên (ròng không đổi → std = 0, không có z) → medium.
    assert first.created == 2 and first.by_level == {"high": 1, "medium": 1, "low": 0}
    service.run()
    assert len(service.list().data) == 2  # chạy lại không nhân đôi
    assert [a.symbol for a in service.list(sector="Ngân hàng").data] == ["ACB"]
    whole = service.run(start=D0, end=last)
    assert whole.by_level == {"high": 1, "medium": 3, "low": 1}  # ACB mốc 5 / 10 / 15 / 20, FPT z
    assert len(service.list(day=last, days=30).data) == whole.created


def test_alerts_api():
    service = make_service()
    app.dependency_overrides[container.alert_service] = lambda: service
    try:
        c = TestClient(app)
        assert c.post("/alerts/run", json={}).json()["created"] == 2
        body = c.get("/alerts").json()
        assert body["as_of"] == str(D0 + timedelta(days=20))
        fpt = next(a for a in body["data"] if a["symbol"] == "FPT")
        assert fpt["sector"] == "Công nghệ" and fpt["reasons"][0]["indicator"] == "zscore"
        assert c.get("/alerts", params={"level": "urgent"}).status_code == 422
        assert c.get("/alerts/config").json()["z_threshold"] == 2.0
    finally:
        app.dependency_overrides.clear()
