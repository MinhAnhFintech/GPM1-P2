"""Dựng PDF báo cáo cuối ngày bằng fpdf2 (thuần Python, không cần trình duyệt như plotly + kaleido).

- Font: DejaVu Sans nhúng trong repo (assets/fonts, giấy phép Bitstream Vera / public domain) và được COPY vào image,
  để tiếng Việt có dấu hiển thị đúng ở mọi nơi; font chuẩn Helvetica của PDF không có ký tự tiếng Việt.
- Số và ngày định dạng bằng src.core.formatting (chung với dashboard). Ô thiếu dữ liệu in "–".
- Không có biểu đồ: báo cáo là bảng số để in/lưu trữ; biểu đồ tương tác xem trên dashboard.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fpdf import FPDF, XPos, YPos
from fpdf.fonts import FontFace

from src.core.config import ROOT
from src.core.formatting import date_label, date_short, pct, streak, ty, vn_number

if TYPE_CHECKING:
    from src.modules.report.service import DailyReport

logging.getLogger("fontTools").setLevel(logging.WARNING)  # fpdf2 cắt font bằng fontTools, log INFO mỗi lần rất dài

FONT_DIR = ROOT / "assets" / "fonts"
FAMILY = "DejaVu"

INK, MUTED = (11, 11, 11), (110, 108, 102)
BUY, SELL = (42, 120, 214), (227, 73, 72)
HEAD_FILL = (240, 239, 236)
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
        self.set_margins(14, 14, 14)

    def footer(self) -> None:
        self.set_y(-12)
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
    _ranking(pdf, "Top 5 mã được mua ròng nhiều nhất", report.top_buy, report)
    _ranking(pdf, "Top 5 mã bị bán ròng nhiều nhất", report.top_sell, report)
    _alerts(pdf, report)
    _anomalies(pdf, report)
    _quality(pdf, report)

    pdf.ln(3)
    _note(pdf, DISCLAIMER)
    return bytes(pdf.output())


# ---------------------------------------------------------------------- các phần
def _title(pdf: _Pdf, r: DailyReport) -> None:
    pdf.set_text_color(*INK)
    pdf.set_font(FAMILY, "B", 16)
    pdf.cell(0, 9, "Báo cáo khối ngoại VN30", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(FAMILY, "", 11)
    pdf.cell(0, 6, f"Phiên {date_label(r.day)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(FAMILY, "", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, f"Tạo lúc {r.generated_at:%H:%M %d/%m/%Y} (giờ Việt Nam) · Foreign Flow Radar · nguồn SSI",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*INK)
    pdf.ln(2)


def _overview(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, "Tổng quan phiên")
    net_style = _sign_style(r.total_net)
    with pdf.table(col_widths=(1.3, 1), text_align=("LEFT", "RIGHT"), line_height=6, width=110, align="LEFT",
                   borders_layout="HORIZONTAL_LINES", first_row_as_headings=False) as t:
        t.row(["Khối ngoại mua", ty(r.total_buy, signed=False)])
        t.row(["Khối ngoại bán", ty(r.total_sell, signed=False)])
        row = t.row()
        row.cell("Khối ngoại ròng (mua − bán)", style=FontFace(emphasis="BOLD"))
        row.cell(ty(r.total_net), style=net_style)
        t.row(["Số mã mua ròng / bán ròng", f"{r.net_buy_count} / {r.net_sell_count}"])
        t.row(["Mã có số liệu", f"{r.symbols_with_data} / {r.symbols_expected}"])
        t.row(["Thoả thuận cả rổ (mọi nhà đầu tư)", ty(r.total_deal, signed=False)])
    _note(pdf, "Số khối ngoại của SSI gồm cả giao dịch thoả thuận. Tổng mua/bán tính trên các mã có đủ số liệu.")


def _ranking(pdf: _Pdf, title: str, rows: list, r: DailyReport) -> None:
    _heading(pdf, title)
    if not rows:
        _note(pdf, "Không có mã nào.")
        return
    with _table(pdf, (0.7, 2.2, 1.2, 1.1, 1.3, 1.2), ("LEFT", "LEFT", "RIGHT", "RIGHT", "LEFT", "RIGHT")) as t:
        t.row(["Mã", "Ngành", "Ròng", "Cường độ", "Chuỗi", "Room đã dùng"])
        for x in rows:
            row = t.row()
            row.cell(x.symbol, style=FontFace(emphasis="BOLD"))
            row.cell(x.sector or "–")
            row.cell(ty(x.net_val), style=_sign_style(x.net_val))
            row.cell(pct(x.net_intensity))
            row.cell(streak(x.streak))
            row.cell(pct(x.room_used_pct, signed=False))


def _alerts(pdf: _Pdf, r: DailyReport) -> None:
    _heading(pdf, f"Cảnh báo trong phiên ({len(r.alerts)})")
    if not r.alerts:
        _note(pdf, "Không có cảnh báo.")
        return
    with _table(pdf, (0.7, 0.9, 1.0, 1.5, 4.1), ("LEFT", "LEFT", "LEFT", "LEFT", "LEFT")) as t:
        t.row(["Mã", "Mức", "Chiều", "Nguồn", "Lý do"])
        for a in r.alerts:
            reasons = " · ".join(x.text for x in a.reasons) or "–"
            if a.pt_dominated:
                reasons += " · Thoả thuận chiếm ≥ 50% giá trị giao dịch"
            row = t.row()
            row.cell(a.symbol, style=FontFace(emphasis="BOLD"))
            row.cell(LEVEL_LABEL.get(a.level, a.level))
            row.cell("Mua ròng" if a.direction == "buy" else "Bán ròng",
                     style=FontFace(color=BUY if a.direction == "buy" else SELL))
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
    with _table(pdf, (0.7, 0.8, 5.5), ("LEFT", "RIGHT", "LEFT")) as t:
        t.row(["Mã", "Điểm", "Đặc trưng lệch nhiều nhất (độ lệch chuẩn so với dữ liệu huấn luyện)"])
        for a in r.anomalies:
            feats = "; ".join(f"{f.label} {vn_number(f.z, 1, signed=True)}" for f in a.top_features) or "–"
            t.row([a.symbol, vn_number(a.score, 3), feats])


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
    pdf.set_font(FAMILY, "", 9)
    for line in lines:
        pdf.multi_cell(0, 5, f"• {line}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)


# ---------------------------------------------------------------------- tiện ích
def _heading(pdf: _Pdf, text: str) -> None:
    pdf.ln(3)
    pdf.set_font(FAMILY, "B", 11.5)
    pdf.set_text_color(*INK)
    pdf.cell(0, 7, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(FAMILY, "", 9)


def _note(pdf: _Pdf, text: str) -> None:
    pdf.set_font(FAMILY, "", 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 4.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*INK)
    pdf.set_font(FAMILY, "", 9)


def _table(pdf: _Pdf, widths: tuple, align: tuple):
    pdf.set_font(FAMILY, "", 8.5)
    return pdf.table(col_widths=widths, text_align=align, line_height=5, width=pdf.epw,
                     borders_layout="HORIZONTAL_LINES", headings_style=FontFace(emphasis="BOLD", fill_color=HEAD_FILL))


def _sign_style(value: int | None) -> FontFace | None:
    if not value:
        return None
    return FontFace(color=BUY if value > 0 else SELL, emphasis="BOLD")
