"""Trang Thị trường: chỉ số, khối ngoại và tự doanh toàn sàn."""
from datetime import timedelta

import pandas as pd
import streamlit as st

from src.app import charts, common
from src.app.api_client import ApiError
from src.app.formatting import as_date, date_short, pct, vnd, vn_number

day = common.selected_day()
mode = common.theme_mode()
if day is None:
    st.stop()

common.hero_banner(
    "BỐI CẢNH TOÀN SÀN · HOSE",
    "Bối cảnh thị trường",
    "Theo dõi diễn biến VNINDEX / VN30 cùng dòng tiền khối ngoại, tự doanh và độ rộng toàn thị trường.",
    dot_color="#D97706",
    chips=["VNINDEX / VN30", "Khối ngoại & Tự doanh"],
    variant="market",
)
c1, c2, _ = st.columns([1, 1.3, 2])
index = c1.segmented_control("Chỉ số", ["VNINDEX", "VN30"], default="VNINDEX", key="mk_index") or "VNINDEX"
months = c2.segmented_control("Khoảng thời gian", [3, 6, 12], default=6, format_func=lambda m: f"{m} tháng",
                              key="mk_months") or 6
try:
    rows = common.fetch("/market/index", index=index, start=str(as_date(day) - timedelta(days=30 * months)),
                        end=day)["data"]
except ApiError as err:
    common.show_error(err, f"Không tải được {index}")
    st.stop()
if not rows:
    st.info(f"Chưa có dữ liệu {index}.", icon=":material/info:")
    st.stop()

last = rows[-1]
m1, m2, m3 = st.columns(3)
common.kpi(m1, f"{index} · {date_short(last['date'])}", vn_number(last["close"], 2),
           f"{pct(last['pct'])} so với phiên trước")
common.kpi(m2, "Khối ngoại ròng toàn sàn", vnd(last["foreign_net_val"]),
           f"Tự doanh công vnd chứng khoán ròng: {vnd(last['prop_net_val'])}",
           help="Toàn bộ cổ phiếu trên sàn, không chỉ VN30.",
           tone=common.flow_tone(last["foreign_net_val"]))
common.kpi(m3, "Số mã tăng / giảm / đứng giá",
           f"{last['advances']} / {last['declines']} / {last['unchanged']}" if last["advances"] is not None else "–",
           None if last["advances"] is not None else "SSI không có số liệu này cho chỉ số VN30",
           help="Độ rộng thị trường: nhiều mã tăng hơn giảm cho thấy sức mạnh lan toả.", icon="layers")
if last["advances"] is not None and last["declines"] is not None:
    breadth_total = (last["advances"] or 0) + (last["declines"] or 0) + (last["unchanged"] or 0)
    common.balance_bar(last["advances"], last["declines"], breadth_total,
                       buy_label="Tăng giá", sell_label="Giảm giá", flat_label="Đứng giá")

with st.container(border=True):
    st.plotly_chart(charts.market_panels(rows, index, mode), width="stretch", config=charts.INTERACTIVE_CONFIG)
    st.caption("Kéo thanh trượt phía dưới hoặc bấm 1T / 3T / 6T / Tất cả để xem chi tiết · Nhấp đúp để đặt lại khung.")

with st.expander("Bảng số liệu", icon=":material/table:"):
    st.dataframe(pd.DataFrame([{
        "Phiên": date_short(r["date"]), "Điểm": vn_number(r["close"], 2), "%": pct(r["pct"]),
        "Tăng": r["advances"], "Giảm": r["declines"], "Đứng": r["unchanged"],
        "Khối ngoại ròng": vnd(r["foreign_net_val"]), "Tự doanh ròng": vnd(r["prop_net_val"]),
    } for r in reversed(rows)]), hide_index=True, width="stretch")
