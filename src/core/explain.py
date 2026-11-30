"""Lời giải thích con số, dùng chung cho dashboard và báo cáo PDF (một nguồn, hai nơi hiển thị giống nhau).

Hàm thuần: nhận số, trả câu tiếng Việt. Không gọi API, không phụ thuộc Streamlit / fpdf.
"""
from src.core.formatting import date_short, vnd

# Thuật ngữ → cách đọc. Thứ tự = thứ tự hiển thị.
READING_GUIDE: list[tuple[str, str]] = [
    ("Đơn vị", "Tiền ghi đủ số đồng (đ) đúng như SSI công bố, dấu chấm phân cách hàng nghìn."),
    ("Ròng", "Giá trị mua − giá trị bán của khối ngoại. Dương (+, màu xanh) là mua ròng; "
             "âm (−, màu đỏ) là bán ròng, tức nhà đầu tư nước ngoài bán ra nhiều hơn mua vào."),
    ("Cường độ", "Ròng chia tổng giá trị giao dịch của mã (khớp lệnh + thoả thuận). Ví dụ −28% nghĩa là phần bán "
                 "ròng của khối ngoại bằng 28% tổng giao dịch mã đó trong phiên."),
    ("Chuỗi", "Số phiên liên tiếp khối ngoại mua ròng (hoặc bán ròng) mã đó, tính đến phiên đang xem."),
    ("Room đã dùng", "Phần trăm giới hạn sở hữu nước ngoài đã dùng. Gần 100% thì khối ngoại gần như không mua thêm "
                     "được, nên mã đó thường chỉ thấy bán ra."),
    ("Thoả thuận", "Số khối ngoại của SSI gồm cả giao dịch thoả thuận (không qua khớp lệnh), nên có thể khác nguồn "
                   "chỉ tính khớp lệnh như CafeF."),
]


def history_context(start, end, sessions: int, net_sell_sessions: int, net_buy_sessions: int,
                    total_net_val: int) -> str:
    """Một câu bối cảnh dài hạn: phiên mua/bán ròng chiếm bao nhiêu, để người xem không tưởng số âm là lỗi."""
    if sessions <= 0:
        return ""
    span = f"Từ {date_short(start)} đến {date_short(end)}"
    sell_pct = round(net_sell_sessions / sessions * 100)
    buy_pct = round(net_buy_sessions / sessions * 100)
    total = f"tổng ròng {vnd(total_net_val)}"
    if net_sell_sessions > net_buy_sessions:
        return (f"{span}, khối ngoại bán ròng {net_sell_sessions}/{sessions} phiên ({sell_pct}%) trên rổ VN30, "
                f"{total}. Vì vậy số âm (màu đỏ) xuất hiện nhiều là xu hướng chung của giai đoạn này "
                f"(khối ngoại rút vốn kéo dài), không phải lỗi dữ liệu.")
    if net_buy_sessions > net_sell_sessions:
        return (f"{span}, khối ngoại mua ròng {net_buy_sessions}/{sessions} phiên ({buy_pct}%) trên rổ VN30, "
                f"{total}. Số dương (màu xanh) chiếm đa số là xu hướng chung của giai đoạn này.")
    return f"{span}, số phiên mua ròng và bán ròng của khối ngoại trên rổ VN30 ngang nhau ({sessions} phiên), {total}."
