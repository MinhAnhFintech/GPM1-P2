from datetime import date

from src.modules.ingest.cleaning import clean_daily, clean_index, clean_security, to_int
from src.modules.ingest.sectors import sector_from_icb
from tests.samples import FPT_SUMMARY, VNINDEX_2024_12_03, VNINDEX_2026_11_06, board_row


def test_clean_daily_parses_real_payload():
    rows, issues = clean_daily("fpt", FPT_SUMMARY)
    assert issues == []
    assert [r.date for r in rows] == [date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6)]  # sắp tăng dần
    last = rows[-1]
    assert last.symbol == "FPT" and last.close_adj == 50800.0 and last.pct_change == -3.97
    assert last.fbuy_val == 77_446_610_400 and last.fsell_val == 228_827_666_200
    assert last.net_val == 77_446_610_400 - 228_827_666_200
    assert last.room_left == 419_489_551 and last.deal_val == 33_591_473_000


def test_clean_daily_drops_bad_rows_and_keeps_last_duplicate():
    raw = [
        {"tradingDate": "", "close": "1"},                                   # thiếu ngày
        {"tradingDate": "2026/11/06", "close": None},                       # thiếu giá
        {"symbol": "VNM", "tradingDate": "2026/11/06", "close": "60000"},  # sai mã
        {"tradingDate": "2026/11/05", "close": "100", "totalForeignBuyValue": "5"},
        {"tradingDate": "2026/11/05", "close": "101", "totalForeignBuyValue": "-7",  # âm → None
         "totalForeignRoom": "10", "remainForeignRoom": "11"},                         # room vô lý
    ]
    rows, issues = clean_daily("FPT", raw)
    assert len(rows) == 1
    assert rows[0].close_adj == 101.0 and rows[0].fbuy_val is None
    assert rows[0].room_total is None and rows[0].room_left is None
    assert len(issues) == 5


def test_clean_index_recent_day_uses_previous_close():
    row = clean_index("vnindex", VNINDEX_2026_11_06, date(2026, 11, 6), prev_close=1740.73)
    assert row.index_code == "VNINDEX" and row.close == 1725.36
    assert row.pct == round((1725.36 / 1740.73 - 1) * 100, 4)
    assert (row.advances, row.declines, row.unchanged) == (99, 206, 55)
    assert row.foreign_net_val == 393_494_391_420
    assert row.prop_net_val == 970_027_144_000 - 741_604_643_000


def test_clean_index_recent_day_without_previous_uses_ssi_pct():
    assert clean_index("VNINDEX", VNINDEX_2026_11_06, date(2026, 11, 6), None).pct == -0.88


def test_clean_index_old_day_drops_bad_breadth_and_pct():
    row = clean_index("VNINDEX", VNINDEX_2024_12_03, date(2024, 12, 3), prev_close=None)
    assert row.close == 1249.83
    assert row.pct is None  # -0.001 là tỷ lệ sai thang đo, không dùng
    assert row.advances is None and row.declines is None
    assert row.foreign_net_val == -226_300_000_000  # khối ngoại có từ 11/2024


def test_clean_index_all_zero_breadth_is_missing():
    """Dữ liệu thật VN30: SSI trả 0/0/0 cho độ rộng của rổ."""
    raw = dict(VNINDEX_2026_11_06, totalAdvanceStock="0", totalDeclineStock="0", totalNoChangeStock="0")
    row = clean_index("VN30", raw, date(2026, 11, 6), None)
    assert (row.advances, row.declines, row.unchanged) == (None, None, None)


def test_clean_index_rejects_holiday_and_wrong_date():
    assert clean_index("VNINDEX", None, date(2026, 11, 7), None) is None
    assert clean_index("VNINDEX", VNINDEX_2026_11_06, date(2026, 11, 3), None) is None


def test_clean_security_and_sector():
    sec = clean_security(board_row("ACB"), vn30={"ACB"}, sector_overrides={})
    assert sec.sector == "Ngân hàng" and sec.in_vn30 and sec.listed_share == 1_000_000
    assert clean_security(board_row("CVNM2603", stock_type="CW Product"), set(), {}) is None
    assert clean_security(board_row("FPT", "9537"), set(), {"FPT": "Công nghệ thông tin"}).sector == "Công nghệ thông tin"
    assert sector_from_icb("8633") == "Bất động sản"
    assert sector_from_icb("0533") == "Dầu khí"
    assert sector_from_icb(None) is None and sector_from_icb("12") is None


def test_to_int():
    assert to_int("12162200") == 12_162_200
    assert to_int("62936.815") == 62937
    assert to_int("abc") is None and to_int("") is None and to_int("-5") is None
    assert to_int("-5", allow_negative=True) == -5
