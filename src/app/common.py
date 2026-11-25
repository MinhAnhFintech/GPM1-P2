"""Phần dùng chung giữa các trang dashboard: gọi API, thẻ số liệu, thông báo lỗi, chuyển trang."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st

from src.app.api_client import ApiClient, ApiError

VN = ZoneInfo("Asia/Ho_Chi_Minh")
PAGES: dict = {}  # tên → st.Page, điền ở streamlit_app.py

LEVELS = ("high", "medium", "low")
LEVEL_LABEL = {"high": "Cao", "medium": "Trung bình", "low": "Thấp"}
LEVEL_ICON = {"high": ":material/error:", "medium": ":material/warning:", "low": ":material/info:"}
LEVEL_BADGE = {"high": "red", "medium": "orange", "low": "gray"}
# Nền nhạt cho ô "Mức" trong bảng (luôn kèm chữ, không chỉ màu). Bán trong suốt nên hợp cả nền sáng lẫn tối.
LEVEL_TINT = {"high": "rgba(208,59,59,0.20)", "medium": "rgba(236,131,90,0.22)", "low": "rgba(250,178,25,0.20)"}
SOURCE_LABEL = {"zscore": "Thống kê (z-score)", "rule": "Luật", "iforest": "Học máy"}

HELP = {
    "net": "Giá trị mua trừ giá trị bán của nhà đầu tư nước ngoài. Dương: mua ròng (mua nhiều hơn bán). Âm: bán ròng.",
    "intensity": "Ròng chia cho tổng giá trị giao dịch của mã. Cho biết khối ngoại chiếm bao nhiêu phần trong giao "
                 "dịch: +20% nghĩa là phần mua ròng của khối ngoại bằng 1/5 tổng giao dịch.",
    "streak": "Số phiên liên tiếp khối ngoại mua ròng (hoặc bán ròng) mã này.",
    "room": "Room là số cổ phiếu tối đa nhà đầu tư nước ngoài được sở hữu. Room đã dùng gần 100% nghĩa là khối ngoại "
            "gần như không thể mua thêm.",
    "deal": "Giao dịch thoả thuận: hai bên tự thoả thuận giá và khối lượng, không qua khớp lệnh. Số liệu khối ngoại "
            "của SSI đã gồm phần này.",
    "window": "Cộng dồn ròng của 1, 5 hoặc 20 phiên gần nhất tính đến phiên đang xem.",
    "level": "Cao: bất thường mạnh (z ≥ 3, mô hình học máy, hoặc nhiều lý do cùng lúc). Trung bình: z ≥ 2 hoặc chuỗi "
             "dài. Thấp: chuỗi vừa chạm mốc 5 phiên, room gần đầy và còn tăng.",
}

GLOSSARY = [
    ("Khối ngoại", "Nhà đầu tư nước ngoài (quỹ, tổ chức, cá nhân nước ngoài)."),
    ("Mua ròng / bán ròng", "Mua nhiều hơn bán / bán nhiều hơn mua trong phiên, tính bằng giá trị (đồng)."),
    ("VN30", "Rổ 30 cổ phiếu vốn hoá lớn, thanh khoản cao nhất sàn HOSE."),
    ("Room", "Giới hạn số cổ phiếu khối ngoại được sở hữu ở một công ty."),
    ("Thoả thuận", "Giao dịch hai bên tự thoả thuận, không qua khớp lệnh trên sàn."),
    ("Cường độ ròng", "Ròng / tổng giá trị giao dịch của mã, đo mức chi phối của khối ngoại."),
    ("z-score", "Ròng hôm nay lệch bao nhiêu lần độ lệch chuẩn so với 20 phiên trước. |z| ≥ 2 là hiếm gặp."),
    ("Isolation Forest", "Mô hình học máy tìm những phiên có \"hình dạng\" dòng tiền khác hẳn bình thường."),
]


def today_vn() -> date:
    """Ngày theo giờ Việt Nam (container có thể chạy giờ UTC)."""
    return datetime.now(VN).date()


@st.cache_resource
def api() -> ApiClient:
    return ApiClient()


@st.cache_data(ttl=300, show_spinner="Đang tải dữ liệu…")
def fetch(path: str, **params):
    return api().get(path, **params)


def fetch_live(path: str, **params):
    """Không cache: dữ liệu trong phiên."""
    return api().get(path, **params)


def theme_mode() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except AttributeError:
        return "light"


def kpi(col, label: str, value: str, note: str | None = None, help: str | None = None, text: bool = False) -> None:
    """Thẻ số liệu có viền. Ghi chú nằm trong thẻ (không dùng delta của st.metric: mũi tên sai chiều với dấu −).

    text=True cho giá trị là chữ dài (tên ngành): cho xuống dòng thay vì bị st.metric cắt thành "Thực phẩ…"."""
    with col.container(border=True):
        if text:
            st.caption(label, help=help)
            st.markdown(f"<div style='font-size:1.55rem;line-height:1.25;margin:-0.35rem 0 0.25rem'>{value}</div>",
                        unsafe_allow_html=True)
        else:
            st.metric(label, value, help=help)
        if note:
            st.caption(note)


def show_error(err: ApiError, where: str = "") -> None:
    """Lỗi kèm cách khắc phục và nút thử lại."""
    if err.status == 404:
        st.info(str(err), icon=":material/info:")
        return
    st.error(f"{where + ': ' if where else ''}{err}", icon=":material/cloud_off:")
    if st.button("Thử lại", icon=":material/refresh:", key=f"retry-{where}-{id(err)}"):
        fetch.clear()
        st.rerun()


def selected_day() -> str | None:
    return st.session_state.get("day")


def go_symbol(symbol: str) -> None:
    st.session_state["symbol"] = symbol
    st.switch_page(PAGES["symbol"])


def table_key(name: str) -> str:
    """Khoá cho bảng có thể chọn dòng. Đổi khoá sau khi chuyển trang để lần quay lại không tự chọn lại dòng cũ."""
    version = st.session_state.setdefault(f"_ver_{name}", 0)
    return f"{name}-{version}"


def picked(event, frame, column: str, name: str) -> str | None:
    rows = getattr(getattr(event, "selection", None), "rows", None)
    if not rows:
        return None
    st.session_state[f"_ver_{name}"] = st.session_state.get(f"_ver_{name}", 0) + 1
    return str(frame.iloc[rows[0]][column])
