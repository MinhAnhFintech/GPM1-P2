from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.core.config import VN_TZ
from src.domain.models import DailyForeign
from src.modules.health.service import HealthService
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository

NOW = datetime(2026, 11, 9, 10, 0, tzinfo=VN_TZ)


def recorder_status(updated_seconds_ago=30, connected=True):
    return {
        "updated_at": (NOW - timedelta(seconds=updated_seconds_ago)).isoformat(),
        "connected": connected,
        "topics": {"room": {"count": 42, "last_ts": "2026-11-09T09:59:50+07:00"}},
    }


def make_service(db_ok=True, ssi_ok=True, status=None, rows=None):
    def db_ping():
        if not db_ok:
            raise ConnectionError("DB tắt")
        return True

    return HealthService(
        db_ping=db_ping,
        ssi_token_ok=lambda: ssi_ok,
        recorder_status=lambda: status,
        daily_repo=MemoryDailyForeignRepository(rows or []),
        clock=lambda: NOW,
    )


def test_all_ok():
    rows = [DailyForeign(date=date(2026, 11, 6), symbol="FPT"), DailyForeign(date=date(2026, 11, 5), symbol="FPT")]
    result = make_service(status=recorder_status(), rows=rows).check()
    assert result.status == "ok"
    assert result.ws_connected and result.db_ok and result.ssi_token_ok
    assert result.last_room_ts == datetime(2026, 11, 9, 9, 59, 50, tzinfo=VN_TZ)
    assert result.last_daily_date == date(2026, 11, 6)
    assert result.as_of == NOW


def test_stale_recorder_status_means_not_connected_but_system_ok():
    """Bộ ghi trong phiên là tuỳ chọn: tắt / mất kết nối không làm hệ thống degraded."""
    result = make_service(status=recorder_status(updated_seconds_ago=600)).check()
    assert result.ws_connected is False
    assert result.status == "ok"
    assert result.last_room_ts is not None  # vẫn báo lần cuối nhận room
    assert make_service(status=None).check().status == "ok"           # bộ ghi chưa từng chạy


def test_ssi_token_failure_is_degraded():
    assert make_service(ssi_ok=False, status=None).check().status == "degraded"


def test_no_recorder_and_db_down():
    result = make_service(db_ok=False, status=None).check()
    assert result.db_ok is False and result.ws_connected is False
    assert result.last_room_ts is None and result.last_daily_date is None
    assert result.status == "degraded"


def test_health_endpoint_returns_json():
    app.dependency_overrides[container.health_service] = lambda: make_service(status=recorder_status())
    try:
        body = TestClient(app).get("/health").json()
    finally:
        app.dependency_overrides.clear()
    assert body["status"] == "ok"
    assert body["as_of"] == "2026-11-09T10:00:00+07:00"
    assert set(body) == {"status", "db_ok", "ssi_token_ok", "ws_connected", "room_stale", "last_room_ts",
                         "last_daily_date", "daily_stale", "expected_daily_date", "as_of"}


def make_at(now, status, rows=None):
    service = make_service(status=status, rows=rows)
    service._clock = lambda: now
    return service


def status_at(now, last_room):
    """Kết nối còn mở (heartbeat vừa làm tươi), bản tin room cuối lúc `last_room`."""
    return {"updated_at": now.isoformat(), "connected": True,
            "topics": {"room": {"count": 1, "last_ts": last_room.isoformat() if last_room else None}}}


def test_silent_feed_during_session_is_flagged_but_not_degraded():
    """SSI im lặng nhưng kết nối còn mở: heartbeat giữ ws_connected=True, room_stale phải bắt được (17/11/2026).
    Dữ liệu trong phiên là tuỳ chọn nên chỉ bật cờ, status vẫn ok."""
    now = datetime(2026, 11, 17, 10, 30, tzinfo=VN_TZ)                      # thứ Ba, giữa phiên sáng
    result = make_at(now, status_at(now, now - timedelta(minutes=10))).check()
    assert result.ws_connected is True and result.room_stale is True and result.status == "ok"
    fresh = make_at(now, status_at(now, now - timedelta(seconds=50))).check()
    assert fresh.room_stale is False and fresh.status == "ok"
    never = make_at(now, status_at(now, None)).check()
    assert never.room_stale is True


def test_old_room_data_outside_session_is_not_stale():
    for now in (datetime(2026, 11, 17, 1, 30, tzinfo=VN_TZ),                # đêm
                datetime(2026, 11, 17, 12, 0, tzinfo=VN_TZ),                # nghỉ trưa
                datetime(2026, 11, 15, 10, 0, tzinfo=VN_TZ)):               # Chủ nhật
        result = make_at(now, status_at(now, datetime(2026, 11, 13, 15, 33, tzinfo=VN_TZ))).check()
        assert result.room_stale is False and result.status == "ok", now


def test_daily_stale_flags_missing_end_of_day_but_does_not_degrade():
    now = datetime(2026, 11, 17, 1, 30, tzinfo=VN_TZ)                       # đêm thứ Ba → phiên cần có: thứ Hai 16/11
    rows = [DailyForeign(date=date(2026, 11, 13), symbol="FPT")]
    result = make_at(now, status_at(now, None), rows).check()
    assert result.expected_daily_date == date(2026, 11, 16)
    assert result.daily_stale is True and result.status == "ok"
    rows.append(DailyForeign(date=date(2026, 11, 16), symbol="FPT"))
    assert make_at(now, status_at(now, None), rows).check().daily_stale is False


def test_unknown_route_uses_error_format():
    response = TestClient(app).get("/khong-co")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def _room(seconds_ago, symbol, buy, sell):
    return {"recv_ts": (NOW - timedelta(seconds=seconds_ago)).isoformat(),
            "msg": {"topic": f"room.{symbol}", "data": {"s": symbol, "t": "09:59:00", "bv": str(buy), "sv": str(sell)}}}


def test_stream_shows_feed_is_flowing_with_recent_messages():
    calls = []

    def recent(day, limit):
        calls.append((day, limit))
        return [_room(10, "FPT", 500, 800), _room(20, "ACB", 300, 100), {"recv_ts": NOW.isoformat(), "msg": {}}]

    service = HealthService(db_ping=lambda: True, ssi_token_ok=lambda: True,
                            recorder_status=lambda: dict(recorder_status(), day="2026-11-09"),
                            daily_repo=MemoryDailyForeignRepository([]), clock=lambda: NOW, recent_room=recent)
    s = service.stream(5)
    assert calls == [(date(2026, 11, 9), 5)]
    assert s.connected and s.session_open and s.seconds_since_last == 10.0 and s.messages_today == 42
    assert [(m.symbol, m.net_val) for m in s.recent] == [("FPT", -300), ("ACB", 200)]   # bản tin hỏng bị bỏ
    app.dependency_overrides[container.health_service] = lambda: service
    try:
        client = TestClient(app)
        body = client.get("/health/stream", params={"limit": 5}).json()
        assert body["connected"] is True and body["recent"][0]["symbol"] == "FPT"
        assert client.get("/health/stream", params={"limit": 99}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_stream_without_recorder_or_from_another_day():
    s = make_service(status=None).stream()
    assert (s.connected, s.messages_today, s.recent, s.last_message_at) == (False, 0, [], None)
    old = make_service(status=dict(recorder_status(), day="2026-11-06")).stream()
    assert old.messages_today == 0          # số đếm của ngày khác không tính là "hôm nay"
