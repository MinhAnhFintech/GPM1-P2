"""Dựng PDF báo cáo cuối ngày bằng fpdf2 (thuần Python, không cần trình duyệt như plotly + kaleido).

Phong cách tối giản, dễ đọc và dễ in: nền trắng, khung mảnh màu xám slate, tiêu đề bảng xám rất nhạt;
chỉ dùng xanh lam / đỏ trầm cho con số mua / bán ròng và mức cảnh báo để giữ tập trung vào số liệu.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fpdf import FPDF, XPos, YPos
from fpdf.fonts import FontFace

from src.core import explain
from src.core.config import ROOT
from src.core.formatting import date_label, date_short, pct, streak, vnd, vn_number

if TYPE_CHECKING:
    from src.modules.report.service import DailyReport

logging.getLogger("fontTools").setLevel(logging.WARNING)

FONT_DIR = ROOT / "assets" / "fonts"
FAMILY = "DejaVu"

# Bảng màu tối giản: 95% trung tính (trắng / xám slate), chỉ tô màu trầm cho dữ liệu mua/bán.
INK, SLATE, MUTED = (15, 23, 42), (51, 65, 85), (100, 116, 139)
WHITE = (255, 255, 255)
BORDER, HEAD_FILL, ZEBRA, SURFACE = (203, 213, 225), (241, 245, 249), (250, 251, 252), (248, 250, 252)
BUY, SELL, WARN = (30, 86, 160), (184, 50, 50), (154, 91, 19)

LEVEL_LABEL = {"high": "Cao", "medium": "Trung bình", "low": "Thấp"}
SOURCE_LABEL = {"zscore": "Thống kê (z-score)", "rule": "Luật", "iforest": "Học máy"}
DISCLAIMER = "Cảnh báo là tín hiệu để xem xét thêm, không phải khuyến nghị mua bán. Nguồn dữ liệu: SSI."


class _Pdf(FPDF):
    def __init__(self, footer: str):
        super().__init__(orientation="P", unit="mm", format="A4")
        self._footer = footer
        self.add_font(FAMILY, "", str(FONT_DIR / "DejaVuSans.ttf"))
        self.add_font(FAMILY, "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(13, 13, 13)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_draw_color(*BORDER)
        self.set_line_width(0.22)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.5)
        self.set_font(FAMILY, size=7.5)
        self.set_text_color(*MUTED)
        self.cell(0, 5, f"{self._footer} · Trang {self.page_no()}/{{nb}}", align="C")


def render(report: DailyReport) -> bytes:
    pdf = _Pdf(f"Foreign Flow Radar · Báo cáo khối ngoại VN30 phiên {date_short(report.day)}")
    pdf.set_title(f"Báo cáo khối ngoại VN30 {date_short(report.day)}")
    pdf.set_author("Foreign Flow Radar")
    pdf.add_page()

    _title(pdf, report)
    _overview(pdf, report)
    _ranking(pdf, "Top 5 mã được mua ròng nhiều nhất", report.top_buy)
    _ranking(pdf, "Top 5 mã bị bán ròng nhiều nhất", report.top_sell)
    _alerts(pdf, report)
    _anomalies(pdf, report)
    _quality(pdf, report)
    _reading_guide(pdf, report)
    _boxed_text(pdf, DISCLAIMER, fill=SURFACE, text_color=MUTED, size=7.8, line_h=4.5, pad=(1.8, 2.8))
    return bytes(pdf.output())


def _title(pdf: _Pdf, r: DailyReport) -> None:
    x, y, w, h = pdf.l_margin, pdf.get_y(), pdf.epw, 25
    pdf.set_fill_color(*SURFACE)
    pdf.set_draw_color(*BORDER)
    pdf.set_line_width(0.3)
    pdf.rect(x, y, w, h, style="FD", round_corners=True, corner_radius=2.0)
    pdf.set_fill_color(*SLATE)
    pdf.rect(x, y, 1.6, h, style="F")

    rows = [
        ("B", 7.2, MUTED, 3.8, "FOREIGN FLOW RADAR  ·  RỔ VN30 (HOSE)  ·  SSI API V3"),
        ("B", 15.0, INK, 7.6, "Báo cáo khối ngoại VN30"),
        ("B", 9.8, SLATE, 5.2, f"Phiên {date_label(r.day)}"),
        ("", 7.6, MUTED, 4.4, f"Tạo lúc {r.generated_at:%H:%M %d/%m/%Y} (giờ Việt Nam) · Foreign Flow Radar · nguồn SSI"),
    ]
    pdf.set_xy(x + 5.5, y + 2.4)
    for style, size, color, lh, text in rows:
        pdf.set_x(x + 5.5)
        pdf.set_font(FAMILY, style, size)
        pdf.set_text_color(*color)
        pdf.cell(0, lh, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)
    pdf.set_y(y + h + 3.5)


def _overview(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, "Tổng quan phiên")
    _kpi_cards(pdf, r)
    _balance_bar(pdf, r.net_buy_count, r.net_sell_count, r.symbols_with_data)

    pdf.set_draw_color(*BORDER)
    pdf.set_fill_color(*ZEBRA)
    pdf.set_line_width(0.22)
    pdf.set_font(FAMILY, "", 8.5)
    with pdf.table(col_widths=(1.9, 1.6, 1.9, 1.6), text_align=("LEFT", "RIGHT", "LEFT", "RIGHT"),
                   line_height=5.4, width=pdf.epw, borders_layout="ALL", padding=(1.6, 2.4),
                   first_row_as_headings=False, cell_fill_color=ZEBRA, cell_fill_mode="ROWS") as t:
        for left_lbl, left_val, left_st, right_lbl, right_val, right_st in (
            ("Khối ngoại mua", vnd(r.total_buy, signed=False), FontFace(emphasis="BOLD", color=INK),
             "Số mã mua ròng / bán ròng", f"{r.net_buy_count} / {r.net_sell_count}", FontFace(emphasis="BOLD")),
            ("Khối ngoại bán", vnd(r.total_sell, signed=False), FontFace(emphasis="BOLD", color=INK),
             "Mã có số liệu", f"{r.symbols_with_data} / {r.symbols_expected}", FontFace(emphasis="BOLD")),
            ("Khối ngoại ròng (mua − bán)", vnd(r.total_net), _sign_style(r.total_net),
             "Thoả thuận cả rổ (mọi nhà đầu tư)", vnd(r.total_deal, signed=False), None),
        ):
            row = t.row()
            row.cell(left_lbl, style=FontFace(emphasis="BOLD") if "ròng (" in left_lbl else None)
            row.cell(left_val, style=left_st)
            row.cell(right_lbl)
            row.cell(right_val, style=right_st)
    pdf.ln(1.5)
    _note(pdf, "Ròng = mua − bán: số dương (xanh) là mua ròng, số âm (đỏ) là bán ròng. Đơn vị: đồng. "
               "Số khối ngoại của SSI gồm cả giao dịch thoả thuận. Tổng mua/bán tính trên các mã có đủ số liệu.")
    if r.history:
        h = r.history
        pdf.ln(1.2)
        _boxed_text(pdf, "Bối cảnh: " + explain.history_context(h.start, h.end, h.sessions, h.net_sell_sessions,
                                                                h.net_buy_sessions, h.total_net_val),
                    fill=SURFACE, text_color=SLATE, size=8.0, line_h=4.6, pad=(1.8, 2.8))


def _kpi_cards(pdf: _Pdf, r: DailyReport) -> None:
    gap, card_h = 3.0, 18.5
    card_w = (pdf.epw - 3 * gap) / 4
    y = pdf.get_y()
    net_color = BUY if (r.total_net or 0) > 0 else SELL if (r.total_net or 0) < 0 else INK
    cards = [
        ("Khối ngoại ròng", vnd(r.total_net), "Mua ròng" if (r.total_net or 0) > 0 else "Bán ròng", net_color),
        ("Giá trị mua", vnd(r.total_buy, signed=False), "Tổng mua VN30", INK),
        ("Giá trị bán", vnd(r.total_sell, signed=False), "Tổng bán VN30", INK),
        ("Số mã mua / bán", f"{r.net_buy_count} / {r.net_sell_count}",
         f"Có số liệu: {r.symbols_with_data}/{r.symbols_expected}", INK),
    ]
    for i, (label, val, sub, val_color) in enumerate(cards):
        cx = pdf.l_margin + i * (card_w + gap)
        pdf.set_fill_color(*WHITE)
        pdf.set_draw_color(*BORDER)
        pdf.set_line_width(0.25)
        pdf.rect(cx, y, card_w, card_h, style="FD", round_corners=True, corner_radius=1.8)
        pdf.set_fill_color(*SLATE)
        pdf.rect(cx, y, card_w, 0.9, style="F")
        for dy, st, sz, col, lh, txt in (
            (2.2, "B", 7.2, MUTED, 3.6, label),
            (6.8, "B", 11.2, val_color, 5.4, val),
            (13.0, "", 7.0, MUTED, 3.8, sub),
        ):
            pdf.set_xy(cx + 2.6, y + dy)
            pdf.set_font(FAMILY, st, sz)
            while sz > 7.0 and pdf.get_string_width(txt) > card_w - 5.2:  # số đồng đầy đủ dài: thu chữ cho vừa thẻ
                sz -= 0.4
                pdf.set_font(FAMILY, st, sz)
            pdf.set_text_color(*col)
            pdf.cell(card_w - 5.2, lh, txt)
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)
    pdf.set_y(y + card_h + 2.8)


def _balance_bar(pdf: _Pdf, buy_cnt: int, sell_cnt: int, total: int) -> None:
    if total <= 0:
        return
    flat = max(0, total - buy_cnt - sell_cnt)
    b_pct, s_pct = round(buy_cnt / total * 100), round(sell_cnt / total * 100)
    pdf.set_font(FAMILY, "", 7.5)
    pdf.set_text_color(*SLATE)
    pdf.cell(pdf.epw / 2, 4, f"Mua ròng: {buy_cnt} mã ({b_pct}%)", align="L")
    pdf.cell(pdf.epw / 2, 4, f"Bán ròng: {sell_cnt} mã ({s_pct}%)", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    bar_y, bar_h = pdf.get_y() + 0.4, 2.4
    pdf.set_fill_color(*HEAD_FILL)
    pdf.set_draw_color(*BORDER)
    pdf.set_line_width(0.18)
    pdf.rect(pdf.l_margin, bar_y, pdf.epw, bar_h, style="FD")
    x = pdf.l_margin
    for cnt, color in ((buy_cnt, BUY), (flat, BORDER), (sell_cnt, SELL)):
        seg_w = pdf.epw * (cnt / total)
        if seg_w > 0:
            pdf.set_fill_color(*color)
            pdf.rect(x, bar_y, seg_w, bar_h, style="F")
            x += seg_w
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)
    pdf.set_y(bar_y + bar_h + 2.8)


def _ranking(pdf: _Pdf, title: str, rows: list) -> None:
    _heading(pdf, title)
    if not rows:
        _note(pdf, "Không có mã nào.")
        return
    with _table(pdf, (0.6, 1.9, 1.9, 1.0, 1.2, 1.1), ("LEFT", "LEFT", "RIGHT", "RIGHT", "LEFT", "RIGHT")) as t:
        t.row(["Mã", "Ngành", "Ròng", "Cường độ", "Chuỗi", "Room đã dùng"])
        for x in rows:
            row = t.row()
            row.cell(x.symbol, style=FontFace(emphasis="BOLD", color=INK))
            row.cell(x.sector or "–")
            row.cell(vnd(x.net_val), style=_sign_style(x.net_val))
            row.cell(pct(x.net_intensity))
            row.cell(streak(x.streak))
            row.cell(pct(x.room_used_pct, signed=False))


def _alerts(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, f"Cảnh báo trong phiên ({len(r.alerts)})")
    if not r.alerts:
        _note(pdf, "Không có cảnh báo.")
        return
    lv_style = {
        "high": FontFace(emphasis="BOLD", color=SELL),
        "medium": FontFace(emphasis="BOLD", color=WARN),
        "low": FontFace(color=MUTED),
    }
    with _table(pdf, (0.65, 1.2, 1.0, 1.45, 3.9), ("LEFT", "CENTER", "LEFT", "LEFT", "LEFT")) as t:
        t.row(["Mã", "Mức", "Chiều", "Nguồn", "Lý do"])
        for a in r.alerts:
            reasons = " · ".join(x.text for x in a.reasons) or "–"
            if a.pt_dominated:
                reasons += " · Thoả thuận chiếm ≥ 50% giá trị giao dịch"
            row = t.row()
            row.cell(a.symbol, style=FontFace(emphasis="BOLD", color=INK))
            row.cell(LEVEL_LABEL.get(a.level, a.level), style=lv_style.get(a.level))
            row.cell("Mua ròng" if a.direction == "buy" else "Bán ròng",
                     style=FontFace(color=BUY if a.direction == "buy" else SELL, emphasis="BOLD"))
            row.cell(SOURCE_LABEL.get(a.source, a.source))
            row.cell(reasons)


def _anomalies(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, "Bất thường theo mô hình học máy (Isolation Forest)")
    if r.anomalies is None:
        _note(pdf, f"Không có phần này: {r.anomaly_note or 'chưa có mô hình.'}")
        return
    if not r.anomalies:
        _note(pdf, "Không có mã nào vượt ngưỡng bất thường của mô hình.")
        return
    with _table(pdf, (0.75, 0.85, 5.4), ("LEFT", "RIGHT", "LEFT")) as t:
        t.row(["Mã", "Điểm", "Đặc trưng lệch nhiều nhất (độ lệch chuẩn so với dữ liệu huấn luyện)"])
        for a in r.anomalies:
            feats = "; ".join(f"{f.label} {vn_number(f.z, 1, signed=True)}" for f in a.top_features) or "–"
            row = t.row()
            row.cell(a.symbol, style=FontFace(emphasis="BOLD", color=INK))
            row.cell(vn_number(a.score, 3), style=FontFace(emphasis="BOLD", color=SLATE))
            row.cell(feats)


def _quality(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, "Chất lượng dữ liệu")
    missing = ", ".join(r.missing_daily) if r.missing_daily else "không có"
    lines = [f"Số liệu cuối ngày (SSI securitiesSummary): {r.symbols_with_data}/{r.symbols_expected} mã. "
             f"Mã thiếu số liệu khối ngoại: {missing}."]
    q = r.intraday
    if q is None:
        lines.append("Bản tin trong phiên: không đọc được.")
    elif not q.get("messages"):
        lines.append("Bản tin trong phiên: không có (bộ ghi không chạy trong giờ giao dịch hoặc ngày nghỉ). "
                     "Số cuối ngày ở trên không bị ảnh hưởng.")
    else:
        miss = ", ".join(q["missing"]) if q["missing"] else "không có"
        lines.append(f"Bản tin trong phiên: {q['messages']} bản tin, {q['symbols_received']}/{q['symbols_expected']} "
                     f"mã, mã thiếu: {miss}; mất kết nối {len(q['disconnects'])} lần.")
        diffs = [abs(e["net_diff_pct"]) for e in q.get("end_of_day", []) if e.get("net_diff_pct") is not None]
        if diffs:
            lines.append(f"Đối chiếu bản tin cuối phiên với số tổng kết của SSI: {len(diffs)} mã, lệch ròng lớn nhất "
                         f"{pct(max(diffs), signed=False)}.")
    _boxed_text(pdf, "\n".join(f"• {line}" for line in lines), fill=WHITE, text_color=INK, size=8.5, line_h=5.0,
                pad=(2.2, 3.0))
    pdf.ln(3.5)


def _reading_guide(pdf: _Pdf, r: DailyReport) -> None:
    """Cách đọc số liệu (cùng nội dung với mục "Cách đọc các con số" trên dashboard) + bảng theo năm."""
    _heading(pdf, "Cách đọc số liệu")
    with _table(pdf, (1.1, 5.9), ("LEFT", "LEFT")) as t:
        t.row(["Thuật ngữ", "Cách đọc"])   # _table coi dòng đầu là tiêu đề
        for term, text in explain.READING_GUIDE:
            row = t.row()
            row.cell(term, style=FontFace(emphasis="BOLD", color=INK))
            row.cell(text)
    if r.history and r.history.years:
        pdf.ln(2.5)
        pdf.set_font(FAMILY, "B", 8.6)
        pdf.cell(0, 5, "Khối ngoại trên rổ VN30 theo từng năm (tới phiên của báo cáo)",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        with _table(pdf, (0.8, 1.0, 1.6, 1.6, 2.4), ("LEFT", "RIGHT", "RIGHT", "RIGHT", "RIGHT")) as t:
            t.row(["Năm", "Số phiên", "Phiên bán ròng", "Phiên mua ròng", "Tổng ròng"])
            for y in r.history.years:
                row = t.row()
                row.cell(str(y.year), style=FontFace(emphasis="BOLD", color=INK))
                row.cell(str(y.sessions))
                row.cell(f"{y.net_sell_sessions} ({round(y.net_sell_sessions / y.sessions * 100)}%)")
                row.cell(f"{y.net_buy_sessions} ({round(y.net_buy_sessions / y.sessions * 100)}%)")
                row.cell(vnd(y.total_net_val), style=_sign_style(y.total_net_val))
    pdf.ln(3.5)


def _boxed_text(pdf: _Pdf, text: str, fill: tuple, text_color: tuple, size: float, line_h: float, pad: tuple) -> None:
    pdf.set_draw_color(*BORDER)
    pdf.set_fill_color(*fill)
    pdf.set_line_width(0.22)
    pdf.set_font(FAMILY, "", size)
    pdf.set_text_color(*text_color)
    with pdf.table(col_widths=(1,), text_align=("LEFT",), line_height=line_h, width=pdf.epw,
                   borders_layout="ALL", padding=pad, first_row_as_headings=False,
                   cell_fill_color=fill, cell_fill_mode="ALL") as t:
        t.row([text])
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)


def _heading(pdf: _Pdf, text: str) -> None:
    pdf.ln(3.8)
    if pdf.get_y() > pdf.h - pdf.b_margin - 36:  # tránh tiêu đề bị rớt lẻ ở cuối trang
        pdf.add_page()
    y = pdf.get_y()
    pdf.set_fill_color(*SLATE)
    pdf.rect(pdf.l_margin, y + 0.9, 1.4, 5.0, style="F")
    pdf.set_fill_color(*WHITE)
    pdf.set_x(pdf.l_margin + 3.2)
    pdf.set_font(FAMILY, "B", 10.8)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6.6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_draw_color(*BORDER)
    pdf.set_line_width(0.2)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2.0)
    pdf.set_font(FAMILY, "", 8.5)


def _note(pdf: _Pdf, text: str) -> None:
    pdf.set_font(FAMILY, "", 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 4.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*INK)
    pdf.set_font(FAMILY, "", 8.5)


def _table(pdf: _Pdf, widths: tuple, align: tuple):
    pdf.set_draw_color(*BORDER)
    pdf.set_fill_color(*ZEBRA)  # fpdf2 dùng fill_color hiện tại cho cell_fill_mode="ROWS"
    pdf.set_line_width(0.22)
    pdf.set_font(FAMILY, "", 8.4)
    return pdf.table(
        col_widths=widths, text_align=align, line_height=5.2, width=pdf.epw,
        borders_layout="ALL", padding=(1.6, 2.3), cell_fill_color=ZEBRA, cell_fill_mode="ROWS",
        headings_style=FontFace(emphasis="BOLD", color=INK, fill_color=HEAD_FILL),
    )


def _sign_style(value: int | None) -> FontFace | None:
    return FontFace(color=BUY if value > 0 else SELL, emphasis="BOLD") if value else None
