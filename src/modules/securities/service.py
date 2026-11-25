from collections import defaultdict
from datetime import datetime
from typing import Callable

from src.core.config import now_vn
from src.core.errors import AppError
from src.core.schemas import ListOut
from src.modules.securities.schemas import SectorOut, SecurityOut
from src.repositories.base import SecurityRepository

UNCLASSIFIED = "Chưa phân ngành"


class SecuritiesService:
    def __init__(self, repo: SecurityRepository, clock: Callable[[], datetime] = now_vn):
        self._repo, self._clock = repo, clock

    def list(self, basket: str | None = None, sector: str | None = None) -> ListOut[SecurityOut]:
        items = self._repo.list(in_vn30=_basket_flag(basket), sector=sector)
        data = [SecurityOut(symbol=s.symbol, name=s.name, board=s.board, sector=s.sector, icb_name=s.icb_name,
                            in_vn30=s.in_vn30) for s in items]
        return ListOut[SecurityOut](as_of=self._clock(), data=data)

    def sectors(self, basket: str | None = "VN30") -> ListOut[SectorOut]:
        groups: dict[str, list[str]] = defaultdict(list)
        for s in self._repo.list(in_vn30=_basket_flag(basket)):
            groups[s.sector or UNCLASSIFIED].append(s.symbol)
        data = [SectorOut(sector=name, symbols=sorted(symbols))
                for name, symbols in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
        return ListOut[SectorOut](as_of=self._clock(), data=data)


def _basket_flag(basket: str | None) -> bool | None:
    if basket is None or basket == "":
        return None
    if basket.upper() == "VN30":
        return True
    raise AppError("unknown_basket", f"Rổ {basket} chưa hỗ trợ (chỉ VN30)", 400)
