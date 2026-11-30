import datetime as dt
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class DecreasingOut(BaseModel):
    symbol: str
    count: int


class EndOfDayOut(BaseModel):
    symbol: str
    room_net_val: int | None
    summary_net_val: int | None
    net_diff_pct: float | None
    room_buy_val: int | None
    summary_buy_val: int | None
    buy_diff_pct: float | None


class DataQualityOut(BaseModel):
    date: dt.date
    messages: int
    symbols_expected: int
    symbols_received: int
    missing: list[str]
    duplicates_dropped: int
    decreasing_cumulative: list[DecreasingOut]
    disconnects: list[dict]          # [{"from": ts, "to": ts | null}]
    end_of_day: list[EndOfDayOut]


class StreamMessageOut(BaseModel):
    """Một bản tin room vừa nhận qua WebSocket (số mua/bán là LUỸ KẾ từ đầu phiên của mã)."""
    recv_ts: datetime                # lúc bộ ghi nhận bản tin
    symbol: str
    ts: datetime                     # thời gian sàn ghi trong bản tin
    fbuy_val: int | None
    fsell_val: int | None
    net_val: int | None


class StreamOut(BaseModel):
    """Luồng WebSocket đang chạy thế nào: cho dashboard thấy dữ liệu đang chảy về theo thời gian thực."""
    as_of: datetime
    connected: bool                  # kết nối WebSocket tới SSI đang mở
    session_open: bool               # đang trong giờ SSI gửi bản tin room (thứ 2–6, giờ khớp lệnh)
    last_message_at: datetime | None
    seconds_since_last: float | None
    messages_today: int              # bản tin room đã nhận hôm nay (tính từ lần khởi động gần nhất của bộ ghi)
    recent: list[StreamMessageOut]   # mới nhất trước


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    db_ok: bool
    ssi_token_ok: bool
    ws_connected: bool
    room_stale: bool = Field(False, description="Trong giờ khớp lệnh mà quá 3 phút không nhận bản tin room (bộ ghi "
                                                "tắt hoặc SSI im lặng). Chỉ để thông tin: dữ liệu trong phiên là tuỳ "
                                                "chọn, không làm status degraded")
    last_room_ts: datetime | None
    last_daily_date: date | None
    daily_stale: bool = Field(False, description="Chưa có số cuối ngày của phiên gần nhất đã qua 15:45 (chỉ để "
                                                 "thông tin, không làm degraded: ngày lễ cũng bật cờ này)")
    expected_daily_date: date | None = None
    as_of: datetime
