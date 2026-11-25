from datetime import date

from src.domain.models import IndexDaily


class MemoryIndexRepository:
    def __init__(self, rows: list[IndexDaily] | None = None):
        self.rows: dict[tuple[str, date], IndexDaily] = {}
        self.upsert_daily(rows or [])

    def upsert_daily(self, rows: list[IndexDaily]) -> int:
        for row in rows:
            self.rows[(row.index_code, row.date)] = row
        return len(rows)

    def get_range(self, index_code, start, end) -> list[IndexDaily]:
        return sorted((r for (code, d), r in self.rows.items() if code == index_code.upper() and start <= d <= end),
                      key=lambda r: r.date)

    def latest_before(self, index_code, day) -> IndexDaily | None:
        before = [r for (code, d), r in self.rows.items() if code == index_code.upper() and d < day]
        return max(before, key=lambda r: r.date, default=None)
