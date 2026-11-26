"""Trang Cảnh báo: lọc theo mức / khoảng / mã; bấm vào mã để mở trang Theo mã."""
import html as _html

import streamlit as st

from src.app import common
from src.app.api_client import ApiError
from src.app.formatting import date_label, date_short

day = common.selected_day()
if day is None:
    st.stop()

common.hero_banner(
    "GIÁM SÁT BẤT THƯỜNG · THỐNG KÊ & HỌC MÁY",
    "Cảnh báo dòng tiền bất thường",
    "Phiên có dòng tiền khối ngoại khác thường so với chính mã đó, kèm lý do. Tín hiệu để xem xét thêm, không phải khuyến nghị mua bán.",
    dot_color="#E11D48",
    chips=["z-score 20 phiên", "Luật chuỗi / Room", "Isolation Forest"],
    variant="alerts",
)

f1, f2, f3 = st.columns([1.4, 1.4, 1])
levels = f1.pills("Mức", list(common.LEVELS), selection_mode="multi", default=["high", "medium"],
                  format_func=lambda lv: common.LEVEL_LABEL[lv], help=common.HELP["level"], key="al_levels")
span = f2.segmented_control("Khoảng", [1, 7, 30], default=1, key="al_span",
                            format_func=lambda d: "Phiên này" if d == 1 else f"{d} ngày",
                            help="Phiên đang chọn ở thanh bên, hoặc 7 / 30 ngày tính lùi từ phiên đó.") or 1
try:
    symbols = [s["symbol"] for s in common.fetch("/securities", basket="VN30")["data"]]
    body = common.fetch("/alerts", date=day, days=span)
except ApiError as err:
    common.show_error(err, "Không tải được cảnh báo")
    st.stop()
symbol = f3.selectbox("Mã", ["Tất cả"] + symbols, key="al_symbol")

items = body["data"]
if symbol != "Tất cả":
    items = [a for a in items if a["symbol"] == symbol]
counts = {lv: sum(a["level"] == lv for a in items) for lv in common.LEVELS}

stat_cols = st.columns(3)
level_accent = {"high": "#DC2626", "medium": "#EA580C", "low": "#64748B"}
for col, lv in zip(stat_cols, common.LEVELS):
    col.html(
        f"<div class='ffr-stat-tile' style='border-left-color:{level_accent[lv]}'>"
        f"<span class='ffr-stat-label'>Mức {common.LEVEL_LABEL[lv]}</span>"
        f"<span class='ffr-stat-num' style='color:{level_accent[lv]}'>{counts[lv]}</span></div>"
    )

shown = [a for a in items if a["level"] in (levels or [])]
period = date_label(day) if span == 1 else f"{span} ngày đến {date_short(day)}"
if not shown:
    st.info(f"Không có cảnh báo nào khớp bộ lọc ({period}). Thử chọn thêm mức Thấp hoặc khoảng dài hơn.",
            icon=":material/notifications_off:")
    st.stop()

PT_YES_TIP = (
    "Giao dịch thoả thuận chiếm ≥ 50% tổng giá trị giao dịch của mã trong phiên này. "
    "Số liệu khối ngoại của SSI gồm cả thoả thuận, nên cảnh báo có thể xuất phát từ một lệnh "
    "thoả thuận lớn thay vì dòng tiền khớp lệnh trên sàn."
)
LEVEL_PILL_STYLE = {
    "high": "background:#FEE2E2;color:#B91C1C;border:1px solid #FCA5A5",
    "medium": "background:#FFEDD5;color:#C2410C;border:1px solid #FDBA74",
    "low": "background:#F1F5F9;color:#475569;border:1px solid #CBD5E1",
}


def _pt_cell(dominated: bool) -> str:
    if not dominated:
        return "<span class='ffr-deal-empty'>–</span>"
    return (f"<span class='ffr-deal-empty'><span class='ffr-pt-yes'>Có</span>"
            f"<span class='ffr-tip' tabindex='0'>?<span class='ffr-tip-pop'>{_html.escape(PT_YES_TIP)}</span></span>"
            "</span>")


def _alerts_table_html(rows: list[dict]) -> str:
    headers = ("Phiên", "Mã", "Ngành", "Mức", "Chiều", "Lý do", "Nguồn", "Thoả thuận lớn")
    head_html = "".join(f"<th>{h}</th>" for h in headers)
    body = []
    for a in rows:
        sym = _html.escape(a["symbol"])
        is_buy = a["direction"] == "buy"
        dir_color = "#1D4ED8" if is_buy else "#DC2626"
        dir_txt = "Mua ròng" if is_buy else "Bán ròng"
        lv_style = LEVEL_PILL_STYLE.get(a["level"], LEVEL_PILL_STYLE["low"])
        reasons = _html.escape(" · ".join(r["text"] for r in a["reasons"]) or "–")
        source = _html.escape(common.SOURCE_LABEL.get(a["source"], a["source"]))
        body.append(
            "<tr>"
            f"<td>{_html.escape(date_short(a['date']))}</td>"
            f"<td><a class='ffr-sym-link' href='/theo-ma?ma={sym}' target='_self'>{sym}</a></td>"
            f"<td>{_html.escape(a['sector'] or '–')}</td>"
            f"<td><span class='ffr-kpi-pill' style='{lv_style}'>{_html.escape(common.LEVEL_LABEL[a['level']])}</span></td>"
            f"<td style='color:{dir_color};font-weight:700'>{dir_txt}</td>"
            f"<td class='col-reason'>{reasons}</td>"
            f"<td>{source}</td>"
            f"<td class='col-pt'>{_pt_cell(bool(a['pt_dominated']))}</td>"
            "</tr>"
        )
    wrap_cls = "ffr-table-wrap is-open" if len(rows) <= 12 else "ffr-table-wrap"
    return (f"<div class='{wrap_cls}'><table class='ffr-table is-left'>"
            f"<thead><tr>{head_html}</tr></thead><tbody>{''.join(body)}</tbody></table></div>")


st.caption(f":material/touch_app: {len(shown)} cảnh báo ({period}). Bấm vào mã cổ phiếu để xem chi tiết; "
           "di chuột vào dấu ? ở cột Thoả thuận lớn để xem giải thích.")
st.html(_alerts_table_html(shown))

with st.expander("Cảnh báo được tạo thế nào?", icon=":material/help:"):
    st.markdown(
        "- **Thống kê (z-score)**: ròng phiên lệch ≥ 2 độ lệch chuẩn so với 20 phiên trước (≥ 3: mức Cao).\n"
        "- **Luật**: chuỗi mua/bán ròng chạm mốc 5, 10, 15… phiên; room ≥ 95% và vẫn đang tăng.\n"
        "- **Học máy**: mô hình Isolation Forest nhận ra mẫu dòng tiền khác hẳn bình thường (mức Cao).\n\n"
        "Chi tiết ở trang **Phương pháp**.")
