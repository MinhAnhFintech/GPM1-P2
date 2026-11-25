from src.domain.models import Security


class MemorySecurityRepository:
    def __init__(self, items: list[Security] | None = None):
        self.items: dict[str, Security] = {s.symbol: s for s in items or []}

    def upsert_many(self, items: list[Security]) -> tuple[int, int]:
        symbols = {s.symbol for s in items}
        updated = len(symbols & self.items.keys())
        for s in items:
            self.items[s.symbol] = s
        return len(symbols) - updated, updated

    def list(self, board=None, in_vn30=None, sector=None) -> list[Security]:
        return sorted(
            (s for s in self.items.values()
             if (board is None or s.board == board) and (in_vn30 is None or s.in_vn30 == in_vn30)
             and (sector is None or s.sector == sector)),
            key=lambda s: s.symbol,
        )

    def get(self, symbol: str) -> Security | None:
        return self.items.get(symbol.upper())
