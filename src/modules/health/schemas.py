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
