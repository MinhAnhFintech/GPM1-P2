"""Kiểm tra sức khoẻ hệ thống. Mọi phụ thuộc được truyền qua constructor nên test được bằng hàm/repo giả."""
import logging
from datetime import date, datetime
from typing import Callable

from src.core.config import now_vn
from src.core.errors import AppError
from src.core.market_hours import in_room_window, latest_due_session
from src.modules.health.schemas import DataQualityOut, HealthOut, StreamMessageOut, StreamOut
from src.modules.recorder.parse import parse_room, recv_time
from src.repositories.base import DailyForeignRepository

log = logging.getLogger(__name__)

# Bộ ghi làm tươi _status.json mỗi khi có bản tin/heartbeat; quá chừng này giây coi như mất kết nối.
WS_STALE_SECONDS = 180
# Trong giờ khớp lệnh SSI gửi room mỗi phút / mã; quá chừng này giây không có bản tin nào → dữ liệu không chảy.
ROOM_STALE_SECONDS = 180


class HealthService:
    def __init__(self, db_ping: Callable[[], bool], ssi_token_ok: Callable[[], bool],
                 recorder_status: Callable[[], dict | None], daily_repo: DailyForeignRepository,
                 clock: Callable[[], datetime] = now_vn, quality: Callable[[date], dict] | None = None,
                 recent_room: Callable[[date, int], list[dict]] | None = None):
        self._db_ping, self._ssi_token_ok = db_ping, ssi_token_ok
        self._recorder_status, self._daily = recorder_status, daily_repo
        self._clock = clock
        self._quality = quality
        self._recent_room = recent_room

    def stream(self, limit: int = 12) -> StreamOut:
        """Tình trạng luồng WebSocket + các bản tin room vừa nhận (đọc thẳng file thô của bộ ghi, không qua DB),
        để người xem thấy dữ liệu đang chảy về theo thời gian thực."""
        now = self._clock()
        status = self._recorder_status() or {}
        room = (status.get("topics") or {}).get("room") or {}
        last = _parse_ts(room.get("last_ts"))
        records = self._recent_room(now.date(), limit) if self._recent_room else []
        recent = []
        for record in records:
            r = parse_room(record)
            if r is not None:
                recent.append(StreamMessageOut(recv_ts=recv_time(record), symbol=r.symbol, ts=r.ts,
                                               fbuy_val=r.fbuy_val, fsell_val=r.fsell_val, net_val=r.net_val))
        return StreamOut(
            as_of=now,
            connected=bool(status.get("connected")) and _is_fresh(status.get("updated_at"), now),
            session_open=in_room_window(now),
            last_message_at=last,
            seconds_since_last=round((now - last).total_seconds(), 1) if last else None,
            messages_today=int(room.get("count") or 0) if status.get("day") == now.date().isoformat() else 0,
            recent=recent,
        )

    def data_quality(self, day: date | None = None) -> DataQualityOut:
        if self._quality is None:
            raise AppError("not_configured", "Chưa cấu hình kiểm tra chất lượng dữ liệu", 503)
        return DataQualityOut(**self._quality(day or self._clock().date()))

    def check(self) -> HealthOut:
        now = self._clock()
        db_ok = _safe(self._db_ping, "DB")
        ssi_ok = _safe(self._ssi_token_ok, "token SSI")
        status = self._recorder_status() or {}
        # ws_connected chỉ nói kết nối còn mở (heartbeat vẫn làm tươi _status.json khi SSI im lặng). Dữ liệu có
        # thật sự chảy hay không thì xem room_stale: trong giờ khớp lệnh SSI gửi room mỗi phút.
        ws_connected = bool(status.get("connected")) and _is_fresh(status.get("updated_at"), now)
        room = (status.get("topics") or {}).get("room") or {}
        last_room = _parse_ts(room.get("last_ts"))
        room_stale = in_room_window(now) and (last_room is None
                                              or (now - last_room).total_seconds() > ROOM_STALE_SECONDS)
        last_daily = None
        if db_ok:
            try:
                last_daily = self._daily.latest_date()
            except Exception as err:  # noqa: BLE001 — health không được làm sập API
                log.warning("Không đọc được ngày mới nhất: %s", err)
        expected = latest_due_session(now)
        # Dữ liệu trong phiên là TUỲ CHỌN (17/11/2026): máy người dùng không phải lúc nào cũng bật trong giờ giao
        # dịch, mọi chỉ báo / cảnh báo / học máy dùng số cuối ngày tải lại được. status chỉ xét phần lõi (DB, SSI);
        # ws_connected / room_stale vẫn báo để dashboard hiển thị khi bộ ghi có chạy.
        return HealthOut(
            status="ok" if db_ok and ssi_ok else "degraded",
            db_ok=db_ok,
            ssi_token_ok=ssi_ok,
            ws_connected=ws_connected,
            room_stale=room_stale,
            last_room_ts=last_room,
            last_daily_date=last_daily,
            daily_stale=db_ok and (last_daily is None or last_daily < expected),
            expected_daily_date=expected,
            as_of=now,
        )


def _safe(check: Callable[[], bool], name: str) -> bool:
    try:
        return bool(check())
    except Exception as err:  # noqa: BLE001
        log.warning("Kiểm tra %s thất bại: %s", name, err)
        return False


def _parse_ts(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def _is_fresh(value, now: datetime) -> bool:
    ts = _parse_ts(value)
    return ts is not None and (now - ts).total_seconds() <= WS_STALE_SECONDS
