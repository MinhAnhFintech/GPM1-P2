from dataclasses import asdict
from datetime import date, datetime, time, timedelta

from sqlalchemy import Engine, func, select

from src.core.config import VN_TZ
from src.domain.models import IndexIntraday, IntradayRoom
from src.repositories.sql.tables import index_intraday, intraday_room
from src.repositories.sql.upsert import upsert


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=VN_TZ)
    return start, start + timedelta(days=1)


class SqlIntradayRoomRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def upsert_many(self, rows: list[IntradayRoom]) -> int:
        with self._engine.begin() as conn:
            return upsert(conn, intraday_room, [asdict(r) for r in rows], ["symbol", "ts"])

    def get_day(self, symbol: str, day: date) -> list[IntradayRoom]:
        start, end = day_bounds(day)
        t = intraday_room
        q = select(t).where(t.c.symbol == symbol.upper(), t.c.ts >= start, t.c.ts < end).order_by(t.c.ts)
        with self._engine.connect() as conn:
            return [_room(r._mapping) for r in conn.execute(q)]

    def snapshot(self, day: date) -> list[IntradayRoom]:
        start, end = day_bounds(day)
        t = intraday_room
        latest = (select(t.c.symbol, func.max(t.c.ts).label("ts"))
                  .where(t.c.ts >= start, t.c.ts < end).group_by(t.c.symbol).subquery())
        q = select(t).join(latest, (t.c.symbol == latest.c.symbol) & (t.c.ts == latest.c.ts)).order_by(t.c.symbol)
        with self._engine.connect() as conn:
            return [_room(r._mapping) for r in conn.execute(q)]

    def last_ts(self) -> datetime | None:
        with self._engine.connect() as conn:
            return conn.execute(select(func.max(intraday_room.c.ts))).scalar()

    def days(self, start: date, end: date) -> list[date]:
        t = intraday_room
        lo, hi = day_bounds(start)[0], day_bounds(end)[1]
        with self._engine.connect() as conn:
            if conn.dialect.name == "postgresql":
                d = func.date(func.timezone("Asia/Ho_Chi_Minh", t.c.ts))
                q = select(d).where(t.c.ts >= lo, t.c.ts < hi).group_by(d).order_by(d)
                return list(conn.execute(q).scalars())
            # SQLite (test): đọc ts rồi đổi ngày giờ VN bằng Python
            stamps = conn.execute(select(t.c.ts).where(t.c.ts >= lo, t.c.ts < hi)).scalars()
            return sorted({(s if s.tzinfo else s.replace(tzinfo=VN_TZ)).astimezone(VN_TZ).date() for s in stamps})


class SqlIndexIntradayRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def upsert_many(self, rows: list[IndexIntraday]) -> int:
        with self._engine.begin() as conn:
            return upsert(conn, index_intraday, [asdict(r) for r in rows], ["index_code", "ts"])

    def latest(self, index_code: str, day: date) -> IndexIntraday | None:
        start, end = day_bounds(day)
        t = index_intraday
        q = (select(t).where(t.c.index_code == index_code.upper(), t.c.ts >= start, t.c.ts < end)
             .order_by(t.c.ts.desc()).limit(1))
        with self._engine.connect() as conn:
            row = conn.execute(q).first()
        return IndexIntraday(**_aware(row._mapping)) if row else None


def _aware(m) -> dict:
    """SQLite trả datetime không múi giờ: gắn lại giờ VN (Postgres đã trả có múi giờ)."""
    d = dict(m)
    if d["ts"].tzinfo is None:
        d["ts"] = d["ts"].replace(tzinfo=VN_TZ)
    return d


def _room(m) -> IntradayRoom:
    return IntradayRoom(**_aware(m))
