from datetime import date, timedelta

import httpx
import pytest

from src.app import charts, narrative
from src.app.api_client import ApiClient, ApiError
from src.app.formatting import date_label, date_short, pct, streak, vnd, vn_number


def test_vietnamese_dates():
    assert date_label("2026-11-06") == "Thứ Sáu, 06/11/2026"
    assert date_label(date(2026, 11, 8)) == "Chủ Nhật, 08/11/2026"
    assert date_short("2026-11-09T09:15:00+07:00") == "09/11/2026"


def test_session_summary_reads_like_a_sentence():
    s = {"date": "2026-11-06", "total_net_val": -215_313_193_250, "net_buy_count": 12, "net_sell_count": 18,
         "top_buy_sector": {"sector": "Thực phẩm & đồ uống", "net_val": 113_038_884_900},
         "top_sell_sector": {"sector": "Ngân hàng", "net_val": -177_427_547_300}}
    text = narrative.session_summary(s, high_alerts=1)
    assert text.startswith("Phiên Thứ Sáu, 06/11/2026, nhà đầu tư nước ngoài **bán ròng 215.313.193.250 đ**")
    assert "12 mã được mua ròng, 18 mã bị bán ròng" in text
    assert "**Ngân hàng** (−177.427.547.300 đ)" in text and "**1 cảnh báo mức Cao**" in text
    calm = narrative.session_summary(dict(s, total_net_val=0, top_buy_sector=None, top_sell_sector=None), 0)
    assert "mua và bán cân bằng" in calm and "Không có cảnh báo mức Cao" in calm


def test_symbol_summary_mentions_streak():
    p = {"date": "2026-11-06", "net_val": -151_400_000_000, "streak": -2}
    assert narrative.symbol_summary("FPT", p) == ("Phiên Thứ Sáu, 06/11/2026, khối ngoại **bán ròng 151.400.000.000 đ** cổ phiếu "
                                                 "FPT, là phiên bán ròng thứ **2 liên tiếp**.")
    assert "Chưa có số liệu" in narrative.symbol_summary("FPT", {"date": "2026-11-06", "net_val": None})


def test_vietnamese_number_format():
    assert vn_number(1234567.891, 2) == "1.234.567,89"
    assert vn_number(-0.5, 1) == "−0,5"
    assert vn_number(3, 0, signed=True) == "+3"
    assert vnd(-215_313_193_250) == "−215.313.193.250 đ"   # đủ số như SSI trả, không rút gọn sang tỷ
    assert vnd(5e9, signed=False) == "5.000.000.000 đ" and vnd(1e9) == "+1.000.000.000 đ"
    assert vnd(None) == "–"
    assert pct(18.14) == "+18,14%" and pct(54.6, signed=False) == "54,60%"
    assert streak(3) == "Mua 3 phiên" and streak(-2) == "Bán 2 phiên" and streak(0) == "–"


def test_api_client_maps_error_body():
    def handler(request):
        return httpx.Response(404, json={"error": {"code": "no_data", "message": "Không có dữ liệu"}})

    client = ApiClient("http://api.test", transport=httpx.MockTransport(handler))
    with pytest.raises(ApiError) as err:
        client.get("/flow/summary", date=None)
    assert err.value.status == 404 and err.value.code == "no_data" and str(err.value) == "Không có dữ liệu"


def test_api_client_drops_none_params_and_reports_connection_error():
    seen = []

    def handler(request):
        seen.append(request.url)
        return httpx.Response(200, json={"ok": True})

    ApiClient("http://api.test", transport=httpx.MockTransport(handler)).get("/x", a=1, b=None)
    assert str(seen[0]) == "http://api.test/x?a=1"

    def down(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ApiError, match="Không kết nối được backend"):
        ApiClient("http://api.test", transport=httpx.MockTransport(down)).get("/x")


def _points(n=30):
    d0 = date(2026, 9, 1)
    return [{"date": str(d0 + timedelta(days=i)), "close_adj": 50000 + i, "net_val": (-1) ** i * 1e9,
             "cum_net_20": None if i < 19 else 2e9, "room_used_pct": 54.0, "pct_change": 0.1} for i in range(n)]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_charts_build_in_both_modes(mode):
    rows = [{"symbol": "FPT", "net_val": 3e11, "net_intensity": 18.1, "sector": "Công nghệ"},
            {"symbol": "ACB", "net_val": 1e11, "net_intensity": None, "sector": None}]
    bars = charts.ranking_bars(rows, "buy", mode)
    assert list(bars.data[0].y) == ["ACB", "FPT"]  # mã lớn nhất ở trên cùng
    assert bars.data[0].marker.color == charts.PALETTE[mode]["buy"]
    sell = charts.ranking_bars([dict(r, net_val=-r["net_val"]) for r in rows], "sell", mode)
    assert min(sell.data[0].x) > 0 and sell.data[0].text[-1] == "−300.000.000.000 đ"  # vẽ độ lớn, nhãn giữ dấu

    heat = charts.sector_heatmap({"sectors": ["Ngân hàng", "Công nghệ"], "dates": ["2026-11-05", "2026-11-06"],
                                  "values": [[-1e11, 2e10], [None, 5e10]]}, mode)
    assert heat.data[0].zmid == 0 and heat.data[0].zmax == 1e11

    panels = charts.symbol_panels(_points(), "FPT", mode)
    assert len(panels.data) == 4
    assert set(panels.data[0].marker.color) == {charts.PALETTE[mode]["buy"], charts.PALETTE[mode]["sell"]}

    market = charts.market_panels([{"date": "2026-11-06", "close": 1725.36, "pct": -0.88,
                                    "foreign_net_val": 3.9e11}], "VNINDEX", mode)
    assert len(market.data) == 2

    live = [{"symbol": "FPT", "net_val": 5e9}, {"symbol": "ACB", "net_val": -2e9}, {"symbol": "VCB", "net_val": None}]
    bars = charts.intraday_bars(live, mode)
    # thanh ngang, mua ròng nhiều nhất ở trên cùng (plotly vẽ từ dưới lên nên đảo thứ tự), thanh âm màu bán
    assert list(bars.data[0].y) == ["VCB", "ACB", "FPT"] and bars.data[0].x[1] == -2e9
    assert bars.data[0].marker.color[1] == charts.PALETTE[mode]["sell"]
    line = charts.intraday_line([{"ts": "2026-11-09T09:15:00+07:00", "net_val": 1e9}], mode)
    assert line.data[0].line.shape == "hv"


# ---------------------------------------------------------------------- trang Trong phiên (dữ liệu tuỳ chọn)
class LiveFakeApi:
    def __init__(self):
        self.calls = []

    def get(self, path, **params):
        self.calls.append((path, params))
        if path == "/flow/intraday-days":
            return {"as_of": "2026-11-13", "data": ["2026-11-13", "2026-11-12"]}
        if path == "/securities":
            return {"data": [{"symbol": "FPT"}, {"symbol": "ACB"}]}
        if path == "/flow/intraday" and params.get("date") == "2026-11-13":
            return {"as_of": "2026-11-13T14:45:00+07:00", "data": [
                {"symbol": "FPT", "ts": "2026-11-13T14:45:00+07:00", "fbuy_val": 5e9, "fsell_val": 1e9,
                 "net_val": 4e9, "room_left": 100, "session_flag": "C"}]}
        if path == "/flow/intraday" and params.get("date") == "2026-11-06":   # nhập từ file bộ ghi khác
            return {"as_of": "2026-11-06T14:46:00+07:00", "data": [
                {"symbol": "FPT", "ts": "2026-11-06T14:46:00+07:00", "fbuy_val": 5e9, "fsell_val": 1e9,
                 "net_val": 4e9, "room_left": 100, "session_flag": "C", "source": "sqlite_ngoai"}]}
        if path == "/flow/intraday":
            return {"as_of": None, "data": []}
        if path == "/flow/intraday-alerts" and params.get("date") == "2026-11-13":
            return {"as_of": "2026-11-13T14:45:00+07:00", "data": [
                {"symbol": "FPT", "ts": "2026-11-13T14:45:00+07:00", "side": "sell", "net_val": -45e10,
                 "baseline_abs_net": 11e10, "max_abs_net": 30e10, "ratio": -4.1, "exceeds_max": True,
                 "level": "Mạnh", "first_crossed": "2026-11-13T10:12:00+07:00", "sessions": 20}]}
        if path.startswith("/flow/intraday/"):
            return {"data": [{"ts": "2026-11-13T14:45:00+07:00", "net_val": 4e9}]}
        if path == "/market/live":
            raise ApiError("Chưa có dữ liệu", 404, "no_data")
        if path == "/health/data-quality":
            return {"messages": 10, "symbols_received": 1, "symbols_expected": 2, "missing": ["ACB"],
                    "duplicates_dropped": 0, "disconnects": [], "decreasing_cumulative": [], "end_of_day": []}
        return {"data": []}


def test_live_page_without_data_explains_and_jumps_to_recorded_day(monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from src.app import common
    fake = LiveFakeApi()
    monkeypatch.setattr(common, "api", lambda: fake)
    common.fetch.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/app/views/live.py"), default_timeout=30)
    at.query_params["ngay"] = "2026-11-16"            # ngày máy tắt cả phiên
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Không có dữ liệu trong phiên" in text and "Không ảnh hưởng phần còn lại" in text
    # lịch ngày đã ghi: ngày có dữ liệu bấm được, ngày khác mờ (14/11 thứ Bảy, 16/11 máy tắt)
    assert not at.button(key="lv_calday_2026-11-13").disabled
    assert at.button(key="lv_calday_2026-11-14").disabled and at.button(key="lv_calday_2026-11-16").disabled
    at.button(key="lv_calday_2026-11-13").click().run()
    assert not at.exception
    assert at.date_input(key="lv_day").value == date(2026, 11, 13)
    assert ("/flow/intraday", {"date": "2026-11-13"}) in fake.calls
    assert not at.info                                 # bộ ghi SSI của hệ thống → không ghi chú nguồn
    shown = " ".join(m.value for m in at.markdown)
    assert "**FPT** bán ròng 450.000.000.000 đ" in shown and "gấp **4,1 lần**" in shown and "từ 10:12" in shown


def test_live_page_marks_imported_day(monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from src.app import common
    monkeypatch.setattr(common, "api", lambda: LiveFakeApi())
    common.fetch.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/app/views/live.py"), default_timeout=30)
    at.query_params["ngay"] = "2026-11-06"
    at.run()
    assert not at.exception
    assert len(at.info) == 1 and "bộ ghi khác" in at.info[0].value


def test_resolve_trading_day_snaps_weekends_and_holidays():
    from src.app.common import resolve_trading_day

    days = ["2026-11-25", "2026-11-23", "2026-11-20"]
    assert resolve_trading_day(date(2026, 11, 25), days) == "2026-11-25"
    assert resolve_trading_day(date(2026, 11, 24), days) == "2026-11-23"  # ngày nghỉ/thiếu → lùi phiên trước
    assert resolve_trading_day(date(2026, 11, 22), days) == "2026-11-20"  # Chủ Nhật → thứ Sáu
    assert resolve_trading_day(date(2026, 11, 10), days) == "2026-11-20"  # trước ngày cũ nhất → ngày cũ nhất
    assert resolve_trading_day(None, days) == "2026-11-25"


def test_sidebar_hides_session_without_foreign_flow_yet(monkeypatch):
    """17/11/2026 16:21: SSI đã có chỉ số phiên 17/11 nhưng chưa có số khối ngoại → không chọn sẵn phiên đó."""
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from src.app import common

    class Api:
        def get(self, path, **params):
            if path == "/market/index":
                return {"data": [{"date": d} for d in ("2026-11-13", "2026-11-16", "2026-11-17")]}
            if path == "/health":
                return {"status": "ok", "db_ok": True, "ws_connected": False, "room_stale": False,
                        "last_daily_date": "2026-11-16", "daily_stale": True, "expected_daily_date": "2026-11-17"}
            raise ApiError("Không có dữ liệu", 404, "no_data")

    monkeypatch.setattr(common, "api", lambda: Api())
    common.fetch.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/app/streamlit_app.py"), default_timeout=30)
    at.run()
    assert not at.exception
    picker = at.sidebar.date_input(key="day_picker")
    assert picker.value == date(2026, 11, 16)
    assert picker.min == date(2026, 11, 13) and picker.max == date(2026, 11, 16)  # AppTest: .min/.max (không có min_value)
    assert at.session_state["day"] == "2026-11-16"
    assert any("SSI chưa công bố số khối ngoại" in c.value and "17/11/2026" in c.value for c in at.sidebar.caption)

def test_overview_explains_numbers_with_long_run_context(monkeypatch):
    """Tổng quan: dòng "Bối cảnh" (vì sao số âm nhiều) + mục "Cách đọc các con số" kèm bảng theo năm."""
    from pathlib import Path

    import streamlit as st
    from streamlit.testing.v1 import AppTest

    from src.app import common

    class Api:
        def get(self, path, **params):
            if path == "/market/index":
                return {"data": [{"date": "2026-11-18"}]}
            if path == "/health":
                return {"status": "ok", "db_ok": True, "ws_connected": False, "room_stale": False,
                        "last_daily_date": "2026-11-18", "daily_stale": False}
            if path == "/flow/summary":
                return {"date": "2026-11-18", "as_of": "2026-11-18", "total_net_val": -990_170_838_450,
                        "net_buy_count": 4, "net_sell_count": 26, "symbols": 30, "top_buy_sector": None,
                        "top_sell_sector": {"sector": "Ngân hàng", "net_val": -418_911_985_750},
                        "total_deal_val": 3_553_369_847_600}
            if path == "/alerts":
                return {"as_of": "2026-11-18", "data": []}
            if path == "/flow/net-history":
                return {"as_of": "2026-11-18", "start": "2024-01-02", "end": "2026-11-18", "sessions": 716,
                        "net_sell_sessions": 506, "net_buy_sessions": 210, "total_net_val": -265_435_000_000_000,
                        "years": [{"year": 2026, "sessions": 217, "net_sell_sessions": 163, "net_buy_sessions": 54,
                                   "total_net_val": -96_911_000_000_000}]}
            if path == "/flow/ranking":
                return {"as_of": "2026-11-18", "data": []}
            raise ApiError("Không có dữ liệu", 404, "no_data")

    monkeypatch.setattr(common, "api", lambda: Api())
    st.cache_data.clear()   # cả cache health() (30 giây) của test khác, không chỉ common.fetch
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/app/streamlit_app.py"), default_timeout=30)
    at.run()
    assert not at.exception
    page =" ".join(str(getattr(e, "value", "")) for e in at.get("html")) + " ".join(m.value for m in at.markdown)
    assert "khối ngoại bán ròng 506/716 phiên (71%)" in page and "không phải lỗi dữ liệu" in page
    assert any(e.label == "Cách đọc các con số" for e in at.expander)
    assert "âm (−, màu đỏ) là bán ròng" in page


def test_live_page_today_shows_websocket_stream_and_flags_new_messages(monkeypatch):
    """Hôm nay: thanh trạng thái WebSocket + luồng bản tin; lần làm mới sau, bản tin mới có nhãn MỚI."""
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    from src.app import common

    today = common.today_vn().isoformat()

    def msg(sec, symbol, buy, sell):
        return {"recv_ts": f"{today}T10:00:{sec:02d}+07:00", "symbol": symbol, "ts": f"{today}T10:00:00+07:00",
                "fbuy_val": buy, "fsell_val": sell, "net_val": buy - sell}

    class Fake(LiveFakeApi):
        def __init__(self):
            super().__init__()
            self.recent = [msg(5, "FPT", 5_000_000_000, 7_000_000_000)]

        def get(self, path, **params):
            if path == "/health/stream":
                self.calls.append((path, params))
                return {"as_of": f"{today}T10:00:08+07:00", "connected": True, "session_open": True,
                        "last_message_at": self.recent[0]["recv_ts"], "seconds_since_last": 3.0,
                        "messages_today": 6487, "recent": list(self.recent)}
            return super().get(path, **params)

    fake = Fake()
    monkeypatch.setattr(common, "api", lambda: fake)
    common.fetch.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/app/views/live.py"), default_timeout=30)
    at.query_params["ngay"] = today
    at.run()
    assert not at.exception
    page = " ".join(str(getattr(e, "value", "")) for e in at.get("html"))
    assert "ĐANG NHẬN TRỰC TIẾP TỪ SSI QUA WEBSOCKET" in page and "6.487 bản tin" in page
    assert "Luồng bản tin WebSocket" in page and "−2.000.000.000 đ" in page and "MỚI" not in page
    fake.recent.insert(0, msg(9, "ACB", 3_000_000_000, 1_000_000_000))   # bản tin mới tới
    at.run()
    page = " ".join(str(getattr(e, "value", "")) for e in at.get("html"))
    assert "MỚI" in page and "+2.000.000.000 đ" in page


def test_theme_css_has_no_less_than_sign():
    """st.html lọc qua DOMPurify: một dấu "<" trong CSS (kể cả trong comment) làm xoá CẢ thẻ style → mất toàn bộ
    giao diện (đã gặp 01/12/2026 với comment "lv_calday_<ngày>")."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "src/app/theme.css").read_text(encoding="utf-8")
    assert "<" not in css
