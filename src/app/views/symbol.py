"""Trang Theo mã: tóm tắt bằng lời, 4 thẻ số liệu, biểu đồ, cảnh báo gần đây. Mở thẳng: /theo-ma?ma=FPT."""
from datetime import timedelta

import pandas as pd
import streamlit as st

from src.app import charts, common, narrative
from src.app.api_client import ApiError
from src.app.formatting import as_date, date_short, pct, streak, ty, vn_number

day = common.selected_day()
mode = common.theme_mode()
if day is None:
    st.stop()

try:
    securities = {s["symbol"]: s for s in common.fetch("/securities", basket="VN30")["data"]}
except ApiError as err:
    common.show_error(err, "Không tải được danh sách mã")
    st.stop()
symbols = sorted(securities)

wanted = (st.query_params.get("ma") or st.session_state.get("symbol") or "FPT").upper()
if wanted not in securities:
    wanted = symbols[0]
c1, c2 = st.columns([1, 2.4])
symbol = c1.selectbox("Mã cổ phiếu", symbols, index=symbols.index(wanted), key="sym_select",
                      format_func=lambda s: f"{s} · {securities[s]['name'] or ''}"[:60])
st.session_state["symbol"] = symbol
st.query_params["ma"] = symbol  # đường dẫn chia sẻ được
months = c2.segmented_control("Khoảng thời gian", [3, 6, 12], default=3, format_func=lambda m: f"{m} tháng",
                              key="sym_months") or 3

info = securities[symbol]
st.header(symbol)
with st.container(horizontal=True):
    st.badge(info["sector"] or "Chưa phân ngành", icon=":material/category:", color="gray")
    st.badge("VN30", icon=":material/star:", color="blue")
    if info.get("icb_name") and info["icb_name"] != info["sector"]:
        st.badge(f"ICB: {info['icb_name']}", color="gray")

try:
    points = common.fetch(f"/flow/symbol/{symbol}", start=str(as_date(day) - timedelta(days=30 * months)),
                          end=day)["data"]
except ApiError as err:
    common.show_error(err, f"Không tải được dữ liệu {symbol}")
    st.stop()
if not points:
    st.info(f"Chưa có dữ liệu của {symbol} trong khoảng này.", icon=":material/info:")
    st.stop()

last = points[-1]
with st.container(border=True):
    st.markdown(narrative.symbol_summary(symbol, last))

m1, m2, m3, m4 = st.columns(4)
common.kpi(m1, f"Ròng phiên {date_short(last['date'])}", ty(last["net_val"]),
           f"Cường độ {pct(last['net_intensity'])}", help=common.HELP["net"])
common.kpi(m2, "Ròng cộng dồn 20 phiên", ty(last["cum_net_20"]), f"5 phiên: {ty(last['cum_net_5'])}",
           help=common.HELP["window"])
common.kpi(m3, "Chuỗi", streak(last["streak"]), help=common.HELP["streak"])
common.kpi(m4, "Room đã dùng", pct(last["room_used_pct"], signed=False),
           f"{vn_number(last['room_speed_5'], 2, True)} điểm % sau 5 phiên"
           if last["room_speed_5"] is not None else "Không có số liệu room", help=common.HELP["room"])

with st.container(border=True):
    st.plotly_chart(charts.symbol_panels(points, symbol, mode), width="stretch", config={"displayModeBar": False})

st.subheader("Cảnh báo 30 ngày gần nhất")
try:
    recent = common.fetch("/alerts", date=day, days=30, symbol=symbol)["data"]
except ApiError:
    recent = []
if not recent:
    st.caption("Không có cảnh báo nào cho mã này trong 30 ngày.")
for a in recent[:8]:
    with st.container(border=True, horizontal=True, vertical_alignment="center"):
        st.badge(common.LEVEL_LABEL[a["level"]], icon=common.LEVEL_ICON[a["level"]],
                 color=common.LEVEL_BADGE[a["level"]])
        st.markdown(f"**{date_short(a['date'])}** · {'Mua ròng' if a['direction'] == 'buy' else 'Bán ròng'} · "
                    + " · ".join(r["text"] for r in a["reasons"]))
if len(recent) > 8:
    st.caption(f"… và {len(recent) - 8} cảnh báo khác (xem trang Cảnh báo).")

with st.expander("Bảng số liệu từng phiên", icon=":material/table:"):
    st.dataframe(pd.DataFrame([{
        "Phiên": date_short(p["date"]), "Giá": vn_number(p["close_adj"], 0), "% giá": pct(p["pct_change"]),
        "Ròng": ty(p["net_val"]), "Cường độ": pct(p["net_intensity"]), "Cộng dồn 5": ty(p["cum_net_5"]),
        "Cộng dồn 20": ty(p["cum_net_20"]), "Chuỗi": streak(p["streak"]),
        "Room đã dùng": pct(p["room_used_pct"], signed=False), "Thoả thuận": ty(p["deal_val"], signed=False),
    } for p in reversed(points)]), hide_index=True, width="stretch")
