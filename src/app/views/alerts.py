"""Trang Cảnh báo: lọc theo mức / khoảng / mã; bấm một dòng để mở trang Theo mã."""
import pandas as pd
import streamlit as st

from src.app import common
from src.app.api_client import ApiError
from src.app.formatting import date_label, date_short

day = common.selected_day()
if day is None:
    st.stop()

st.header("Cảnh báo dòng tiền bất thường")
st.caption("Phiên có dòng tiền khối ngoại khác thường so với chính mã đó, kèm lý do. "
           "Cảnh báo là tín hiệu để xem xét thêm, không phải khuyến nghị mua bán.")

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

with st.container(horizontal=True):
    for lv in common.LEVELS:
        st.badge(f"{common.LEVEL_LABEL[lv]}: {counts[lv]}", icon=common.LEVEL_ICON[lv], color=common.LEVEL_BADGE[lv])

shown = [a for a in items if a["level"] in (levels or [])]
period = date_label(day) if span == 1 else f"{span} ngày đến {date_short(day)}"
if not shown:
    st.info(f"Không có cảnh báo nào khớp bộ lọc ({period}). Thử chọn thêm mức Thấp hoặc khoảng dài hơn.",
            icon=":material/notifications_off:")
    st.stop()

frame = pd.DataFrame([{
    "Phiên": date_short(a["date"]), "Mã": a["symbol"], "Ngành": a["sector"] or "–",
    "Mức": common.LEVEL_LABEL[a["level"]], "Chiều": "Mua ròng" if a["direction"] == "buy" else "Bán ròng",
    "Lý do": " · ".join(r["text"] for r in a["reasons"]),
    "Nguồn": common.SOURCE_LABEL.get(a["source"], a["source"]),
    "Thoả thuận lớn": "Có" if a["pt_dominated"] else "",
} for a in shown])
tint = {common.LEVEL_LABEL[k]: v for k, v in common.LEVEL_TINT.items()}
styled = frame.style.map(lambda v: f"background-color: {tint.get(v, 'transparent')}; font-weight: 600",
                         subset=["Mức"])

st.caption(f":material/touch_app: {len(shown)} cảnh báo ({period}). Bấm vào một dòng để xem chi tiết mã.")
event = st.dataframe(styled, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                     key=common.table_key("al_table"),
                     column_config={
                         "Lý do": st.column_config.TextColumn(width="large"),
                         "Mức": st.column_config.TextColumn(help=common.HELP["level"]),
                         "Thoả thuận lớn": st.column_config.TextColumn(
                             help="Giao dịch thoả thuận chiếm ≥ 50% giá trị giao dịch của mã: tín hiệu có thể đến "
                                  "từ một giao dịch thoả thuận lớn chứ không phải dòng tiền khớp lệnh."),
                     })
if picked := common.picked(event, frame, "Mã", "al_table"):
    common.go_symbol(picked)

with st.expander("Cảnh báo được tạo thế nào?", icon=":material/help:"):
    st.markdown(
        "- **Thống kê (z-score)**: ròng phiên lệch ≥ 2 độ lệch chuẩn so với 20 phiên trước (≥ 3: mức Cao).\n"
        "- **Luật**: chuỗi mua/bán ròng chạm mốc 5, 10, 15… phiên; room ≥ 95% và vẫn đang tăng.\n"
        "- **Học máy**: mô hình Isolation Forest nhận ra mẫu dòng tiền khác hẳn bình thường (mức Cao).\n\n"
        "Chi tiết ở trang **Phương pháp**.")
