"""Luật cảnh báo. Hàm thuần trên chuỗi FlowPoint của MỘT mã, chỉ dùng dữ liệu đến phiên t.

- z-score:  z_t = (net_t − mean) / std, mean/std của `window` phiên TRƯỚC t (không gồm t, nên không nhìn trước).
            Cần đủ `window` phiên có dữ liệu và std > 0. |z| ≥ z_threshold → medium, ≥ z_high → high.
- chuỗi:    báo ở MỐC, không báo mỗi ngày: |streak| = streak_min → low; |streak| = 2, 3, 4… × streak_min → medium.
            (Đo trên 1 năm VN30: báo mỗi ngày khi |streak| ≥ 5 cho ~1.600 cảnh báo lặp lại cùng một chuỗi.)
- room:     room đã dùng ≥ room_used_max VÀ còn đang tăng (room_speed_5 > 0) → low; tăng ≥ room_speed_min → medium.
            Mã đã kín room và đứng yên (MWG 100%) là trạng thái, không phải sự kiện, nên không báo.
- gộp:      một cảnh báo / mã / phiên, mức = mức cao nhất trong các lý do; ≥ 2 lý do mà cao nhất là medium → high.
- chiều:    theo dấu của ròng phiên t (buy/sell); luật room luôn là buy (room chỉ đầy khi khối ngoại mua).
- pt_dominated: thoả thuận ≥ pt_share tổng giá trị giao dịch của mã. SSI không tách thoả thuận của khối ngoại nên
            đây là xấp xỉ: cảnh báo có thể do một giao dịch thoả thuận lớn chứ không phải dòng tiền khớp lệnh.
"""
import math
from datetime import date

from pydantic import BaseModel

from src.domain.models import Alert
from src.modules.flow.indicators import FlowPoint

LEVELS = ("low", "medium", "high")


class AlertConfig(BaseModel):
    z_threshold: float = 2.0
    z_high: float = 3.0
    streak_min: int = 5
    room_used_max: float = 95.0     # % room đã dùng
    room_speed_min: float = 1.0     # điểm % sau 5 phiên
    window: int = 20
    pt_share: float = 0.5


def zscore(points: list[FlowPoint], i: int, window: int) -> float | None:
    if i < window or points[i].net_val is None:
        return None
    history = [p.net_val for p in points[i - window:i]]
    if any(v is None for v in history):
        return None
    mean = sum(history) / window
    std = math.sqrt(sum((v - mean) ** 2 for v in history) / (window - 1))
    if std == 0:
        return None
    return (points[i].net_val - mean) / std


def evaluate(points: list[FlowPoint], config: AlertConfig, start: date | None = None) -> list[Alert]:
    """Cảnh báo cho mọi phiên (từ `start` nếu có) của một mã."""
    out = []
    for i, p in enumerate(points):
        if start and p.date < start:
            continue
        reasons = []
        z = zscore(points, i, config.window)
        if z is not None and abs(z) >= config.z_threshold:
            level = "high" if abs(z) >= config.z_high else "medium"
            reasons.append(_reason("zscore", round(z, 2), config.z_threshold, level,
                                   f"Ròng {_vnd(p.net_val)}, z = {_num(z, 2)} so với {config.window} phiên trước"))
        run = abs(p.streak)
        if run >= config.streak_min and run % config.streak_min == 0:
            level = "medium" if run >= 2 * config.streak_min else "low"
            side = "mua" if p.streak > 0 else "bán"
            reasons.append(_reason("streak", p.streak, config.streak_min, level,
                                   f"{side.capitalize()} ròng {run} phiên liên tiếp"))
        rising = p.room_speed_5 is not None and p.room_speed_5 > 0
        if p.room_used_pct is not None and p.room_used_pct >= config.room_used_max and rising:
            fast = p.room_speed_5 >= config.room_speed_min
            reasons.append(_reason(
                "room_used_pct", p.room_used_pct, config.room_used_max, "medium" if fast else "low",
                f"Room đã dùng {_num(p.room_used_pct, 2)}%, tăng {_num(p.room_speed_5, 2)} điểm % sau 5 phiên"))
        if not reasons:
            continue
        level = max((r["level"] for r in reasons), key=LEVELS.index)
        if len(reasons) >= 2 and level == "medium":
            level = "high"
        direction = "sell" if (p.net_val or 0) < 0 else "buy"
        if not (p.net_val or 0) and p.streak:
            direction = "buy" if p.streak > 0 else "sell"
        has_z = any(r["indicator"] == "zscore" for r in reasons)
        out.append(Alert(
            date=p.date, symbol=p.symbol, level=level, source="zscore" if has_z else "rule",
            direction=direction, score=round(abs(z), 3) if z is not None else None, reasons=reasons,
            pt_dominated=bool(p.deal_val and p.total_val and p.deal_val / p.total_val >= config.pt_share),
        ))
    return out


def _reason(indicator: str, value, threshold, level: str, text: str) -> dict:
    return {"indicator": indicator, "value": value, "threshold": threshold, "level": level, "text": text}


def _num(value: float, decimals: int) -> str:
    text = f"{abs(value):,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if value < 0 else "") + text


def _vnd(value: int | None) -> str:
    """Số đồng đầy đủ: −449.950.400.250 đ."""
    return "–" if value is None else f"{_num(round(value), 0)} đ"
