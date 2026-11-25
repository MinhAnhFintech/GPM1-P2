from dataclasses import replace
from datetime import date

from src.domain.models import Alert

LEVEL_RANK = {"high": 0, "medium": 1, "low": 2}


class MemoryAlertRepository:
    def __init__(self):
        self.items: list[Alert] = []
        self._next_id = 1

    def replace_range(self, start, end, sources, items) -> int:
        self.items = [a for a in self.items if not (start <= a.date <= end and a.source in sources)]
        for a in items:
            self.items.append(replace(a, id=self._next_id))
            self._next_id += 1
        return len(items)

    def query(self, start, end, levels=None, symbols=None) -> list[Alert]:
        wanted = {s.upper() for s in symbols} if symbols is not None else None
        out = [a for a in self.items if start <= a.date <= end and (not levels or a.level in levels)
               and (wanted is None or a.symbol in wanted)]
        return sorted(out, key=lambda a: (-a.date.toordinal(), LEVEL_RANK.get(a.level, 3), -(a.score or 0), a.symbol))

    def latest_date(self) -> date | None:
        return max((a.date for a in self.items), default=None)
