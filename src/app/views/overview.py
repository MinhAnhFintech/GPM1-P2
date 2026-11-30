"""Trang Tổng quan: câu tóm tắt → 4 thẻ số liệu → mã mua/bán ròng nhiều nhất (bấm để xem chi tiết) → ngành."""
import html
from datetime import timedelta

import pandas as pd
import streamlit as st

from src.app import charts, common, narrative
from src.app.api_client import ApiError
from src.app.formatting import as_date, date_label, pct, streak, vn_number, vnd
from src.core import explain

day = common.selected_day()
mode = common.theme_mode()
if day is None:
    st.stop()


def pdf_report(day: str) -> None:
    """Nút báo cáo PDF của phiên đang xem. Chỉ gọi API khi bấm (không tạo PDF ở mỗi lần trang chạy lại); PDF đã tạo
    được giữ theo ngày trong phiên làm việc để bấm tải nhiều lần không phải tạo lại."""
    key = f"pdf-{day}"
    with st.container(horizontal=True, horizontal_alignment="right"):
        if key not in st.session_state and st.button("Tạo báo cáo PDF", icon=":material/picture_as_pdf:",
                                                     key=f"make-{key}", help="Báo cáo cuối ngày của phiên đang xem."):
            with st.spinner("Đang tạo báo cáo PDF…"):
                try:
                    st.session_state[key] = common.api().get_bytes("/report/daily.pdf", date=day)
                except ApiError as err:
                    st.error(f"Không tạo được báo cáo PDF: {err}", icon=":material/error:")
                    return
        if key in st.session_state:
            st.download_button("Tải báo cáo PDF", data=st.session_state[key], file_name=f"ffr_{day}.pdf",
                               mime="application/pdf", icon=":material/download:", key=f"dl-{key}",
                               on_click="ignore", type="primary")


common.hero_banner("TỔNG QUAN PHIÊN · VN30", f"Tổng quan · {date_label(day)}",
                   "Dòng tiền khối ngoại toàn rổ VN30, xếp hạng mã dẫn dắt và phân bổ theo ngành ICB.",
                   chips=["VN30 · HOSE", "SSI API v3"])
pdf_report(day)

try:
    s = common.fetch("/flow/summary", date=day)
    alerts = common.fetch("/alerts", date=day, level="high")["data"]
except ApiError as err:
    common.show_error(err, "Không tải được tổng quan")
    st.stop()

net_tone = common.flow_tone(s["total_net_val"])
common.summary_box(narrative.session_summary(s, len(alerts)), tone=net_tone)


def reading_guide(day: str) -> None:
    """Bối cảnh dài hạn (vì sao số âm nhiều) + cách đọc các con số. Lỗi ở đây không làm hỏng trang."""
    try:
        h = common.fetch("/flow/net-history", end=day)
    except ApiError:
        h = None
    if h:
        text = explain.history_context(as_date(h["start"]), as_date(h["end"]), h["sessions"], h["net_sell_sessions"],
                                       h["net_buy_sessions"], h["total_net_val"])
        st.html(f"<div class='ffr-context'><b>Bối cảnh.</b> {html.escape(text)}</div>")
    with st.expander("Cách đọc các con số", icon=":material/help:"):
        st.markdown("\n".join(f"- **{term}**: {text}" for term, text in explain.READING_GUIDE))
        if h and h["years"]:
            st.markdown("**Khối ngoại trên rổ VN30 theo từng năm**")
            st.dataframe(pd.DataFrame([{
                "Năm": str(y["year"]), "Số phiên": y["sessions"],
                "Phiên bán ròng": f"{y['net_sell_sessions']} ({round(y['net_sell_sessions'] / y['sessions'] * 100)}%)",
                "Phiên mua ròng": f"{y['net_buy_sessions']} ({round(y['net_buy_sessions'] / y['sessions'] * 100)}%)",
                "Tổng ròng": vnd(y["total_net_val"]),
            } for y in h["years"]]), hide_index=True, width="stretch")


reading_guide(day)

k1, k2, k3, k4 = st.columns(4)
net_badge = "Mua ròng" if net_tone == "buy" else "Bán ròng" if net_tone == "sell" else "Cân bằng"
common.kpi(k1, "Khối ngoại ròng VN30", vnd(s["total_net_val"]),
           f"Thoả thuận cả rổ: {vnd(s['total_deal_val'], signed=False)}", help=common.HELP["net"],
           tone=net_tone, badge=net_badge)
common.kpi(k2, "Số mã mua / bán ròng", f"{s['net_buy_count']} / {s['net_sell_count']}", f"trên {s['symbols']} mã",
           help="Số mã khối ngoại mua nhiều hơn bán / bán nhiều hơn mua trong phiên.", icon="pulse")
buy, sell = s.get("top_buy_sector"), s.get("top_sell_sector")
common.kpi(k3, "Ngành mua nhiều nhất", buy["sector"] if buy else "–",
           f"Ròng {vnd(buy['net_val'])}" if buy else "Không ngành nào mua ròng",
           help="Ngành (theo chuẩn ICB) có tổng ròng dương lớn nhất trong phiên.", text=True,
           tone="buy" if buy else "neutral", badge="Dẫn đầu mua" if buy else None, icon="layers")
common.kpi(k4, "Ngành bán nhiều nhất", sell["sector"] if sell else "–",
           f"Ròng {vnd(sell['net_val'])}" if sell else "Không ngành nào bán ròng",
           help="Ngành có tổng ròng âm lớn nhất trong phiên.", text=True,
           tone="sell" if sell else "neutral", badge="Áp lực bán" if sell else None, icon="layers")

common.balance_bar(s["net_buy_count"], s["net_sell_count"], s["symbols"])
common.high_alerts_strip(alerts)

# ---------------------------------------------------------------------- xếp hạng
common.section_title("Mã được mua và bán ròng nhiều nhất",
                     "So sánh quy mô dòng tiền từng mã VN30; bấm một dòng ở bảng bên dưới để mở chi tiết.")
c1, c2, _ = st.columns([1.3, 1, 2])
window = c1.segmented_control("Cộng dồn", [1, 5, 20], default=1, format_func=lambda w: f"{w} phiên",
                              help=common.HELP["window"], key="ov_window") or 1
top_n = c2.selectbox("Số mã mỗi phía", [5, 10, 15], index=1, key="ov_topn")

tables = {}
# Mỗi phía một hàng, rộng hết trang: nhãn số đồng đầy đủ ở đầu thanh có đủ chỗ (đặt cạnh nhau thì bị cắt).
left, right = st.container(), st.container()
try:
    for col, side, title in ((left, "buy", "Mua ròng"), (right, "sell", "Bán ròng")):
        rows = common.fetch("/flow/ranking", date=day, side=side, window=window, limit=top_n)["data"]
        tables[side] = rows
        with col.container(border=True):
            dot_cls = "ffr-dot-buy" if side == "buy" else "ffr-dot-sell"
            st.html(
                f"<div class='ffr-card-head'>"
                f"<span class='ffr-card-title'><span class='{dot_cls}'></span>{title}</span>"
                f"<span class='ffr-card-tag'>Top {len(rows)} · {window} phiên</span></div>"
            )
            if rows:
                st.plotly_chart(charts.ranking_bars(rows, side, mode), width="stretch",
                                config={"displayModeBar": False}, key=f"rank-{side}")
            else:
                st.caption("Không có mã nào.")
except ApiError as err:
    common.show_error(err, "Không tải được xếp hạng")

frame = pd.DataFrame([{
    "Mã": r["symbol"], "Chiều": "Mua ròng" if side == "buy" else "Bán ròng", "Ngành": r["sector"],
    f"Ròng {window} phiên": vnd(r["net_val"]), "Cường độ": pct(r["net_intensity"]), "Chuỗi": streak(r["streak"]),
    "Room đã dùng": pct(r["room_used_pct"], signed=False),
} for side in ("buy", "sell") for r in tables.get(side, [])])
if not frame.empty:
    st.caption(":material/touch_app: Bấm vào một dòng để xem chi tiết mã đó.")
    event = st.dataframe(frame, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
                         key=common.table_key("ov_rank"),
                         column_config={"Cường độ": st.column_config.TextColumn(help=common.HELP["intensity"]),
                                        "Chuỗi": st.column_config.TextColumn(help=common.HELP["streak"]),
                                        "Room đã dùng": st.column_config.TextColumn(help=common.HELP["room"])})
    if symbol := common.picked(event, frame, "Mã", "ov_rank"):
        common.go_symbol(symbol)

# ---------------------------------------------------------------------- ngành
def missing_note(table: pd.DataFrame) -> None:
    """Khung ghi chú cho ô trống ("–"): ngành nào, bao nhiêu phiên, gồm mã nào, vì sao."""
    gaps = table.isna().sum(axis=1)
    gaps = gaps[gaps > 0]
    if gaps.empty:
        return
    try:
        members: dict[str, list[str]] = {}
        for sec in common.fetch("/securities", basket="VN30")["data"]:
            members.setdefault(sec.get("sector") or "Chưa phân ngành", []).append(sec["symbol"])
    except ApiError:
        members = {}
    lines = [f"- **{name}** ({', '.join(sorted(members.get(name, []))) or 'không rõ mã'}): "
             f"trống {n}/{table.shape[1]} phiên" for name, n in gaps.items()]
    note = ("Ô \"–\" nghĩa là SSI không trả số liệu khối ngoại cho mọi mã của ngành trong phiên đó (trường mua/bán để "
            "trống, không phải bằng 0), nên hệ thống không tự điền 0. Thường gặp ở ngành chỉ có một mã mà khối ngoại "
            "giao dịch thưa: phiên có giao dịch thì SSI ghi rõ 0 ở chiều không phát sinh, còn phiên khối ngoại không "
            "mua cũng không bán thì SSI để trống. Có thể đọc ô \"–\" gần như \"không giao dịch\" (≈ 0), nhưng đó là suy "
            "luận, SSI không ghi rõ.")
    if any("GVR" in members.get(name, []) for name in gaps.index):
        note += (" GVR: SSI báo room khối ngoại bằng 0 (đã hết room), nên khối ngoại không mua thêm được, chỉ thỉnh "
                 "thoảng bán ra; phiên không có lệnh bán nào thì ô để trống.")
    with st.popover(f'Ghi chú: ô "–" là gì? ({len(gaps)} ngành)', icon=":material/help:"):
        st.markdown("**Ngành có ô trống trong khoảng đang xem**\n\n" + "\n".join(lines))
        st.caption(note)


common.section_title("Dòng tiền khối ngoại theo ngành",
                     "Bản đồ nhiệt tổng ròng các mã VN30 theo từng nhóm ngành ICB qua thời gian.")
heat_days = st.segmented_control("Khoảng thời gian", [20, 60, 120], default=20,
                                 format_func=lambda d: f"{d} ngày", key="ov_heat") or 20
try:
    heat = common.fetch("/flow/sector-heatmap", start=str(as_date(day) - timedelta(days=heat_days)), end=day)
    if heat["sectors"]:
        with st.container(border=True):
            st.plotly_chart(charts.sector_heatmap(heat, mode), width="stretch", config={"displayModeBar": False})
            st.caption("Mỗi ô là tổng ròng của các mã VN30 trong ngành ở một phiên. Xanh = mua ròng, đỏ = bán ròng, "
                       "xám = cân bằng. Ô trống: bấm nút Ghi chú bên dưới.")
        with st.expander("Bảng số liệu theo ngành (đồng)", icon=":material/table:"):
            table = pd.DataFrame(heat["values"], index=heat["sectors"], columns=[str(d)[5:] for d in heat["dates"]])
            st.dataframe(table.style.format(lambda v: vn_number(v, 0, True), na_rep="–"), width="stretch")
        missing_note(table)
except ApiError as err:
    common.show_error(err, "Không tải được dữ liệu ngành")
