"""Hệ thống giao diện sáng cao cấp (Editorial Swiss Financial) cho Foreign Flow Radar.

Quy tắc an toàn với Streamlit:
- CHỈ đặt font-family trên các lớp .ffr-* tự dựng; KHÔNG đụng [class*="st-"] hay span Material Symbols.
- KHÔNG ép padding-top của .block-container nhỏ hơn thanh điều hướng trên cùng.
- KHÔNG dùng inline <svg> trong st.html() vì bộ lọc DOMPurify của Streamlit cắt bỏ thẻ <svg>.
"""
from pathlib import Path

import streamlit as st

TONE_COLOR = {
    "buy": "#1D4ED8",
    "sell": "#B91C1C",
    "neutral": "#0B1220",
}

TONE_BORDER = {
    "buy": "#1D4ED8",
    "sell": "#DC2626",
    "neutral": "#4338CA",
}

TONE_PILL = {
    "buy": ("#DBEAFE", "#1E40AF", "#93C5FD"),
    "sell": ("#FEE2E2", "#B91C1C", "#FCA5A5"),
    "neutral": ("#E0E7FF", "#3730A3", "#C7D2FE"),
}

# Ký hiệu hình học thuần văn bản (an toàn với DOMPurify của st.html, không emoji, không phụ thuộc SVG).
KPI_ICONS = {
    "up": "↗",
    "down": "↘",
    "pulse": "⇄",
    "layers": "▤",
    "clock": "◷",
    "lock": "◈",
}

# Hoạ tiết vòng sóng radar thuần CSS (không dùng <svg> để không bị DOMPurify xoá).
HERO_WATERMARK_SVG = "<div class='ffr-hero-wm' aria-hidden='true'></div>"

_CSS_PATH = Path(__file__).with_name("theme.css")


def inject() -> None:
    """Chèn stylesheet sáng từ theme.css (không đụng icon hay padding thanh điều hướng)."""
    st.html(f"<style>{_CSS_PATH.read_text(encoding='utf-8')}</style>")
