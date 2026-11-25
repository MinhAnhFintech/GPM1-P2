"""Interface repository. Service chỉ biết các Protocol này, không biết SQL."""
from datetime import date, datetime
from typing import Protocol

from src.domain.models import Alert, DailyForeign, IndexDaily, IndexIntraday, IntradayRoom, Security


class SecurityRepository(Protocol):
    def upsert_many(self, items: list[Security]) -> tuple[int, int]:
        """Ghi đè theo symbol. Trả (số mã mới, số mã cập nhật)."""
        ...

    def list(self, board: str | None = None, in_vn30: bool | None = None,
             sector: str | None = None) -> list[Security]: ...

    def get(self, symbol: str) -> Security | None: ...


class DailyForeignRepository(Protocol):
    def upsert_many(self, rows: list[DailyForeign]) -> int: ...

    def get_range(self, symbols: list[str] | None, start: date, end: date) -> list[DailyForeign]:
        """Sắp theo (symbol, date). symbols=None: mọi mã."""
        ...

    def latest_date(self) -> date | None:
        """Ngày giao dịch mới nhất đã có, hoặc None nếu chưa có dữ liệu."""
        ...


class IndexRepository(Protocol):
    def upsert_daily(self, rows: list[IndexDaily]) -> int: ...

    def get_range(self, index_code: str, start: date, end: date) -> list[IndexDaily]: ...

    def latest_before(self, index_code: str, day: date) -> IndexDaily | None:
        """Phiên gần nhất TRƯỚC ngày `day` (để tính % thay đổi)."""
        ...


class IntradayRoomRepository(Protocol):
    def upsert_many(self, rows: list[IntradayRoom]) -> int: ...

    def get_day(self, symbol: str, day: date) -> list[IntradayRoom]:
        """Mọi bản tin của mã trong ngày, sắp theo thời gian."""
        ...

    def snapshot(self, day: date) -> list[IntradayRoom]:
        """Bản tin mới nhất của từng mã trong ngày."""
        ...

    def last_ts(self) -> datetime | None: ...

    def days(self, start: date, end: date) -> list[date]:
        """Các ngày (giờ VN) trong [start, end] có ít nhất một bản tin room, tăng dần."""
        ...


class IndexIntradayRepository(Protocol):
    def upsert_many(self, rows: list[IndexIntraday]) -> int: ...

    def latest(self, index_code: str, day: date) -> IndexIntraday | None: ...


class ModelRunRepository(Protocol):
    def save(self, trained_at: datetime, params: dict, metrics: dict, path: str) -> int: ...

    def get(self, run_id: int) -> dict | None:
        """{id, trained_at, params, metrics, path}"""
        ...

    def latest(self) -> dict | None: ...


class AlertRepository(Protocol):
    def replace_range(self, start: date, end: date, sources: list[str], alerts: list[Alert]) -> int:
        """Xoá cảnh báo của `sources` trong [start, end] rồi ghi `alerts` (chạy lại không trùng)."""
        ...

    def query(self, start: date, end: date, levels: list[str] | None = None,
              symbols: list[str] | None = None) -> list[Alert]: ...

    def latest_date(self) -> date | None: ...
