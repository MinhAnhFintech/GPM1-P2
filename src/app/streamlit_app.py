"""Dashboard Ra-đa khối ngoại (nhiều trang, mỗi trang có đường dẫn riêng).

streamlit run src/app/streamlit_app.py --server.port 8502
Cần backend đang chạy (API_URL, mặc định http://localhost:8001).
"""
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # streamlit chỉ thêm thư mục của file vào sys.path
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from src.app import common  # noqa: E402
from src.app.api_client import ApiError  # noqa: E402
from src.app.formatting import date_label, date_short  # noqa: E402

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Ra-đa khối ngoại VN30", page_icon=":material/radar:", layout="wide")

PAGES = {
    "overview": st.Page("views/overview.py", title="Tổng quan", icon=":material/dashboard:", default=True),  # ở "/"
    "live": st.Page("views/live.py", title="Trong phiên", icon=":material/bolt:", url_path="trong-phien"),
    "alerts": st.Page("views/alerts.py", title="Cảnh báo", icon=":material/notifications:", url_path="canh-bao"),
    "symbol": st.Page("views/symbol.py", title="Theo mã", icon=":material/candlestick_chart:", url_path="theo-ma"),
    "market": st.Page("views/market.py", title="Thị trường", icon=":material/show_chart:", url_path="thi-truong"),
    "method": st.Page("views/method.py", title="Phương pháp", icon=":material/menu_book:", url_path="phuong-phap"),
}
common.PAGES.update(PAGES)


def sidebar() -> None:
    with st.sidebar:
        st.markdown("### :material/radar: Ra-đa khối ngoại")
        st.caption("Dòng tiền nhà đầu tư nước ngoài trên 30 cổ phiếu lớn nhất sàn HOSE (rổ VN30). Nguồn: SSI.")
        try:
            rows = common.fetch("/market/index", index="VNINDEX",
                                start=str(common.today_vn() - timedelta(days=200)))["data"]
        except ApiError as err:
            common.show_error(err, "Không tải được danh sách phiên")
            return
        days = sorted((r["date"] for r in rows), reverse=True)
        # SSI công bố indexSummary trước securitiesSummary (17/11/2026: 16:21 đã có chỉ số, chưa có số khối ngoại):
        # chỉ cho chọn phiên đã có số khối ngoại, phiên đang chờ SSI ghi chú riêng.
        try:
            last_flow = str(health()["last_daily_date"] or "")
        except ApiError:
            last_flow = ""
        pending = [d for d in days if last_flow and d > last_flow]
        days = [d for d in days if not last_flow or d <= last_flow]
        if not days:
            st.warning("Chưa có dữ liệu. Chạy: python -m scripts.backfill", icon=":material/database:")
            return
        if st.session_state.get("day") not in days:
            st.session_state["day"] = days[0]
        st.selectbox("Phiên giao dịch", days, key="day", format_func=date_label,
                     help="Áp dụng cho các trang Tổng quan, Cảnh báo, Theo mã, Thị trường.")
        if pending:
            st.caption(f":material/hourglass_top: Phiên {', '.join(date_short(d) for d in sorted(pending))}: SSI chưa "
                       "công bố số khối ngoại cuối ngày, hệ thống tự tải lại mỗi giờ (tới 23:00).")
        elif st.session_state["day"] != days[0]:
            st.caption(f"Đang xem phiên cũ. Phiên mới nhất: {date_short(days[0])}.")
        system_status(days[0])
        with st.expander("Hướng dẫn nhanh", icon=":material/help:"):
            st.markdown(
                "1. **Tổng quan**: khối ngoại mua hay bán, mã và ngành nào nổi bật.\n"
                "2. Bấm vào một mã trong bảng để mở **Theo mã**.\n"
                "3. **Cảnh báo**: phiên có dòng tiền bất thường, kèm lý do.\n"
                "4. **Trong phiên** (tuỳ chọn): diễn biến từng phút, chỉ có ở ngày máy bật trong giờ giao dịch.\n\n"
                "Xanh lam = mua ròng, đỏ = bán ròng. Di chuột vào biểu tượng ⓘ để xem giải thích.")


@st.cache_data(ttl=30, show_spinner=False)
def health() -> dict:
    return common.api().get("/health")


def system_status(latest_day: str) -> None:
    st.markdown("**Trạng thái hệ thống**")
    try:
        health_info = health()
    except ApiError:
        st.badge("Không kết nối được backend", icon=":material/cloud_off:", color="red")
        return
    st.badge(f"Dữ liệu ngày: {date_short(latest_day)}", icon=":material/calendar_today:", color="gray")
    if not health_info["ws_connected"]:
        st.badge("Bộ ghi trong phiên: tắt (tuỳ chọn)", icon=":material/power_settings_new:", color="gray",
                 help="Chỉ trang Trong phiên cần bộ ghi chạy trong giờ giao dịch. Các trang khác dùng số cuối ngày.")
    elif health_info.get("room_stale"):
        st.badge("Bộ ghi: kết nối nhưng không nhận bản tin", icon=":material/error:", color="orange",
                 help="Trong giờ khớp lệnh mà hơn 3 phút không có bản tin room. Xem: docker compose logs recorder")
    else:
        st.badge("Bộ ghi trong phiên: đang chạy", icon=":material/check_circle:", color="green")
    if health_info.get("daily_stale") and health_info.get("expected_daily_date"):
        st.badge(f"Chưa có số cuối ngày phiên {date_short(health_info['expected_daily_date'])}",
                 icon=":material/schedule:", color="gray",
                 help="Tác vụ 15:45 chưa chạy cho phiên này (máy tắt?) hoặc hôm đó là ngày nghỉ lễ.")
    if not health_info["db_ok"]:
        st.badge("Cơ sở dữ liệu: lỗi", icon=":material/error:", color="red")


sidebar()
st.navigation(list(PAGES.values()), position="top").run()
