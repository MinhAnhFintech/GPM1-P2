"""Trang Theo mã: tóm tắt bằng lời, 4 thẻ số liệu, biểu đồ, cảnh báo gần đây. Mở thẳng: /theo-ma?ma=FPT."""
import html as _html
from datetime import timedelta

import streamlit as st

from src.app import charts, common, narrative
from src.app.api_client import ApiError
from src.app.formatting import as_date, date_short, pct, streak, vnd, vn_number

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
common.hero_banner(
    f"PHÂN TÍCH MÃ · {info['sector'] or 'VN30'}",
    f"{symbol} · {info.get('name') or 'Cổ phiếu VN30'}",
    f"Ngành ICB: {info.get('icb_name') or info['sector'] or 'Chưa phân ngành'} · Rổ VN30 (HOSE)",
    dot_color="#7C3AED",
    chips=["VN30", info["sector"] or "HOSE", f"{months} tháng"],
    variant="symbol",
)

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
common.summary_box(narrative.symbol_summary(symbol, last), tone=common.flow_tone(last["net_val"]))

m1, m2, m3, m4 = st.columns(4)
common.kpi(m1, f"Ròng phiên {date_short(last['date'])}", vnd(last["net_val"]),
           f"Cường độ {pct(last['net_intensity'])}", help=common.HELP["net"],
           tone=common.flow_tone(last["net_val"]))
common.kpi(m2, "Ròng cộng dồn 20 phiên", vnd(last["cum_net_20"]), f"5 phiên: {vnd(last['cum_net_5'])}",
           help=common.HELP["window"], tone=common.flow_tone(last["cum_net_20"]), icon="layers")
common.kpi(m3, "Chuỗi", streak(last["streak"]), help=common.HELP["streak"],
           tone=common.flow_tone(last["streak"]), icon="clock")
common.kpi(m4, "Room đã dùng", pct(last["room_used_pct"], signed=False),
           f"{vn_number(last['room_speed_5'], 2, True)} điểm % sau 5 phiên"
           if last["room_speed_5"] is not None else "Không có số liệu room", help=common.HELP["room"], icon="lock")

with st.container(border=True):
    chart_view = st.segmented_control(
        "Chế độ xem biểu đồ", ["flow", "price", "all"], default="flow", key="sym_chart_view",
        format_func={"flow": "Dòng tiền & Luỹ kế", "price": "Giá & Room", "all": "Tất cả (4 ô)"}.get,
    ) or "flow"
    st.plotly_chart(charts.symbol_panels(points, symbol, mode, view=chart_view), width="stretch",
                    config=charts.INTERACTIVE_CONFIG)
    st.caption("Kéo thanh trượt phía dưới hoặc bấm 1T / 3T / 6T / Tất cả để xem chi tiết · Nhấp đúp để đặt lại khung.")

common.section_title("Cảnh báo 30 ngày gần nhất", "Tín hiệu bất thường theo z-score, luật chuỗi/room và Isolation Forest.")
try:
    recent = common.fetch("/alerts", date=day, days=30, symbol=symbol)["data"]
except ApiError:
    recent = []
if not recent:
    st.caption("Không có cảnh báo nào cho mã này trong 30 ngày.")
lv_accent = {"high": "#DC2626", "medium": "#EA580C", "low": "#64748B"}
for a in recent[:8]:
    is_buy = a["direction"] == "buy"
    dir_bg, dir_fg = ("#EFF6FF", "#1D4ED8") if is_buy else ("#FEF2F2", "#DC2626")
    reasons = " · ".join(r["text"] for r in a["reasons"])
    st.html(
        f"<div class='ffr-alert-card' style='border-left-color:{lv_accent.get(a['level'], '#64748B')}'>"
        f"<div class='ffr-alert-card-main'><strong>{_html.escape(date_short(a['date']))}</strong> · "
        f"{_html.escape(reasons)}</div>"
        f"<div class='ffr-alert-card-meta'>"
        f"<span class='ffr-kpi-pill' style='background:{dir_bg};color:{dir_fg}'>"
        f"{'Mua ròng' if is_buy else 'Bán ròng'}</span>"
        f"<span class='ffr-card-tag'>{_html.escape(common.LEVEL_LABEL[a['level']])}</span></div></div>"
    )
if len(recent) > 8:
    st.caption(f"… và {len(recent) - 8} cảnh báo khác (xem trang Cảnh báo).")

DEAL_MISSING_TIP = (
    "SSI để trống trường thoả thuận trong phiên này (thường do không phát sinh giao dịch thoả thuận "
    "hoặc nguồn không công bố), nên hệ thống giữ '–' thay vì tự điền 0."
)
DEAL_ZERO_TIP = "Phiên này không phát sinh giao dịch thoả thuận (giá trị = 0 đ)."


def _deal_cell(value) -> str:
    if value is None or value == 0:
        tip = DEAL_MISSING_TIP if value is None else DEAL_ZERO_TIP
        return (f"<span class='ffr-deal-empty'>–"
                f"<span class='ffr-tip' tabindex='0'>?<span class='ffr-tip-pop'>{_html.escape(tip)}</span></span>"
                "</span>")
    return _html.escape(vnd(value, signed=False))


def _val_color(value) -> str:
    if not value:
        return ""
    return " style='color:#1D4ED8;font-weight:700'" if value > 0 else " style='color:#DC2626;font-weight:700'"


def _session_table_html(rows: list[dict]) -> str:
    headers = ("Phiên", "Giá", "% giá", "Ròng", "Cường độ", "Cộng dồn 5", "Cộng dồn 20",
               "Chuỗi", "Room đã dùng", "Thoả thuận")
    head_html = "".join(f"<th>{h}</th>" for h in headers)
    body_rows = []
    for p in reversed(rows):
        body_rows.append(
            "<tr>"
            f"<td>{_html.escape(date_short(p['date']))}</td>"
            f"<td>{_html.escape(vn_number(p['close_adj'], 0))}</td>"
            f"<td{_val_color(p['pct_change'])}>{_html.escape(pct(p['pct_change']))}</td>"
            f"<td{_val_color(p['net_val'])}>{_html.escape(vnd(p['net_val']))}</td>"
            f"<td>{_html.escape(pct(p['net_intensity']))}</td>"
            f"<td>{_html.escape(vnd(p['cum_net_5']))}</td>"
            f"<td>{_html.escape(vnd(p['cum_net_20']))}</td>"
            f"<td>{_html.escape(streak(p['streak']))}</td>"
            f"<td>{_html.escape(pct(p['room_used_pct'], signed=False))}</td>"
            f"<td>{_deal_cell(p['deal_val'])}</td>"
            "</tr>"
        )
    return (f"<div class='ffr-table-wrap'><table class='ffr-table'>"
            f"<thead><tr>{head_html}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></div>")


with st.expander("Bảng số liệu từng phiên", icon=":material/table:"):
    st.html(_session_table_html(points))
