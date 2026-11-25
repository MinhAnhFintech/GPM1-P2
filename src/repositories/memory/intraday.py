from datetime import date, datetime

from src.domain.models import IndexIntraday, IntradayRoom


class MemoryIntradayRoomRepository:
    def __init__(self, rows: list[IntradayRoom] | None = None):
        self.rows: dict[tuple[str, datetime], IntradayRoom] = {}
        self.upsert_many(rows or [])

    def upsert_many(self, rows: list[IntradayRoom]) -> int:
        for r in rows:
            self.rows[(r.symbol, r.ts)] = r
        return len(rows)

    def get_day(self, symbol: str, day: date) -> list[IntradayRoom]:
        return sorted((r for (s, ts), r in self.rows.items() if s == symbol.upper() and ts.date() == day),
                      key=lambda r: r.ts)

    def snapshot(self, day: date) -> list[IntradayRoom]:
        latest: dict[str, IntradayRoom] = {}
        for r in self.rows.values():
            if r.ts.date() == day and (r.symbol not in latest or r.ts > latest[r.symbol].ts):
                latest[r.symbol] = r
        return [latest[s] for s in sorted(latest)]

    def last_ts(self) -> datetime | None:
        return max((ts for _, ts in self.rows), default=None)

    def days(self, start: date, end: date) -> list[date]:
        return sorted({ts.date() for _, ts in self.rows if start <= ts.date() <= end})


class MemoryIndexIntradayRepository:
    def __init__(self, rows: list[IndexIntraday] | None = None):
        self.rows: dict[tuple[str, datetime], IndexIntraday] = {}
        self.upsert_many(rows or [])

    def upsert_many(self, rows: list[IndexIntraday]) -> int:
        for r in rows:
            self.rows[(r.index_code, r.ts)] = r
        return len(rows)

    def latest(self, index_code: str, day: date) -> IndexIntraday | None:
        same = [r for (code, ts), r in self.rows.items() if code == index_code.upper() and ts.date() == day]
        return max(same, key=lambda r: r.ts, default=None)
