"""Trang Trong phiên: luỹ kế khối ngoại từ đầu phiên. Xem lại ngày cũ: /trong-phien?ngay=…

Trong giờ giao dịch: thanh trạng thái + luồng bản tin WebSocket làm mới mỗi 3 giây (đọc thẳng file thô của bộ ghi qua
GET /health/stream), số liệu và biểu đồ mỗi 10 giây (bộ xử lý đưa bản tin vào DB mỗi 5 giây).

Dữ liệu trong phiên là TUỲ CHỌN: chỉ có ở những ngày máy bật trong giờ giao dịch (SSI không cho tải lại). Các trang
khác dùng số cuối ngày, không phụ thuộc trang này.
"""
import calendar
import html
from datetime import date, datetime, time, timedelta

import pandas as pd
import streamlit as st

from src.app import charts, common
from src.app.api_client import ApiError
from src.app.formatting import date_label, date_short, pct, vnd, vn_number

mode = common.theme_mode()
common.hero_banner(
    "RA-ĐA TRONG PHIÊN · WEBSOCKET",
    "Diễn biến khối ngoại trong phiên",
    "Bản tin khối ngoại SSI đẩy qua WebSocket, hiển thị trực tiếp trong giờ giao dịch. Các trang khác dùng số cuối "
    "ngày, luôn đầy đủ.",
    dot_color="#059669",
    chips=["Luồng bản tin 3 giây", "room.VN30@*"],
    variant="live",
)

try:
    # 1 năm gần nhất (API mặc định 90 ngày): lịch cho chọn cả những tháng cũ hơn
    recorded = common.fetch("/flow/intraday-days", start=str(common.today_vn() - timedelta(days=366)))["data"]
except ApiError:
    recorded = []


WEEKDAYS_SHORT = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")


def _go_to(day_iso: str) -> None:
    """Bấm một ngày trên lịch → đổi ô Ngày (callback chạy trước khi trang chạy lại nên được phép đổi state widget)."""
    st.session_state["lv_day"] = date.fromisoformat(day_iso)
    st.query_params["ngay"] = day_iso


def recorded_calendar(recorded: list[str], current: date) -> None:
    """Lịch tháng gọn trong một nút bấm: ngày có dữ liệu trong phiên bấm được, ngày khác mờ (bộ ghi không chạy,
    cuối tuần, ngày nghỉ). Thay cho hàng nút ngày dài, không bị tràn khi số ngày đã ghi tăng dần."""
    days = {date.fromisoformat(d) for d in recorded}
    months = sorted({(d.year, d.month) for d in days}, reverse=True)
    default = (current.year, current.month) if (current.year, current.month) in months else months[0]
    with st.popover(f"Lịch ngày đã ghi được · {len(days)} ngày", icon=":material/calendar_month:",
                    help="Những ngày bộ ghi có chạy trong giờ giao dịch. Bấm để mở lịch và chọn ngày."):
        month = st.selectbox("Tháng", months, index=months.index(default), key="lv_cal_month",
                             format_func=lambda m: f"Tháng {m[1]:02d}/{m[0]}", label_visibility="collapsed")
        for col, name in zip(st.columns(7, gap="small"), WEEKDAYS_SHORT):
            col.caption(name)
        for week in calendar.Calendar(firstweekday=0).monthdatescalendar(*month):
            for col, d in zip(st.columns(7, gap="small"), week):
                if d.month != month[1]:
                    continue
                col.button(str(d.day), key=f"lv_calday_{d.isoformat()}", disabled=d not in days,
                           type="primary" if d == current else "secondary", width="stretch",
                           on_click=_go_to, args=(d.isoformat(),))
        st.caption("Ô xanh: có dữ liệu trong phiên, bấm để xem · ô đậm: ngày đang xem · số mờ: bộ ghi không chạy, "
                   "cuối tuần hoặc ngày nghỉ.")

try:
    default_day = date.fromisoformat(st.query_params.get("ngay", ""))
except ValueError:
    default_day = common.today_vn()
c1, c2, c3 = st.columns([1, 1.6, 1.4])
# Giá trị đầu đặt qua session_state (không truyền value=): lịch ngày đã ghi cũng gán lv_day trong callback, truyền cả
# hai thì Streamlit in cảnh báo "created with a default value but also had its value set via the Session State API".
if "lv_day" not in st.session_state:
    st.session_state["lv_day"] = default_day
live_day = c1.date_input("Ngày", format="DD/MM/YYYY", max_value=common.today_vn(), key="lv_day")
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
        st.badge("Đang trong giờ giao dịch · tự cập nhật", icon=":material/sensors:", color="green")
    elif is_today:
        st.badge("Ngoài giờ giao dịch (9:00–15:00)", icon=":material/schedule:", color="gray")
    else:
        st.badge(f"Xem lại {date_label(live_day)}", icon=":material/history:", color="gray")

if recorded:
    recorded_calendar(recorded, live_day)


STREAM_EVERY, PANEL_EVERY = "3s", "10s"
STREAM_FLOWING_SECONDS = 120   # trong giờ khớp lệnh SSI gửi room mỗi phút/mã: quá 2 phút im lặng là dữ liệu không chảy


def _ago(seconds: float | None) -> str:
    if seconds is None:
        return "–"
    if seconds < 60:
        return f"{max(0, int(seconds))} giây trước"
    if seconds < 3600:
        return f"{int(seconds // 60)} phút trước"
    return f"{int(seconds // 3600)} giờ trước"


@st.fragment(run_every=STREAM_EVERY if market_open else None)
def stream_panel() -> None:
    """Thanh trạng thái WebSocket + các bản tin room vừa nhận (mới nhất trên cùng, bản tin mới chớp sáng)."""
    try:
        s = common.fetch_live("/health/stream", limit=10)
    except ApiError:
        return
    age = s.get("seconds_since_last")
    if s["connected"] and s["session_open"] and age is not None and age <= STREAM_FLOWING_SECONDS:
        state, label = "live", "ĐANG NHẬN TRỰC TIẾP TỪ SSI QUA WEBSOCKET"
    elif s["connected"] and not s["session_open"]:
        state, label = "idle", "WebSocket đang mở · ngoài giờ khớp lệnh SSI không gửi bản tin"
    elif s["connected"]:
        state, label = "wait", "WebSocket đang mở · hơn 2 phút chưa có bản tin mới"
    else:
        state, label = "off", "Bộ ghi WebSocket không kết nối"
    last = s.get("last_message_at")
    if not last:
        last_txt = "Chưa có bản tin nào"
    elif str(last)[:10] == common.today_vn().isoformat():
        last_txt = f"Bản tin cuối: {_ago(age)} ({str(last)[11:19]})"
    else:   # bản tin từ ngày khác: ghi rõ ngày giờ thay vì "289 giờ trước"
        last_txt = f"Bản tin cuối: {date_short(last)} lúc {str(last)[11:19]}"
    parts = [f"<span class='ffr-live-dot'></span><b>{html.escape(label)}</b>", f"<span>{last_txt}</span>",
             f"<span>Đã nhận hôm nay: {vn_number(s['messages_today'], 0)} bản tin</span>"]
    if market_open:
        parts.append(f"<span>Tự làm mới mỗi {STREAM_EVERY[:-1]} giây</span>")
    seen = st.session_state.get("lv_seen") or set()
    keys, rows_html = set(), []
    for m in s["recent"]:
        key = f"{m['recv_ts']}|{m['symbol']}"
        keys.add(key)
        new = bool(seen) and key not in seen          # lần đầu mở trang không chớp cả bảng
        net = m["net_val"]
        color = "#1D4ED8" if (net or 0) > 0 else "#DC2626" if (net or 0) < 0 else "#334155"
        tag = "<span class='ffr-new-tag'>MỚI</span>" if new else ""
        rows_html.append(
            f"<tr class='{'is-new' if new else ''}'><td>{str(m['recv_ts'])[11:19]}</td>"
            f"<td><b>{html.escape(m['symbol'])}</b>{tag}</td>"
            f"<td class='num'>{vnd(m['fbuy_val'], signed=False)}</td><td class='num'>{vnd(m['fsell_val'], signed=False)}</td>"
            f"<td class='num' style='color:{color}'>{vnd(net)}</td></tr>")
    st.session_state["lv_seen"] = keys
    feed = ("<div class='ffr-feed'><div class='ffr-feed-head'>Luồng bản tin WebSocket room.VN30 "
            "<span>mới nhất trên cùng · mua/bán/ròng là luỹ kế từ đầu phiên của mã</span></div>"
            "<div class='ffr-feed-wrap'><table><thead><tr><th>Giờ nhận</th><th>Mã</th><th class='num'>Mua</th>"
            "<th class='num'>Bán</th><th class='num'>Ròng</th></tr></thead><tbody>"
            f"{''.join(rows_html)}</tbody></table></div></div>") if rows_html else ""
    st.html(f"<div class='ffr-live-bar state-{state}'>{''.join(parts)}</div>{feed}")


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


@st.fragment(run_every=PANEL_EVERY if market_open else None)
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
                st.caption("Xem một ngày đã ghi: bấm nút **Lịch ngày đã ghi được** phía trên.")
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
    prev_key = f"lv_prev_total_{day}"
    prev = st.session_state.get(prev_key)
    st.session_state[prev_key] = total
    change = None
    if prev is not None and market_open:   # cho thấy số đang nhảy giữa hai lần làm mới
        diff = total - prev
        change = (f"{'▲' if diff > 0 else '▼'} {vnd(diff)} so với {PANEL_EVERY[:-1]} giây trước" if diff
                  else f"Chưa đổi so với {PANEL_EVERY[:-1]} giây trước")
    k1, k2, k3, k4 = st.columns(4)
    common.kpi(k1, "Khối ngoại ròng từ đầu phiên", vnd(total), change, help=common.HELP["net"],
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
    # Mỗi biểu đồ một hàng, rộng hết trang (đặt cạnh nhau thì cả hai đều chật): cả rổ trước, rồi chi tiết một mã.
    with st.container(border=True):
        st.markdown("**Ròng từ đầu phiên, từng mã**")
        st.caption("Đơn vị: đồng · cột xanh hướng lên: mua ròng · cột đỏ hướng xuống: bán ròng · "
                   "sắp từ mua ròng nhiều nhất (trái) đến bán ròng nhiều nhất (phải)")
        st.plotly_chart(charts.intraday_bars(rows, mode), width="stretch", config={"displayModeBar": False})
    with st.container(border=True):
        st.markdown(f"**{symbol}: ròng cộng dồn theo thời gian**")
        st.caption("Đơn vị: đồng · đổi mã ở ô **Mã xem diễn biến** phía trên · kéo ngang để xem kỹ")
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


if is_today:
    stream_panel()
live_panel(str(live_day), live_symbol)
