"""Công thức chỉ báo khối ngoại. Hàm thuần, chỉ dùng dữ liệu đến phiên t (không nhìn trước).

Định nghĩa (đơn vị: đồng; % là phần trăm):
- net_val        = giá trị mua − giá trị bán của khối ngoại trong phiên.
- net_intensity  = net_val / (giá trị khớp lệnh + giá trị thoả thuận) × 100. Mẫu số là tổng giá trị giao dịch của mã
                   vì giá trị khối ngoại của SSI có thể gồm cả thoả thuận; nhờ vậy cường độ nằm trong [−100, 100].
- cum_net_5/20   = tổng net_val 5/20 phiên gần nhất (gồm phiên t). Chưa đủ số phiên → None.
- streak         = số phiên liên tiếp cùng chiều tính đến t: +n mua ròng n phiên, −n bán ròng n phiên, 0 nếu net = 0
                   hoặc thiếu dữ liệu.
- room_used_pct  = (tổng room − room còn lại) / tổng room × 100: phần room khối ngoại đã dùng.
- room_speed_5   = room_used_pct(t) − room_used_pct(t−5 phiên), đơn vị điểm phần trăm.
"""
from dataclasses import dataclass
from datetime import date

from src.domain.models import DailyForeign


@dataclass(frozen=True, slots=True)
class FlowPoint:
    date: date
    symbol: str
    close_adj: float | None
    pct_change: float | None
    net_val: int | None
    total_val: int | None
    deal_val: int | None
    net_intensity: float | None
    cum_net_5: int | None
    cum_net_20: int | None
    streak: int
    room_used_pct: float | None
    room_speed_5: float | None


def total_value(row: DailyForeign) -> int | None:
    if row.match_val is None:
        return None
    return row.match_val + (row.deal_val or 0)


def intensity(net: int | None, total: int | None) -> float | None:
    if net is None or not total:
        return None
    return round(net / total * 100, 4)


def room_used_pct(row: DailyForeign) -> float | None:
    if not row.room_total or row.room_left is None:
        return None
    return round((row.room_total - row.room_left) / row.room_total * 100, 4)


def rolling_sum(values: list[int | None], i: int, window: int) -> int | None:
    """Tổng values[i−window+1 .. i]; None nếu chưa đủ phiên hoặc có phiên thiếu dữ liệu."""
    if i + 1 < window:
        return None
    chunk = values[i - window + 1:i + 1]
    return None if any(v is None for v in chunk) else sum(chunk)


def next_streak(previous: int, net: int | None) -> int:
    if not net:
        return 0
    if net > 0:
        return previous + 1 if previous > 0 else 1
    return previous - 1 if previous < 0 else -1


def compute(rows: list[DailyForeign]) -> list[FlowPoint]:
    """Chỉ báo cho MỘT mã. rows phải sắp tăng dần theo ngày."""
    nets = [r.net_val for r in rows]
    used = [room_used_pct(r) for r in rows]
    out, streak = [], 0
    for i, row in enumerate(rows):
        streak = next_streak(streak, nets[i])
        total = total_value(row)
        speed = None
        if i >= 5 and used[i] is not None and used[i - 5] is not None:
            speed = round(used[i] - used[i - 5], 4)
        out.append(FlowPoint(
            date=row.date, symbol=row.symbol, close_adj=row.close_adj, pct_change=row.pct_change,
            net_val=nets[i], total_val=total, deal_val=row.deal_val, net_intensity=intensity(nets[i], total),
            cum_net_5=rolling_sum(nets, i, 5), cum_net_20=rolling_sum(nets, i, 20), streak=streak,
            room_used_pct=used[i], room_speed_5=speed,
        ))
    return out


def window_sum(points: list[FlowPoint], end_index: int, window: int) -> tuple[int | None, int | None]:
    """(tổng net, tổng giá trị giao dịch) của `window` phiên kết thúc tại end_index. Thiếu phiên → (None, None)."""
    if end_index + 1 < window:
        return None, None
    chunk = points[end_index - window + 1:end_index + 1]
    if any(p.net_val is None for p in chunk):
        return None, None
    totals = [p.total_val for p in chunk]
    return sum(p.net_val for p in chunk), (None if any(t is None for t in totals) else sum(totals))
