"""Tải lịch sử REST → làm sạch → repository. Chạy lại bao nhiêu lần cũng không tạo dòng trùng (upsert)."""
import logging
import time
from datetime import date, timedelta
from typing import Callable, Protocol

from src.core.errors import AppError
from src.modules.ingest import cleaning
from src.modules.ingest.schemas import IngestDailyOut, IngestIndexOut, IngestSecuritiesOut
from src.repositories.base import DailyForeignRepository, IndexRepository, SecurityRepository

log = logging.getLogger(__name__)
PRICE_TOLERANCE = 1e-6        # lệch tương đối của giá đóng cửa coi là "gốc điều chỉnh đã đổi"
EARLIEST = date(2000, 1, 1)
INDEX_PROGRESS_EVERY = 100   # ingest_index: in tiến độ mỗi 100 ngày (backfill từ 2024 ≈ 1.500 lần gọi, không có log)


class MarketDataSource(Protocol):
    """Phần SSIClient mà ingest cần (test thay bằng nguồn giả)."""

    def securities(self, board: str | None = None, index: str | None = None) -> list[dict]: ...

    def securities_summary(self, symbol: str, start: date, end: date) -> list[dict]: ...

    def index_summary(self, index: str, day: date) -> dict | None: ...


class IngestService:
    def __init__(self, source: MarketDataSource, securities: SecurityRepository, daily: DailyForeignRepository,
                 index: IndexRepository, sector_overrides: dict[str, str],
                 clock: Callable[[], float] = time.monotonic):
        self._source, self._securities, self._daily, self._index = source, securities, daily, index
        self._sectors = sector_overrides
        self._clock = clock

    def ingest_securities(self, board: str = "HOSE", basket: str = "VN30") -> IngestSecuritiesOut:
        members = self._basket_members(basket)
        items = [s for row in self._source.securities(board=board)
                 if (s := cleaning.clean_security(row, members, self._sectors)) is not None]
        missing = members - {s.symbol for s in items}
        if missing:
            log.warning("Mã trong %s không có trên sàn %s: %s", basket, board, sorted(missing))
        inserted, updated = self._securities.upsert_many(items)
        return IngestSecuritiesOut(inserted=inserted, updated=updated, basket_size=len(members))

    def ingest_daily(self, start: date, end: date, symbols: list[str] | None = None,
                     basket: str | None = None) -> IngestDailyOut:
        """Tải [start, end]. Giá `close` của SSI là giá ĐÃ ĐIỀU CHỈNH tại thời điểm gọi: khi có sự kiện quyền, SSI
        điều chỉnh lại cả lịch sử. Nếu giá vừa tải khác giá đang lưu ở cùng ngày → tải lại toàn bộ lịch sử của mã
        đó, để DB không lẫn hai gốc giá (17/11/2026: VNM, GVR lệch giả −5,8% / −8,2% ở mốc 02/11)."""
        started = self._clock()
        targets = self._resolve_symbols(symbols, basket)
        total, failed, issues, readjusted = 0, [], [], []
        for symbol in targets:
            try:
                rows, found = cleaning.clean_daily(symbol, self._source.securities_summary(symbol, start, end))
                since = self._rebased_since(symbol, rows, start, end)
                if since is not None:
                    older, more = cleaning.clean_daily(
                        symbol, self._source.securities_summary(symbol, since, start - timedelta(days=1)))
                    rows, found = older + rows, found + more
                    readjusted.append(symbol)
                    log.warning("%s: SSI đã điều chỉnh lại giá lịch sử, tải lại từ %s (%d phiên)", symbol, since,
                                len(older))
            except Exception as err:  # noqa: BLE001 — một mã lỗi không làm hỏng cả lượt
                log.warning("Tải %s thất bại: %s", symbol, err)
                failed.append(symbol)
                continue
            issues.extend(found)
            total += self._daily.upsert_many(rows)
            log.info("%s: %d phiên", symbol, len(rows))
        return IngestDailyOut(rows_upserted=total, symbols_ok=len(targets) - len(failed), symbols_failed=failed,
                              issues=issues, readjusted=readjusted, duration_s=round(self._clock() - started, 2))

    def _rebased_since(self, symbol: str, fresh: list, start: date, end: date) -> date | None:
        """Ngày đầu tiên đang lưu của mã nếu giá vừa tải lệch giá đang lưu ở ngày trùng nhau (gốc điều chỉnh đổi),
        ngược lại None. Không có ngày lưu nào trước `start` thì cũng None (cửa sổ vừa tải đã phủ hết)."""
        stored = {r.date: r.close_adj for r in self._daily.get_range([symbol], start, end)}
        changed = any(
            r.close_adj is not None and stored.get(r.date) is not None
            and abs(r.close_adj - stored[r.date]) > PRICE_TOLERANCE * abs(stored[r.date])
            for r in fresh)
        if not changed:
            return None
        before = self._daily.get_range([symbol], EARLIEST, start - timedelta(days=1))
        return before[0].date if before else None

    def ingest_index(self, index: str, start: date, end: date) -> IngestIndexOut:
        """indexSummary chỉ trả một phiên mỗi lần gọi: lặp từng ngày thường (thứ 2–6), ngày nghỉ server trả null."""
        started = self._clock()
        index = index.upper()
        previous = self._index.latest_before(index, start)
        prev_close = previous.close if previous else None
        rows, failed = [], []
        days = list(weekdays(start, end))
        for i, day in enumerate(days, 1):
            if i % INDEX_PROGRESS_EVERY == 0:  # mỗi ngày một lần gọi: khoảng dài thì báo tiến độ, khỏi tưởng bị treo
                log.info("%s: %d/%d ngày (tới %s)", index, i, len(days), day)
            try:
                raw = self._source.index_summary(index, day)
            except Exception as err:  # noqa: BLE001
                log.warning("Tải %s %s thất bại: %s", index, day, err)
                failed.append(day)
                prev_close = None  # thiếu phiên giữa chừng: không tính % từ phiên xa hơn
                continue
            row = cleaning.clean_index(index, raw, day, prev_close)
            if row is not None:
                rows.append(row)
                prev_close = row.close
        upserted = self._index.upsert_daily(rows)
        return IngestIndexOut(rows_upserted=upserted, days_failed=failed, duration_s=round(self._clock() - started, 2))

    def _basket_members(self, basket: str) -> set[str]:
        """Thành phần rổ từ SSI, có chốt chặn: 09/11/2026 SSI trả về đúng một dòng là chính chỉ số "VN30" thay vì
        30 mã. Danh sách rỗng hoặc teo còn dưới nửa danh sách đang có → giữ danh sách đang có (DB, rồi tới file
        ngành config/sectors_vn30.csv), không xoá cờ VN30 của cả rổ."""
        raw = {str(r.get("symbol") or "").strip().upper() for r in self._source.securities(index=basket)}
        members = raw - {basket.upper(), ""}
        current = {s.symbol for s in self._securities.list(in_vn30=True)}
        if len(members) >= max(1, len(current) // 2):
            return members
        fallback = current or set(self._sectors)
        if not fallback:
            raise AppError("source_empty", f"SSI không trả thành phần rổ {basket}", 502)
        log.warning("SSI trả thành phần rổ %s bất thường (%s); giữ danh sách đang có %d mã (%s)", basket,
                    sorted(raw) or "rỗng", len(fallback), "DB" if current else "file ngành")
        return fallback

    def _resolve_symbols(self, symbols: list[str] | None, basket: str | None) -> list[str]:
        if symbols:
            return sorted({s.strip().upper() for s in symbols if s.strip()})
        if basket and basket.upper() == "VN30":
            members = [s.symbol for s in self._securities.list(in_vn30=True)]
            if not members:
                raise AppError("no_securities", "Chưa có danh sách VN30: gọi POST /ingest/securities trước", 409)
            return members
        raise AppError("unknown_basket", f"Rổ {basket} chưa hỗ trợ (chỉ VN30)", 400)


def weekdays(start: date, end: date):
    day = start
    while day <= end:
        if day.weekday() < 5:
            yield day
        day += timedelta(days=1)
