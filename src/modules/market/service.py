from datetime import date, timedelta

from src.core.config import now_vn
from src.core.errors import AppError
from src.core.formatting import date_short
from src.core.schemas import ListOut
from src.modules.market.schemas import IndexPointOut, LiveIndexOut
from src.repositories.base import IndexIntradayRepository, IndexRepository

DEFAULT_RANGE_DAYS = 90


class MarketService:
    def __init__(self, index: IndexRepository, intraday: IndexIntradayRepository | None = None, clock=now_vn):
        self._index, self._intraday, self._clock = index, intraday, clock

    def index_series(self, index: str = "VNINDEX", start: date | None = None,
                     end: date | None = None) -> ListOut[IndexPointOut]:
        index = index.upper()
        if end is None:
            latest = self._index.latest_before(index, date.max)
            if latest is None:
                raise AppError("no_data", f"Chưa có dữ liệu {index}: chạy python -m scripts.backfill", 404)
            end = latest.date
        start = start or end - timedelta(days=DEFAULT_RANGE_DAYS)
        if start > end:
            raise AppError("invalid_input", "start phải ≤ end", 422)
        rows = self._index.get_range(index, start, end)
        data = [IndexPointOut(date=r.date, close=r.close, pct=r.pct, advances=r.advances, declines=r.declines,
                              unchanged=r.unchanged, foreign_net_val=r.foreign_net_val, prop_net_val=r.prop_net_val)
                for r in rows]
        return ListOut[IndexPointOut](as_of=rows[-1].date if rows else None, data=data)

    def live(self, index: str = "VNINDEX", day: date | None = None) -> LiveIndexOut:
        if self._intraday is None:
            raise AppError("not_configured", "Chưa cấu hình dữ liệu trong phiên", 503)
        day = day or self._clock().date()
        row = self._intraday.latest(index, day)
        if row is None:
            raise AppError("no_data", f"Chưa có dữ liệu trong phiên của {index.upper()} ngày {date_short(day)}", 404)
        return LiveIndexOut(index=row.index_code, ts=row.ts, value=row.value, pct=row.pct, advances=row.advances,
                            declines=row.declines, session_flag=row.session_flag)
