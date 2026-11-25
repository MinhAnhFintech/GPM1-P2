from dataclasses import asdict
from datetime import date

from sqlalchemy import Engine, func, select

from src.domain.models import DailyForeign
from src.repositories.sql.tables import daily_foreign
from src.repositories.sql.upsert import upsert


class SqlDailyForeignRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def upsert_many(self, rows: list[DailyForeign]) -> int:
        with self._engine.begin() as conn:
            return upsert(conn, daily_foreign, [asdict(r) for r in rows], ["date", "symbol"])

    def get_range(self, symbols: list[str] | None, start: date, end: date) -> list[DailyForeign]:
        t = daily_foreign
        query = select(t).where(t.c.date.between(start, end)).order_by(t.c.symbol, t.c.date)
        if symbols is not None:
            query = query.where(t.c.symbol.in_([s.upper() for s in symbols]))
        with self._engine.connect() as conn:
            return [DailyForeign(**row._mapping) for row in conn.execute(query)]

    def latest_date(self) -> date | None:
        with self._engine.connect() as conn:
            return conn.execute(select(func.max(daily_foreign.c.date))).scalar()
