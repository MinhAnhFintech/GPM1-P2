"""Câu tóm tắt bằng lời cho người không chuyên. Hàm thuần (test được, không gọi Streamlit)."""
from src.app.formatting import date_label, vnd


def session_summary(summary: dict, high_alerts: int) -> str:
    net = summary["total_net_val"]
    if net > 0:
        verb = f"**mua ròng {vnd(net, signed=False)}**"
    elif net < 0:
        verb = f"**bán ròng {vnd(-net, signed=False)}**"
    else:
        verb = "**mua và bán cân bằng**"
    parts = [f"Phiên {date_label(summary['date'])}, nhà đầu tư nước ngoài {verb} trên rổ VN30: "
             f"{summary['net_buy_count']} mã được mua ròng, {summary['net_sell_count']} mã bị bán ròng."]
    buy, sell = summary.get("top_buy_sector"), summary.get("top_sell_sector")
    if buy:
        parts.append(f"Ngành được mua nhiều nhất là **{buy['sector']}** ({vnd(buy['net_val'])}).")
    if sell:
        parts.append(f"Ngành bị bán nhiều nhất là **{sell['sector']}** ({vnd(sell['net_val'])}).")
    if high_alerts:
        parts.append(f"Có **{high_alerts} cảnh báo mức Cao** cần chú ý (xem trang Cảnh báo).")
    else:
        parts.append("Không có cảnh báo mức Cao.")
    return " ".join(parts)


def symbol_summary(symbol: str, point: dict) -> str:
    """Một câu về mã ở phiên mới nhất."""
    net, streak = point.get("net_val"), point.get("streak") or 0
    if net is None:
        return f"Chưa có số liệu khối ngoại của {symbol} ở phiên này."
    side = "mua ròng" if net > 0 else "bán ròng" if net < 0 else "mua bán cân bằng"
    text = f"Phiên {date_label(point['date'])}, khối ngoại **{side} {vnd(abs(net), signed=False)}** cổ phiếu {symbol}"
    if abs(streak) >= 2:
        text += f", là phiên {'mua' if streak > 0 else 'bán'} ròng thứ **{abs(streak)} liên tiếp**"
    return text + "."
