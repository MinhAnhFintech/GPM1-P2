"""Giờ giao dịch HOSE (giờ Việt Nam). Hàm thuần, dùng cho /health và tác vụ ngày.

Không có lịch nghỉ lễ (SSI không cung cấp): ngày lễ rơi vào thứ 2–6 bị coi là ngày giao dịch. Nơi dùng phải chịu
được điều đó (health báo nhầm "không nhận bản tin" trong giờ của ngày lễ; tác vụ ngày chạy bù vô hại).
"""
from datetime import date, datetime, time, timedelta

from src.core.config import VN_TZ

# Khớp lệnh liên tục: bản tin room đầu tiên ~09:16 (sau LO 09:15), nghỉ trưa 11:30–13:00, ATC 14:30–14:45.
# Chừa vài phút ở mỗi đầu để không báo nhầm lúc mở cửa / nghỉ trưa.
ROOM_WINDOWS = ((time(9, 20), time(11, 30)), (time(13, 3), time(14, 45)))
DAILY_READY = time(15, 45)   # giờ tác vụ ngày chạy (SSI đã có securitiesSummary của phiên)


def is_weekday(day: date) -> bool:
    return day.weekday() < 5


def in_room_window(now: datetime) -> bool:
    """Đang trong khoảng mà mỗi phút SSI phải gửi bản tin room (thứ 2–6)."""
    now = now.astimezone(VN_TZ)
    return is_weekday(now.date()) and any(a <= now.time() <= b for a, b in ROOM_WINDOWS)


def latest_due_session(now: datetime, ready: time = DAILY_READY) -> date:
    """Phiên gần nhất mà số liệu cuối ngày ĐÁNG LẼ đã có: hôm nay nếu là thứ 2–6 và đã qua `ready`, ngược lại là
    ngày thứ 2–6 trước đó."""
    now = now.astimezone(VN_TZ)
    day = now.date() if now.time() >= ready else now.date() - timedelta(days=1)
    while not is_weekday(day):
        day -= timedelta(days=1)
    return day
