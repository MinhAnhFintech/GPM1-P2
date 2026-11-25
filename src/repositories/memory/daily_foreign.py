from datetime import date

from src.domain.models import DailyForeign


class MemoryDailyForeignRepository:
    def __init__(self, rows: list[DailyForeign] | None = None):
        self.rows: dict[tuple[date, str], DailyForeign] = {}
        self.upsert_many(rows or [])

    def upsert_many(self, rows: list[DailyForeign]) -> int:
        for row in rows:
            self.rows[(row.date, row.symbol)] = row
        return len(rows)

    def get_range(self, symbols, start, end) -> list[DailyForeign]:
        wanted = {s.upper() for s in symbols} if symbols is not None else None
        out = [r for r in self.rows.values()
               if start <= r.date <= end and (wanted is None or r.symbol in wanted)]
        return sorted(out, key=lambda r: (r.symbol, r.date))

    def latest_date(self) -> date | None:
        return max((d for d, _ in self.rows), default=None)
