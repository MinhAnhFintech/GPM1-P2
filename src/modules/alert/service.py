from collections import Counter, defaultdict
from datetime import date, timedelta

from src.core.errors import AppError
from src.core.schemas import ListOut
from src.modules.alert import rules
from src.modules.alert.rules import AlertConfig
from src.modules.alert.schemas import AlertOut, AlertRunOut, Reason
from src.modules.flow import indicators
from src.repositories.base import AlertRepository, DailyForeignRepository, SecurityRepository

LOOKBACK_DAYS = 60     # ngày lịch trước `start`: đủ 20 phiên cho z-score kể cả qua kỳ nghỉ Tết
SOURCES = ["zscore", "rule"]
LEVELS = ("high", "medium", "low")


class AlertService:
    def __init__(self, daily: DailyForeignRepository, securities: SecurityRepository, alerts: AlertRepository,
                 config: AlertConfig | None = None):
        self._daily, self._securities, self._alerts = daily, securities, alerts
        self.config = config or AlertConfig()

    def run(self, day: date | None = None, start: date | None = None, end: date | None = None) -> AlertRunOut:
        """Tính lại cảnh báo thống kê + luật cho [start, end] (mặc định: phiên mới nhất). Chạy lại không trùng."""
        latest = self._daily.latest_date()
        if latest is None:
            raise AppError("no_data", "Chưa có dữ liệu khối ngoại: chạy python -m scripts.backfill", 404)
        if day:
            start = end = day
        end = end or latest
        start = start or end
        symbols = [s.symbol for s in self._securities.list(in_vn30=True)]
        grouped = defaultdict(list)
        for row in self._daily.get_range(symbols, start - timedelta(days=LOOKBACK_DAYS), end):
            grouped[row.symbol].append(row)
        created = []
        for rows in grouped.values():
            created += rules.evaluate(indicators.compute(rows), self.config, start=start)
        self._alerts.replace_range(start, end, SOURCES, created)
        counts = Counter(a.level for a in created)
        return AlertRunOut(start=start, end=end, created=len(created), by_level={lv: counts.get(lv, 0) for lv in LEVELS})

    def list(self, day: date | None = None, level: str | None = None, symbol: str | None = None,
             sector: str | None = None, days: int = 1) -> ListOut[AlertOut]:
        if level and level not in LEVELS:
            raise AppError("invalid_input", f"level phải thuộc {LEVELS}", 422)
        latest = self._alerts.latest_date()
        day = day or latest
        if day is None:
            return ListOut[AlertOut](as_of=None, data=[])
        sectors = {s.symbol: s.sector for s in self._securities.list(in_vn30=True)}
        symbols = None
        if symbol:
            symbols = [symbol.upper()]
        elif sector:
            symbols = [s for s, sec in sectors.items() if sec == sector]
        start = day - timedelta(days=max(1, days) - 1)
        items = self._alerts.query(start, day, [level] if level else None, symbols)
        data = [AlertOut(id=a.id, date=a.date, symbol=a.symbol, sector=sectors.get(a.symbol), level=a.level,
                         source=a.source, direction=a.direction, score=a.score,
                         reasons=[Reason(**r) for r in a.reasons], pt_dominated=a.pt_dominated) for a in items]
        return ListOut[AlertOut](as_of=latest, data=data)
