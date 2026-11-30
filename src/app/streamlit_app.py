"""Dashboard Ra-đa khối ngoại (nhiều trang, mỗi trang có đường dẫn riêng).

streamlit run src/app/streamlit_app.py --server.port 8502
Cần backend đang chạy (API_URL, mặc định http://localhost:8001).
"""
import base64
import html
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # streamlit chỉ thêm thư mục của file vào sys.path
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from src.app import common, theme  # noqa: E402
from src.app.api_client import ApiError  # noqa: E402
from src.app.formatting import date_label, date_short, vnd  # noqa: E402

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Ra-đa khối ngoại VN30", page_icon=":material/radar:", layout="wide")
theme.inject()

PAGES = {
    "overview": st.Page("views/overview.py", title="Tổng quan", icon=":material/dashboard:", default=True),  # ở "/"
    "live": st.Page("views/live.py", title="Trong phiên", icon=":material/bolt:", url_path="trong-phien"),
    "alerts": st.Page("views/alerts.py", title="Cảnh báo", icon=":material/notifications:", url_path="canh-bao"),
    "symbol": st.Page("views/symbol.py", title="Theo mã", icon=":material/candlestick_chart:", url_path="theo-ma"),
    "market": st.Page("views/market.py", title="Thị trường", icon=":material/show_chart:", url_path="thi-truong"),
    "method": st.Page("views/method.py", title="Phương pháp", icon=":material/menu_book:", url_path="phuong-phap"),
}
common.PAGES.update(PAGES)


def _brand_logo_html() -> str:
    """Nếu có assets/logo.png thì dùng ảnh đó; mặc định vẽ biểu tượng radar thuần CSS (an toàn với st.html)."""
    logo_path = ROOT / "assets" / "logo.png"
    if logo_path.is_file():
        b64 = base64.b64encode(logo_path.read_bytes()).decode("ascii")
        return f"<div class='ffr-brand-logo'><img src='data:image/png;base64,{b64}' alt='Logo'/></div>"
    return "<div class='ffr-brand-logo is-radar' aria-hidden='true'></div>"


def sidebar() -> None:
    with st.sidebar:
        st.html(
            "<div class='ffr-brand'>"
            f"{_brand_logo_html()}"
            "<div><div class='ffr-brand-title'>Ra-đa khối ngoại</div>"
            "<div class='ffr-brand-sub'>Dòng tiền NĐT nước ngoài · rổ VN30 · nguồn SSI</div></div>"
            "</div>"
        )
        try:
            rows = common.fetch("/market/index", index="VNINDEX",
                                start=str(common.today_vn() - timedelta(days=200)))["data"]
        except ApiError as err:
            common.show_error(err, "Không tải được danh sách phiên")
            return
        days = sorted((r["date"] for r in rows), reverse=True)
        # SSI công bố indexSummary trước securitiesSummary (17/11/2026: 16:21 đã có chỉ số, chưa có số khối ngoại):
        # chỉ cho chọn phiên đã có số khối ngoại, phiên đang chờ SSI ghi chú riêng.
        try:
            last_flow = str(health()["last_daily_date"] or "")
        except ApiError:
            last_flow = ""
        pending = [d for d in days if last_flow and d > last_flow]
        days = [d for d in days if not last_flow or d <= last_flow]
        if not days:
            st.warning("Chưa có dữ liệu. Chạy: python -m scripts.backfill", icon=":material/database:")
            return
        min_day, max_day = date.fromisoformat(days[-1]), date.fromisoformat(days[0])
        if "day_picker" in st.session_state and st.session_state["day_picker"] is not None:
            if not (min_day <= st.session_state["day_picker"] <= max_day):
                st.session_state["day_picker"] = max_day
        current = st.session_state.get("day")
        default_day = date.fromisoformat(current) if current in days else max_day
        picked = st.date_input(
            "Phiên giao dịch",
            value=default_day,
            min_value=min_day,
            max_value=max_day,
            format="DD/MM/YYYY",
            key="day_picker",
            help="Áp dụng cho Tổng quan, Cảnh báo, Theo mã, Thị trường. Chọn cuối tuần/ngày lễ sẽ tự lùi về phiên gần nhất.",
        )
        resolved = common.resolve_trading_day(picked, days)
        st.session_state["day"] = resolved
        if picked is not None and picked.isoformat() != resolved:
            st.caption(f":material/event_busy: {date_short(picked)} không có giao dịch → xem **{date_label(resolved)}**.")
        if pending:
            st.caption(f":material/hourglass_top: Phiên {', '.join(date_short(d) for d in sorted(pending))}: SSI chưa "
                       "công bố số khối ngoại cuối ngày, hệ thống tự tải lại mỗi giờ (tới 23:00).")
        elif resolved != days[0]:
            st.caption(f"Đang xem {date_label(resolved)}. Mới nhất: {date_short(days[0])}.")
        session_pulse(resolved)
        system_status(days[0])
        with st.expander("Hướng dẫn nhanh", icon=":material/help:"):
            st.markdown(
                "1. **Tổng quan**: khối ngoại mua hay bán, mã và ngành nào nổi bật.\n"
                "2. Bấm vào một mã trong bảng để mở **Theo mã**.\n"
                "3. **Cảnh báo**: phiên có dòng tiền bất thường, kèm lý do.\n"
                "4. **Trong phiên** (tuỳ chọn): diễn biến từng phút, chỉ có ở ngày máy bật trong giờ giao dịch.\n\n"
                "Xanh lam = mua ròng, đỏ = bán ròng. Di chuột vào biểu tượng ? để xem giải thích.")
        sidebar_legend()


def session_pulse(day: str) -> None:
    """Thẻ tóm tắt nhanh dòng tiền VN30 của phiên đang chọn (tận dụng cache /flow/summary)."""
    try:
        s = common.fetch("/flow/summary", date=day)
    except ApiError:
        return
    tone = common.flow_tone(s["total_net_val"])
    val_color = theme.TONE_COLOR[tone]
    total = s["symbols"] or 1
    b_pct = round(s["net_buy_count"] / total * 100)
    s_pct = round(s["net_sell_count"] / total * 100)
    f_pct = max(0, 100 - b_pct - s_pct)
    buy_sec = s.get("top_buy_sector")
    sell_sec = s.get("top_sell_sector")
    sec_lines = []
    if buy_sec:
        sec_lines.append(f"<span><strong style='color:#1D4ED8'>↗</strong> {html.escape(buy_sec['sector'])} "
                         f"<span style='white-space:nowrap'>({html.escape(vnd(buy_sec['net_val']))})</span></span>")
    if sell_sec:  # số đồng đầy đủ không được ngắt dòng giữa số và "đ"
        sec_lines.append(f"<span><strong style='color:#DC2626'>↘</strong> {html.escape(sell_sec['sector'])} "
                         f"<span style='white-space:nowrap'>({html.escape(vnd(sell_sec['net_val']))})</span></span>")
    sec_html = f"<div class='ffr-side-sectors'>{''.join(sec_lines)}</div>" if sec_lines else ""
    st.html(
        f"<div class='ffr-side-card tone-{tone}'>"
        f"<div class='ffr-side-kicker'><span>Nhịp phiên VN30</span><span>{date_short(day)}</span></div>"
        f"<div class='ffr-side-val' style='color:{val_color}'>{html.escape(vnd(s['total_net_val']))}</div>"
        f"<div class='ffr-side-bar'>"
        f"<div class='ffr-balance-buy' style='width:{b_pct}%'></div>"
        f"<div class='ffr-balance-flat' style='width:{f_pct}%'></div>"
        f"<div class='ffr-balance-sell' style='width:{s_pct}%'></div></div>"
        f"<div class='ffr-side-meta'>"
        f"<span style='color:#1D4ED8'>{s['net_buy_count']} mua</span>"
        f"<span style='color:#DC2626'>{s['net_sell_count']} bán</span></div>"
        f"{sec_html}</div>"
    )


@st.cache_data(ttl=30, show_spinner=False)
def health() -> dict:
    return common.api().get("/health")


def system_status(latest_day: str) -> None:
    try:
        h = health()
    except ApiError:
        st.html(
            "<div class='ffr-side-status'>"
            "<div class='ffr-side-kicker'><span>Trạng thái hệ thống</span></div>"
            "<div class='ffr-side-row'><span><span class='ffr-dot-err'></span>Backend</span>"
            "<strong style='color:#DC2626'>Mất kết nối</strong></div></div>"
        )
        return
    if not h["ws_connected"]:
        ws_dot, ws_txt = "ffr-dot-off", "Tắt (tuỳ chọn)"
    elif h.get("room_stale"):
        ws_dot, ws_txt = "ffr-dot-warn", "Không nhận tin"
    else:
        ws_dot, ws_txt = "ffr-dot-ok", "Đang chạy"
    db_dot, db_txt = ("ffr-dot-ok", "Sẵn sàng") if h["db_ok"] else ("ffr-dot-err", "Lỗi DB")
    ssi_dot, ssi_txt = ("ffr-dot-ok", "Hợp lệ") if h.get("ssi_token_ok") else ("ffr-dot-warn", "Chưa có")
    extra = ""
    if h.get("daily_stale") and h.get("expected_daily_date"):
        extra = (f"<div class='ffr-side-row'><span><span class='ffr-dot-warn'></span>Chờ cuối ngày</span>"
                 f"<strong>{date_short(h['expected_daily_date'])}</strong></div>")
    st.html(
        "<div class='ffr-side-status'>"
        "<div class='ffr-side-kicker' style='margin-bottom:0.35rem'><span>Trạng thái hệ thống</span></div>"
        f"<div class='ffr-side-row'><span>Dữ liệu mới nhất</span><strong>{date_short(latest_day)}</strong></div>"
        f"<div class='ffr-side-row'><span><span class='{ws_dot}'></span>Bộ ghi phiên</span><strong>{ws_txt}</strong></div>"
        f"<div class='ffr-side-row'><span><span class='{db_dot}'></span>Cơ sở dữ liệu</span><strong>{db_txt}</strong></div>"
        f"<div class='ffr-side-row'><span><span class='{ssi_dot}'></span>SSI API v3</span><strong>{ssi_txt}</strong></div>"
        f"{extra}</div>"
    )


def sidebar_legend() -> None:
    st.html(
        "<div class='ffr-side-legend'>"
        "<div class='ffr-side-kicker'><span>Quy ước & phạm vi</span></div>"
        "<div class='ffr-legend-pills'>"
        "<span class='ffr-legend-item'><span style='width:9px;height:9px;border-radius:99px;background:#1D4ED8;display:inline-block'></span>Mua ròng</span>"
        "<span class='ffr-legend-item'><span style='width:9px;height:9px;border-radius:99px;background:#DC2626;display:inline-block'></span>Bán ròng</span>"
        "<span class='ffr-legend-item'><span style='width:9px;height:9px;border-radius:99px;background:#94A3B8;display:inline-block'></span>Cân bằng</span>"
        "</div>"
        "<div>Rổ 30 cổ phiếu VN30 (HOSE) · Đơn vị: đồng · Giờ Việt Nam (UTC+7).</div>"
        "<div class='ffr-legend-foot'>Công cụ phân tích dữ liệu thị trường — không phải khuyến nghị đầu tư.</div>"
        "</div>"
    )


sidebar()
st.navigation(list(PAGES.values()), position="top").run()
