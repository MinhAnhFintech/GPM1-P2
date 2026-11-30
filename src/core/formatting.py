"""Định dạng số và ngày kiểu Việt Nam: dấu phẩy thập phân, dấu chấm phân nhóm, tiền ghi đủ số đồng, dd/mm/yyyy.

Hàm thuần, dùng chung cho dashboard (src/app/formatting.py export lại) và báo cáo PDF (src/modules/report).
"""
from datetime import date, datetime

MINUS = "−"
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")


def as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def date_label(value) -> str:
    """'2026-11-06' → 'Thứ Sáu, 06/11/2026'."""
    d = as_date(value)
    return f"{WEEKDAYS[d.weekday()]}, {d:%d/%m/%Y}"


def date_short(value) -> str:
    return f"{as_date(value):%d/%m/%Y}"


def vn_number(value: float | None, decimals: int = 1, signed: bool = False) -> str:
    if value is None:
        return "–"
    text = f"{abs(value):,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if value < 0:
        return MINUS + text
    return ("+" + text) if signed and value > 0 else text


def vnd(value: int | float | None, signed: bool = True) -> str:
    """Đồng → số đầy đủ, dấu chấm phân nhóm: −990.170.838.450 đ (đúng số SSI trả, không làm tròn sang tỷ)."""
    return "–" if value is None else f"{vn_number(round(value), 0, signed)} đ"


def pct(value: float | None, decimals: int = 2, signed: bool = True) -> str:
    return "–" if value is None else f"{vn_number(value, decimals, signed)}%"


def streak(value: int | None) -> str:
    if not value:
        return "–"
    return f"Mua {value} phiên" if value > 0 else f"Bán {-value} phiên"
