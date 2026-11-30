"""Lời giải thích con số dùng chung cho dashboard và PDF."""
from datetime import date

from src.core import explain


def test_history_context_explains_mostly_negative_numbers():
    text = explain.history_context(date(2024, 1, 2), date(2026, 11, 18), 716, 506, 210, -265_435_000_000_000)
    assert text.startswith("Từ 02/01/2024 đến 18/11/2026, khối ngoại bán ròng 506/716 phiên (71%) trên rổ VN30")
    assert "tổng ròng −265.435.000.000.000 đ" in text
    assert "số âm (màu đỏ) xuất hiện nhiều là xu hướng chung" in text and "không phải lỗi dữ liệu" in text


def test_history_context_when_buying_dominates_or_balanced():
    buy = explain.history_context(date(2026, 1, 2), date(2026, 3, 2), 40, 10, 30, 5_000_000_000)
    assert "mua ròng 30/40 phiên (75%)" in buy and "Số dương (màu xanh) chiếm đa số" in buy and "lỗi" not in buy
    even = explain.history_context(date(2026, 1, 2), date(2026, 1, 5), 2, 1, 1, 0)
    assert "ngang nhau (2 phiên)" in even
    assert explain.history_context(date(2026, 1, 2), date(2026, 1, 2), 0, 0, 0, 0) == ""


def test_reading_guide_covers_sign_and_unit():
    guide = dict(explain.READING_GUIDE)
    assert {"Đơn vị", "Ròng", "Cường độ", "Chuỗi", "Room đã dùng", "Thoả thuận"} <= set(guide)
    assert "âm (−, màu đỏ) là bán ròng" in guide["Ròng"] and "đồng" in guide["Đơn vị"]
