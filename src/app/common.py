"""Phần dùng chung giữa các trang dashboard: gọi API, thẻ số liệu, thông báo lỗi, chuyển trang."""
import html
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st

from src.app import theme
from src.app.api_client import ApiClient, ApiError

VN = ZoneInfo("Asia/Ho_Chi_Minh")
PAGES: dict = {}  # tên → st.Page, điền ở streamlit_app.py

LEVELS = ("high", "medium", "low")
LEVEL_LABEL = {"high": "Cao", "medium": "Trung bình", "low": "Thấp"}
LEVEL_ICON = {"high": ":material/error:", "medium": ":material/warning:", "low": ":material/info:"}
LEVEL_BADGE = {"high": "red", "medium": "orange", "low": "gray"}
# Nền nhạt cho ô "Mức" trong bảng (luôn kèm chữ, không chỉ màu). Dịu mắt trên nền trắng sáng.
LEVEL_TINT = {"high": "rgba(220,38,38,0.12)", "medium": "rgba(234,88,12,0.13)", "low": "rgba(202,138,4,0.14)"}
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
    """Luôn trả 'light' để đồng nhất biểu đồ với nền sáng trong .streamlit/config.toml."""
    return "light"


def flow_tone(value: float | int | None) -> str:
    """Chiều dòng tiền → tone màu ('buy' / 'sell' / 'neutral') cho KPI và khung tóm tắt."""
    if value is None or value == 0:
        return "neutral"
    return "buy" if value > 0 else "sell"


def hero_banner(eyebrow: str, title: str, subtitle: str | None = None, dot_color: str = "#2563EB",
                chips: list[str] | None = None, variant: str = "overview") -> None:
    """Tiêu đề đầu trang kiểu editorial với tông màu đặc trưng riêng theo từng tab."""
    sub_html = f"<div class='ffr-hero-sub'>{html.escape(subtitle)}</div>" if subtitle else ""
    chips_html = (
        "<div class='ffr-hero-chips'>"
        + "".join(f"<span class='ffr-chip'>{html.escape(c)}</span>" for c in chips)
        + "</div>"
    ) if chips else ""
    st.html(
        f"<div class='ffr-hero theme-{html.escape(variant)}'>{theme.HERO_WATERMARK_SVG}"
        f"<div class='ffr-hero-top'>"
        f"<div class='ffr-hero-eyebrow'>"
        f"<span class='ffr-hero-dot' style='background:{dot_color}'></span>{html.escape(eyebrow)}</div>"
        f"{chips_html}</div>"
        f"<div class='ffr-hero-title'>{html.escape(title)}</div>"
        f"{sub_html}</div>"
    )


def section_title(title: str, subtitle: str | None = None) -> None:
    """Tiêu đề phân khu có vạch nhấn dọc gọn gàng."""
    sub_html = f"<div class='ffr-section-sub'>{html.escape(subtitle)}</div>" if subtitle else ""
    st.html(
        f"<div class='ffr-section'>"
        f"<div class='ffr-section-bar'></div>"
        f"<div><div class='ffr-section-title'>{html.escape(title)}</div>{sub_html}</div>"
        f"</div>"
    )


def balance_bar(buy_count: int, sell_count: int, total: int,
                buy_label: str = "Mua ròng", sell_label: str = "Bán ròng", flat_label: str = "Cân bằng") -> None:
    """Thanh tỷ trọng số mã mua / cân bằng / bán (hoặc tăng / đứng / giảm)."""
    if total <= 0:
        return
    flat = max(0, total - buy_count - sell_count)
    b_pct = round(buy_count / total * 100)
    s_pct = round(sell_count / total * 100)
    f_pct = max(0, 100 - b_pct - s_pct)
    flat_note = f"<span style='color:#64748B'>{html.escape(flat_label)}: {flat} ({f_pct}%)</span>" if flat else ""
    st.html(
        "<div class='ffr-balance'>"
        "<div class='ffr-balance-meta'>"
        f"<span style='color:#1D4ED8'>{html.escape(buy_label)}: {buy_count} mã ({b_pct}%)</span>"
        f"{flat_note}"
        f"<span style='color:#DC2626'>{html.escape(sell_label)}: {sell_count} mã ({s_pct}%)</span>"
        "</div>"
        "<div class='ffr-balance-track'>"
        f"<div class='ffr-balance-buy' style='width:{b_pct}%'></div>"
        f"<div class='ffr-balance-flat' style='width:{f_pct}%'></div>"
        f"<div class='ffr-balance-sell' style='width:{s_pct}%'></div>"
        "</div></div>"
    )


def kpi(col, label: str, value: str, note: str | None = None, help: str | None = None, text: bool = False,
        tone: str | None = None, badge: str | None = None, icon: str | None = None) -> None:
    """Thẻ KPI Bento đồng đều chiều cao, nền chuyển sắc nhẹ, biểu tượng SVG và chữ số đơn cách."""
    t = tone or "neutral"
    color = theme.TONE_COLOR.get(t, theme.TONE_COLOR["neutral"])
    top_border = theme.TONE_BORDER.get(t, theme.TONE_BORDER["neutral"])
    bg_pill, fg_pill, bd_pill = theme.TONE_PILL.get(t, theme.TONE_PILL["neutral"])
    ico_key = icon or ("up" if t == "buy" else "down" if t == "sell" else "pulse")
    ico_svg = theme.KPI_ICONS.get(ico_key, theme.KPI_ICONS["pulse"])
    ico_html = f"<span class='ffr-kpi-ico' style='background:{bg_pill};color:{fg_pill}'>{ico_svg}</span>"
    value_cls = "ffr-kpi-value is-text" if text else "ffr-kpi-value"
    if str(value).endswith(" đ"):  # số đồng đầy đủ (18–20 ký tự): co chữ theo bề rộng thẻ, không xuống dòng
        value_cls += " is-money"
    right_html = ""
    if badge:
        right_html = (f"<span class='ffr-kpi-pill' style='background:{bg_pill};color:{fg_pill};border:1px solid {bd_pill}'>"
                      f"{html.escape(badge)}</span>")
    elif help:
        right_html = f"<span class='ffr-kpi-help' title='{html.escape(help)}'>?</span>"
    title_attr = f" title='{html.escape(help)}'" if help else ""
    note_html = f"<div class='ffr-kpi-note'>{html.escape(str(note))}</div>" if note else "<div class='ffr-kpi-note'>&nbsp;</div>"
    col.html(
        f"<div class='ffr-kpi tone-{t}' style='border-top-color:{top_border}'{title_attr}>"
        f"<div class='ffr-kpi-head'>"
        f"<span class='ffr-kpi-label-wrap'>{ico_html}<span class='ffr-kpi-label'>{html.escape(label)}</span></span>"
        f"{right_html}</div>"
        f"<div class='{value_cls}' style='color:{color}'>{html.escape(str(value))}</div>"
        f"{note_html}</div>"
    )


def high_alerts_strip(alerts: list[dict]) -> None:
    """Dải cảnh báo mức Cao nổi bật ngay trên trang Tổng quan (không tốn thêm lời gọi API)."""
    if not alerts:
        return
    chips = []
    for a in alerts[:4]:
        is_buy = a.get("direction") == "buy"
        sym_color = "#1D4ED8" if is_buy else "#DC2626"
        side_txt = "Mua ròng" if is_buy else "Bán ròng"
        reason = a["reasons"][0]["text"] if a.get("reasons") else SOURCE_LABEL.get(a.get("source", ""), "")
        chips.append(
            f"<span class='ffr-alert-chip'>"
            f"<span class='ffr-alert-sym' style='color:{sym_color}'>{html.escape(a['symbol'])}</span>"
            f"<span>{side_txt} · {html.escape(reason)}</span></span>"
        )
    more = f" · +{len(alerts) - 4} cảnh báo khác" if len(alerts) > 4 else ""
    st.html(
        "<div class='ffr-alert-strip'>"
        f"<div class='ffr-alert-strip-head'><span>Tín hiệu bất thường mức Cao ({len(alerts)}{more})</span>"
        "<span>Xem đầy đủ ở trang Cảnh báo</span></div>"
        f"<div class='ffr-alert-items'>{''.join(chips)}</div></div>"
    )


def summary_box(markdown_text: str, tone: str = "neutral") -> None:
    """Khung câu tóm tắt đầu trang, vạch nhấn và sắc nền nhẹ theo chiều dòng tiền."""
    border = theme.TONE_BORDER.get(tone, theme.TONE_BORDER["neutral"])
    rendered = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(markdown_text))
    st.markdown(f"<div class='ffr-summary tone-{tone}' style='border-left-color:{border}'>{rendered}</div>",
                unsafe_allow_html=True)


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


def resolve_trading_day(picked: date | None, trading_days: list[str]) -> str:
    """Ánh xạ ngày chọn trên lịch sang phiên giao dịch gần nhất không sau ngày đó (khi chọn cuối tuần/ngày lễ)."""
    if picked is None:
        return max(trading_days)
    target = picked.isoformat()
    earlier = [d for d in trading_days if d <= target]
    return max(earlier) if earlier else min(trading_days)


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
