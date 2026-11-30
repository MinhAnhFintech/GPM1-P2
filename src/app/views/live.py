"""Trang Trong phiên: luỹ kế khối ngoại từ đầu phiên, tự cập nhật mỗi 30 giây. Xem lại ngày cũ: /trong-phien?ngay=…

Dữ liệu trong phiên là TUỲ CHỌN: chỉ có ở những ngày máy bật trong giờ giao dịch (SSI không cho tải lại). Các trang
khác dùng số cuối ngày, không phụ thuộc trang này.
"""
from datetime import date, datetime, time

import pandas as pd
import streamlit as st

from src.app import charts, common
from src.app.api_client import ApiError
from src.app.formatting import date_label, date_short, pct, vnd, vn_number

mode = common.theme_mode()
common.hero_banner(
    "RA-ĐA TRONG PHIÊN · WEBSOCKET",
    "Diễn biến khối ngoại trong phiên",
    "Cập nhật từng phút cho những ngày máy bật trong giờ giao dịch (tuỳ chọn). Các trang khác dùng số cuối ngày, luôn đầy đủ.",
    dot_color="#059669",
    chips=["Realtime 30s", "room.VN30@*"],
    variant="live",
)

try:
    recorded = common.fetch("/flow/intraday-days")["data"]
except ApiError:
    recorded = []


def _jump() -> None:
    """Bấm một ngày đã ghi → đổi ô Ngày (callback chạy trước khi trang chạy lại nên được phép đổi state widget)."""
    picked = st.session_state.get("lv_pick")
    if picked:
        st.session_state["lv_day"] = date.fromisoformat(picked)
        st.query_params["ngay"] = picked

try:
    default_day = date.fromisoformat(st.query_params.get("ngay", ""))
except ValueError:
    default_day = common.today_vn()
c1, c2, c3 = st.columns([1, 1.6, 1.4])
live_day = c1.date_input("Ngày", value=default_day, format="DD/MM/YYYY", max_value=common.today_vn(), key="lv_day")
try:
    symbols = [s["symbol"] for s in common.fetch("/securities", basket="VN30")["data"]]
except ApiError as err:
    common.show_error(err, "Không tải được danh sách mã")
    st.stop()
preferred = st.session_state.get("symbol", "FPT")
live_symbol = c2.selectbox("Mã xem diễn biến", symbols, key="lv_symbol",
                           index=symbols.index(preferred) if preferred in symbols else 0)

now = datetime.now(common.VN)
is_today = live_day == now.date()
market_open = is_today and now.weekday() < 5 and time(9, 0) <= now.time() <= time(15, 0)
with c3:
    st.write("")
    if market_open:
        st.badge("Đang trong giờ giao dịch · tự cập nhật 30 giây", icon=":material/sensors:", color="green")
    elif is_today:
        st.badge("Ngoài giờ giao dịch (9:00–15:00)", icon=":material/schedule:", color="gray")
    else:
        st.badge(f"Xem lại {date_label(live_day)}", icon=":material/history:", color="gray")

if recorded:
    st.pills("Ngày đã ghi được", recorded[:10], format_func=date_short, key="lv_pick", on_change=_jump,
             help="Những ngày bộ ghi có chạy trong giờ giao dịch (10 ngày gần nhất). Bấm để xem.")


ALERT_HELP = ("Ròng khối ngoại từ đầu phiên của mỗi mã, so với trung bình |ròng| MỘT NGÀY của 20 phiên trước (số cuối "
              "ngày, không cần lịch sử trong phiên). Gấp ≥ 2 lần: Chú ý · ≥ 3 lần: Mạnh. Bỏ qua mã có ròng dưới 10.000.000.000 đ. "
              "Mới giữa phiên đã vượt mức cả ngày là tín hiệu càng mạnh. Đây là thống kê, không phải khuyến nghị.")


def alerts_panel(day: str) -> None:
    try:
        alerts = common.fetch_live("/flow/intraday-alerts", date=day)["data"]
    except ApiError as err:
        common.show_error(err, "Không tính được cảnh báo trong phiên")
        return
    with st.container(border=True):
        st.markdown("**:material/campaign: Cảnh báo trong phiên** · so với mức thường ngày của chính mã",
                    help=ALERT_HELP)
        if not alerts:
            st.caption("Chưa mã nào có ròng từ đầu phiên gấp 2 lần mức trung bình một ngày (và từ 10.000.000.000 đ trở lên).")
            return
        for a in alerts:
            buy = a["side"] == "buy"
            badge = f":{'blue' if buy else 'red'}-badge[{a['level']}]"
            at = str(a.get("first_crossed") or "")[11:16]
            since = (f" · đã vượt ngay khi bắt đầu có dữ liệu ({at})" if a.get("crossed_at_start")
                     else f" · vượt ngưỡng từ {at}" if at else "")
            record = f" · **cao hơn mọi phiên trong {a['sessions']} phiên trước**" if a["exceeds_max"] else ""
            st.markdown(f"{badge} **{a['symbol']}** {'mua' if buy else 'bán'} ròng "
                        f"{vnd(abs(a['net_val']), signed=False)} từ đầu phiên, gấp **{vn_number(abs(a['ratio']), 1)} "
                        f"lần** mức một ngày thường ({vnd(a['baseline_abs_net'], signed=False)}){since}{record}")


@st.fragment(run_every="30s" if market_open else None)
def live_panel(day: str, symbol: str) -> None:
    try:
        snap = common.fetch_live("/flow/intraday", date=day)
    except ApiError as err:
        common.show_error(err, "Không tải được dữ liệu trong phiên")
        return
    rows = snap["data"]
    if not rows:
        with st.container(border=True):
            st.markdown(f"#### :material/hourglass_empty: Không có dữ liệu trong phiên ngày {date_label(day)}")
            st.markdown("Bộ ghi chỉ ghi được khi **máy bật trong giờ giao dịch** (9:15–15:00, thứ Hai–thứ Sáu); "
                        "SSI không cho tải lại diễn biến từng phút về sau. Ngày đó máy tắt, ngày nghỉ, hoặc phiên "
                        "chưa mở thì trang này trống là bình thường.\n\n"
                        "**Không ảnh hưởng phần còn lại:** Tổng quan, Cảnh báo, Theo mã, Thị trường và báo cáo PDF "
                        "dùng số liệu cuối ngày, hệ thống tự tải bù khi máy bật lại.")
            if recorded:
                st.caption("Xem một ngày đã ghi: bấm ở hàng **Ngày đã ghi được** phía trên.")
        return
    if any(r.get("source") for r in rows):
        st.info("Ngày này có dữ liệu **nhập từ file của bộ ghi khác** (không phải bộ ghi SSI của hệ thống). Nguồn đó "
                "không tính giao dịch thoả thuận nên số mua/bán có thể thấp hơn số cuối ngày SSI vài phần trăm.",
                icon=":material/upload_file:")
    total = sum(r["net_val"] or 0 for r in rows)
    flag =next((r["session_flag"] for r in rows if r["session_flag"]), None)
    buy_cnt = sum((r["net_val"] or 0) > 0 for r in rows)
    sell_cnt = sum((r["net_val"] or 0) < 0 for r in rows)
    live_tone = common.flow_tone(total)
    k1, k2, k3, k4 = st.columns(4)
    common.kpi(k1, "Khối ngoại ròng từ đầu phiên", vnd(total), help=common.HELP["net"],
               tone=live_tone, badge="Mua ròng" if live_tone == "buy" else "Bán ròng" if live_tone == "sell" else "Cân bằng")
    common.kpi(k2, "Số mã mua / bán ròng", f"{buy_cnt} / {sell_cnt}", f"{len(rows)} mã có dữ liệu")
    try:
        live = common.fetch_live("/market/live", index="VNINDEX", date=day)
        common.kpi(k3, "VNINDEX", vn_number(live["value"], 2), f"{pct(live['pct'])} so với tham chiếu")
    except ApiError:
        common.kpi(k3, "VNINDEX", "–", "Chưa có bản tin chỉ số")
    common.kpi(k4, "Cập nhật lúc", str(snap["as_of"])[11:19] if snap["as_of"] else "–",
               f"Đợt giao dịch: {flag or '–'}",
               help="ATO: mở cửa · LO: khớp lệnh liên tục · ATC: đóng cửa · C: đã đóng cửa.", icon="clock")
    common.balance_bar(buy_cnt, sell_cnt, len(rows))
    alerts_panel(day)
    left, right = st.columns([1, 1.4])
    with left.container(border=True):
        st.markdown("**Ròng từ đầu phiên, từng mã**")
        st.plotly_chart(charts.intraday_bars(rows, mode), width="stretch", config={"displayModeBar": False})
    with right.container(border=True):
        st.markdown(f"**{symbol}: ròng cộng dồn theo thời gian**")
        points = common.fetch_live(f"/flow/intraday/{symbol}", date=day)["data"]
        if points:
            st.plotly_chart(charts.intraday_line(points, mode), width="stretch", config=charts.INTERACTIVE_CONFIG)
        else:
            st.caption(f"Chưa có bản tin của {symbol}.")
    with st.expander("Bảng số liệu", icon=":material/table:"):
        st.dataframe(pd.DataFrame([{
            "Mã": r["symbol"], "Cập nhật": str(r["ts"])[11:19], "Mua": vnd(r["fbuy_val"], signed=False),
            "Bán": vnd(r["fsell_val"], signed=False), "Ròng": vnd(r["net_val"]),
            "Room còn lại": vn_number(r["room_left"], 0), "Đợt": r["session_flag"],
        } for r in rows]), hide_index=True, width="stretch")
    with st.expander("Chất lượng dữ liệu", icon=":material/fact_check:"):
        try:
            q = common.fetch_live("/health/data-quality", date=day)
        except ApiError as err:
            common.show_error(err)
            return
        st.markdown(f"{q['messages']} bản tin · {q['symbols_received']}/{q['symbols_expected']} mã · "
                    f"bỏ trùng {q['duplicates_dropped']} · mất kết nối {len(q['disconnects'])} lần")
        if q["missing"]:
            st.markdown("Thiếu: " + ", ".join(q["missing"]))
        if q["decreasing_cumulative"]:
            st.warning("Số luỹ kế bị giảm ở: " + ", ".join(f"{d['symbol']} ({d['count']})"
                                                         for d in q["decreasing_cumulative"]),
                       icon=":material/warning:")
        if q["end_of_day"]:
            st.markdown("**Đối chiếu cuối ngày với số liệu tổng kết phiên của SSI**")
            st.dataframe(pd.DataFrame(q["end_of_day"]), hide_index=True, width="stretch")


live_panel(str(live_day), live_symbol)
