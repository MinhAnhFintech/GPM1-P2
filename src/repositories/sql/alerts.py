from datetime import date

from sqlalchemy import Engine, case, delete, func, insert, select

from src.domain.models import Alert
from src.repositories.sql.tables import alerts

LEVEL_RANK = case({"high": 0, "medium": 1, "low": 2}, value=alerts.c.level, else_=3)


class SqlAlertRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def replace_range(self, start: date, end: date, sources: list[str], items: list[Alert]) -> int:
        with self._engine.begin() as conn:
            conn.execute(delete(alerts).where(alerts.c.date.between(start, end), alerts.c.source.in_(sources)))
            if items:
                conn.execute(insert(alerts), [_row(a) for a in items])
        return len(items)

    def query(self, start: date, end: date, levels: list[str] | None = None,
              symbols: list[str] | None = None) -> list[Alert]:
        q = select(alerts).where(alerts.c.date.between(start, end))
        if levels:
            q = q.where(alerts.c.level.in_(levels))
        if symbols is not None:
            q = q.where(alerts.c.symbol.in_([s.upper() for s in symbols]))
        q = q.order_by(alerts.c.date.desc(), LEVEL_RANK, alerts.c.score.desc().nulls_last(), alerts.c.symbol)
        with self._engine.connect() as conn:
            return [_alert(r._mapping) for r in conn.execute(q)]

    def latest_date(self) -> date | None:
        with self._engine.connect() as conn:
            return conn.execute(select(func.max(alerts.c.date))).scalar()


def _row(a: Alert) -> dict:
    return {"date": a.date, "symbol": a.symbol, "level": a.level, "source": a.source, "direction": a.direction,
            "score": a.score, "reasons_json": a.reasons, "pt_dominated": a.pt_dominated}


def _alert(m) -> Alert:
    return Alert(id=m["id"], date=m["date"], symbol=m["symbol"], level=m["level"], source=m["source"],
                 direction=m["direction"], score=m["score"], reasons=list(m["reasons_json"] or []),
                 pt_dominated=m["pt_dominated"])
