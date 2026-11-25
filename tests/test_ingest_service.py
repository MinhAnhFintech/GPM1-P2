from datetime import date

import pytest

from src.core.errors import AppError
from src.modules.ingest.service import IngestService, weekdays
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.index import MemoryIndexRepository
from src.repositories.memory.securities import MemorySecurityRepository
from tests.samples import FPT_SUMMARY, VNINDEX_2026_11_06, board_row


class FakeSource:
    def __init__(self, fail_symbols=()):
        self.fail_symbols = set(fail_symbols)
        self.index_calls: list[date] = []

    def securities(self, board=None, index=None):
        if index == "VN30":
            return [{"symbol": "FPT"}, {"symbol": "ACB"}]
        return [board_row("FPT", "9537", "Phần mềm"), board_row("ACB"), board_row("HPG", "1757"),
                board_row("CVNM2603", stock_type="CW Product")]

    def securities_summary(self, symbol, start, end):
        if symbol in self.fail_symbols:
            raise ConnectionError("mất mạng")
        return FPT_SUMMARY if symbol == "FPT" else [dict(r, symbol=symbol) for r in FPT_SUMMARY[:1]]

    def index_summary(self, index, day):
        self.index_calls.append(day)
        if day == date(2026, 11, 6):
            return VNINDEX_2026_11_06
        if day == date(2026, 11, 5):
            return dict(VNINDEX_2026_11_06, tradingDate="2026/11/05", indexValue="1740.73")
        return None  # ngày nghỉ


def make(source=None):
    sec, daily, idx = MemorySecurityRepository(), MemoryDailyForeignRepository(), MemoryIndexRepository()
    return IngestService(source or FakeSource(), sec, daily, idx, {}), sec, daily, idx


def test_securities_keeps_stocks_and_flags_vn30_and_is_idempotent():
    service, sec, _, _ = make()
    first = service.ingest_securities()
    assert (first.inserted, first.updated, first.basket_size) == (3, 0, 2)
    assert [s.symbol for s in sec.list(in_vn30=True)] == ["ACB", "FPT"]
    assert sec.get("FPT").sector == "Công nghệ"
    second = service.ingest_securities()
    assert (second.inserted, second.updated) == (0, 3)


class GlitchSource(FakeSource):
    """09/11/2026: securitiesByBoard?index=VN30 trả đúng một dòng là chính chỉ số."""

    def securities(self, board=None, index=None):
        return [{"symbol": "VN30", "board": "HOSE"}] if index == "VN30" else super().securities(board=board)


def test_securities_keeps_current_basket_when_ssi_returns_only_index_row():
    sec, daily, idx = MemorySecurityRepository(), MemoryDailyForeignRepository(), MemoryIndexRepository()
    IngestService(FakeSource(), sec, daily, idx, {}).ingest_securities()
    result = IngestService(GlitchSource(), sec, daily, idx, {}).ingest_securities()
    assert result.basket_size == 2
    assert [s.symbol for s in sec.list(in_vn30=True)] == ["ACB", "FPT"]


def test_securities_falls_back_to_sector_file_when_db_has_no_basket():
    sec, daily, idx = MemorySecurityRepository(), MemoryDailyForeignRepository(), MemoryIndexRepository()
    service = IngestService(GlitchSource(), sec, daily, idx, {"FPT": "Công nghệ", "HPG": "Tài nguyên"})
    assert service.ingest_securities().basket_size == 2
    assert [s.symbol for s in sec.list(in_vn30=True)] == ["FPT", "HPG"]


def test_securities_raises_when_no_basket_anywhere():
    service, *_ = make(GlitchSource())
    with pytest.raises(AppError) as err:
        service.ingest_securities()
    assert err.value.code == "source_empty"


def test_daily_by_basket_counts_failures_without_aborting():
    service, _, daily, _ = make(FakeSource(fail_symbols={"ACB"}))
    service.ingest_securities()
    result = service.ingest_daily(date(2026, 11, 4), date(2026, 11, 6), basket="VN30")
    assert result.symbols_failed == ["ACB"] and result.symbols_ok == 1
    assert result.rows_upserted == 3
    again = service.ingest_daily(date(2026, 11, 4), date(2026, 11, 6), basket="VN30")
    assert again.rows_upserted == 3 and len(daily.rows) == 3  # chạy lại không trùng


class AdjustingSource(FakeSource):
    """securitiesSummary trả giá ĐÃ ĐIỀU CHỈNH tại thời điểm gọi: đổi `factor` = có sự kiện quyền mới."""

    DAYS = [date(2026, 11, d) for d in (2, 3, 4, 5, 6, 9, 10)]

    def __init__(self):
        super().__init__()
        self.factor, self.calls = 1.0, []

    def securities_summary(self, symbol, start, end):
        self.calls.append((start, end))
        return [{"symbol": symbol, "tradingDate": d.strftime("%Y/%m/%d"), "close": str(50000 * self.factor + i),
                 "totalMatchValue": "1000", "totalForeignBuyValue": "10", "totalForeignSellValue": "5"}
                for i, d in enumerate(self.DAYS) if start <= d <= end]


def test_daily_reloads_full_history_when_ssi_readjusts_prices():
    source = AdjustingSource()
    sec, daily, idx = MemorySecurityRepository(), MemoryDailyForeignRepository(), MemoryIndexRepository()
    service = IngestService(source, sec, daily, idx, {})
    service.ingest_daily(date(2026, 11, 2), date(2026, 11, 6), symbols=["FPT"])       # nạp lịch sử
    same = service.ingest_daily(date(2026, 11, 5), date(2026, 11, 9), symbols=["FPT"])
    assert same.readjusted == [] and len(source.calls) == 2                           # giá không đổi → không tải thêm

    source.factor = 0.9                                                               # sự kiện quyền: SSI điều chỉnh lại
    result = service.ingest_daily(date(2026, 11, 6), date(2026, 11, 10), symbols=["FPT"])
    assert result.readjusted == ["FPT"]
    assert source.calls[-1] == (date(2026, 11, 2), date(2026, 11, 5))                # tải lại từ ngày đầu tiên đang lưu
    closes = [r.close_adj for r in daily.get_range(["FPT"], date(2026, 11, 1), date(2026, 11, 30))]
    assert closes == [45000.0 + i for i in range(7)]                                  # cả lịch sử cùng một gốc


def test_daily_basket_requires_securities_first():
    service, *_ = make()
    with pytest.raises(AppError) as err:
        service.ingest_daily(date(2026, 11, 4), date(2026, 11, 6), basket="VN30")
    assert err.value.code == "no_securities"


def test_index_skips_weekend_and_chains_previous_close():
    source = FakeSource()
    service, _, _, idx = make(source)
    result = service.ingest_index("vnindex", date(2026, 11, 5), date(2026, 11, 8))
    assert result.rows_upserted == 2
    assert date(2026, 11, 7) not in source.index_calls  # thứ Bảy không gọi
    rows = idx.get_range("VNINDEX", date(2026, 11, 1), date(2026, 11, 30))
    assert rows[0].pct == -0.88  # phiên đầu không có phiên trước → dùng % của SSI (dữ liệu sau 05/2025)
    assert rows[1].pct == round((1725.36 / 1740.73 - 1) * 100, 4)


def test_weekdays():
    assert list(weekdays(date(2026, 11, 6), date(2026, 11, 9))) == [date(2026, 11, 6), date(2026, 11, 9)]
