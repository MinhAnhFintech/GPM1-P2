from datetime import date, datetime, time, timedelta

from scripts.daily_job import catch_up_day, next_run, not_ready_retry_at, quality_lines, window_start
from src.core.config import VN_TZ
from src.core.market_hours import in_room_window, latest_due_session

AT = time(15, 45)


def vn(*args):
    return datetime(*args, tzinfo=VN_TZ)


def test_next_run_same_day_before_time():
    assert next_run(vn(2026, 11, 9, 10, 0), AT) == vn(2026, 11, 9, 15, 45)  # thứ Hai


def test_next_run_after_time_goes_to_next_weekday():
    assert next_run(vn(2026, 11, 9, 15, 45), AT) == vn(2026, 11, 10, 15, 45)
    assert next_run(vn(2026, 11, 13, 16, 0), AT) == vn(2026, 11, 16, 15, 45)  # thứ Sáu → thứ Hai


def test_next_run_skips_weekend_and_handles_utc_input():
    assert next_run(vn(2026, 11, 8, 9, 0), AT) == vn(2026, 11, 9, 15, 45)  # Chủ nhật
    utc_saturday_night = datetime(2026, 11, 7, 20, 0, tzinfo=VN_TZ).astimezone(VN_TZ)
    assert next_run(utc_saturday_night, AT).weekday() == 0


def test_latest_due_session():
    assert latest_due_session(vn(2026, 11, 17, 1, 30), AT) == date(2026, 11, 16)      # đêm thứ Ba → thứ Hai
    assert latest_due_session(vn(2026, 11, 17, 15, 44), AT) == date(2026, 11, 16)
    assert latest_due_session(vn(2026, 11, 17, 15, 45), AT) == date(2026, 11, 17)
    assert latest_due_session(vn(2026, 11, 16, 9, 0), AT) == date(2026, 11, 13)       # sáng thứ Hai → thứ Sáu
    assert latest_due_session(vn(2026, 11, 15, 20, 0), AT) == date(2026, 11, 13)      # Chủ nhật


def test_catch_up_when_machine_was_off_at_run_time():
    """16/11/2026: máy tắt lúc 15:45, bật lúc 22:15 → phải chạy bù phiên 16/11."""
    assert catch_up_day(vn(2026, 11, 16, 22, 15), AT, date(2026, 11, 13)) == date(2026, 11, 16)
    assert catch_up_day(vn(2026, 11, 16, 22, 15), AT, date(2026, 11, 16)) is None     # đã có → không chạy
    assert catch_up_day(vn(2026, 11, 16, 14, 0), AT, date(2026, 11, 13)) is None      # chưa tới giờ
    assert catch_up_day(vn(2026, 11, 16, 22, 15), AT, None) == date(2026, 11, 16)     # DB trống


def test_window_reaches_back_to_last_stored_session():
    assert window_start(date(2026, 11, 16), date(2026, 11, 13)) == date(2026, 11, 6)  # 10 ngày bình thường
    assert window_start(date(2026, 11, 30), date(2026, 11, 13)) == date(2026, 11, 13)  # máy tắt 2 tuần
    assert window_start(date(2026, 11, 16), None) == date(2026, 11, 6)


def test_not_ready_retry_until_23h():
    """17/11/2026: 15:45 SSI chưa có securitiesSummary của phiên → thử lại mỗi giờ, thôi sau 23:00."""
    day = date(2026, 11, 17)
    assert not_ready_retry_at(vn(2026, 11, 17, 15, 46), day) == vn(2026, 11, 17, 16, 46)
    assert not_ready_retry_at(vn(2026, 11, 17, 22, 0), day) == vn(2026, 11, 17, 23, 0)
    assert not_ready_retry_at(vn(2026, 11, 17, 22, 1), day) is None
    assert not_ready_retry_at(vn(2026, 11, 18, 9, 0), day) is None          # chạy bù hôm sau: không chờ


def test_run_day_retries_until_ssi_publishes(monkeypatch):
    import scripts.daily_job as job
    now = [vn(2026, 11, 17, 15, 45)]
    published_after = vn(2026, 11, 17, 18, 0)
    runs = []
    monkeypatch.setattr(job, "now_vn", lambda: now[0])
    monkeypatch.setattr(job.clock, "sleep", lambda s: now.__setitem__(0, now[0] + timedelta(seconds=s)))
    monkeypatch.setattr(job, "run_once", lambda day: runs.append(now[0]))
    monkeypatch.setattr(job, "has_session", lambda day: runs[-1] >= published_after)
    job.run_day(date(2026, 11, 17))
    assert [t.strftime("%H:%M") for t in runs] == ["15:45", "16:45", "17:45", "18:45"]


def test_room_window():
    assert in_room_window(vn(2026, 11, 17, 10, 0)) and in_room_window(vn(2026, 11, 17, 14, 0))
    assert not in_room_window(vn(2026, 11, 17, 9, 10))     # trước bản tin đầu tiên (~09:16)
    assert not in_room_window(vn(2026, 11, 17, 12, 0))     # nghỉ trưa
    assert not in_room_window(vn(2026, 11, 17, 14, 50))    # sau ATC
    assert not in_room_window(vn(2026, 11, 15, 10, 0))     # Chủ nhật


def test_quality_lines_summarise_end_of_day_check():
    q = {"date": date(2026, 11, 9), "messages": 1200, "symbols_expected": 30, "symbols_received": 29,
         "missing": ["GVR"], "duplicates_dropped": 5, "disconnects": [{"from": "x", "to": "y"}],
         "decreasing_cumulative": [{"symbol": "FPT", "count": 2}],
         "end_of_day": [{"net_diff_pct": 0.5}, {"net_diff_pct": -3.0}, {"net_diff_pct": None}]}
    lines = quality_lines(q)
    assert "29/30 mã" in lines[0] and "mất kết nối 1 lần" in lines[0]
    assert any("GVR" in line for line in lines)
    assert any("FPT×2" in line for line in lines)
    assert any("2 mã" in line and "1/2 mã lệch ≤ 1%" in line for line in lines)


def test_quality_lines_without_summary():
    q = {"date": date(2026, 11, 9), "messages": 10, "symbols_expected": 30, "symbols_received": 3, "missing": [],
         "duplicates_dropped": 0, "disconnects": [], "decreasing_cumulative": [], "end_of_day": []}
    assert "Chưa đối chiếu được" in quality_lines(q)[-1]
