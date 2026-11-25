from dataclasses import asdict

from sqlalchemy import Engine, select

from src.domain.models import Security
from src.repositories.sql.tables import securities
from src.repositories.sql.upsert import upsert


class SqlSecurityRepository:
    def __init__(self, engine: Engine):
        self._engine = engine

    def upsert_many(self, items: list[Security]) -> tuple[int, int]:
        if not items:
            return 0, 0
        symbols = [s.symbol for s in items]
        with self._engine.begin() as conn:
            existing = set(conn.execute(select(securities.c.symbol).where(securities.c.symbol.in_(symbols))).scalars())
            upsert(conn, securities, [asdict(s) for s in items], ["symbol"])
        updated = len(existing)
        return len(set(symbols)) - updated, updated

    def list(self, board=None, in_vn30=None, sector=None) -> list[Security]:
        query = select(securities).order_by(securities.c.symbol)
        if board is not None:
            query = query.where(securities.c.board == board)
        if in_vn30 is not None:
            query = query.where(securities.c.in_vn30.is_(in_vn30))
        if sector is not None:
            query = query.where(securities.c.sector == sector)
        with self._engine.connect() as conn:
            return [Security(**row._mapping) for row in conn.execute(query)]

    def get(self, symbol: str) -> Security | None:
        with self._engine.connect() as conn:
            row = conn.execute(select(securities).where(securities.c.symbol == symbol.upper())).first()
        return Security(**row._mapping) if row else None
