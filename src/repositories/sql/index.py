from dataclasses import asdict
from datetime import date

from sqlalchemy import Engine, select

from src.domain.models import IndexDaily
from src.repositories.sql.tables import index_daily
from src.repositories.sql.upsert import upsert


class SqlIndexRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def upsert_daily(self, rows: list[IndexDaily]) -> int:
        with self._engine.begin() as conn:
            return upsert(conn, index_daily, [asdict(r) for r in rows], ["index_code", "date"])

    def get_range(self, index_code: str, start: date, end: date) -> list[IndexDaily]:
        t = index_daily
        query = (select(t).where(t.c.index_code == index_code.upper(), t.c.date.between(start, end))
                 .order_by(t.c.date))
        with self._engine.connect() as conn:
            return [IndexDaily(**row._mapping) for row in conn.execute(query)]

    def latest_before(self, index_code: str, day: date) -> IndexDaily | None:
        t = index_daily
        query = (select(t).where(t.c.index_code == index_code.upper(), t.c.date < day)
                 .order_by(t.c.date.desc()).limit(1))
        with self._engine.connect() as conn:
            row = conn.execute(query).first()
        return IndexDaily(**row._mapping) if row else None
