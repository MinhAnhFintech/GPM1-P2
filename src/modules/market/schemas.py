from datetime import date, datetime

from pydantic import BaseModel


class LiveIndexOut(BaseModel):
    index: str
    ts: datetime
    value: float
    pct: float | None
    advances: int | None
    declines: int | None
    session_flag: str | None


class IndexPointOut(BaseModel):
    date: date
    close: float
    pct: float | None
    advances: int | None        # null trước 05/2025 và với VN30 (SSI không có)
    declines: int | None
    unchanged: int | None
    foreign_net_val: int | None
    prop_net_val: int | None
