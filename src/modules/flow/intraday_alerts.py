"""Cảnh báo trong phiên: ròng khối ngoại từ đầu phiên so với mức thường ngày của chính mã đó.

Mức thường ngày lấy từ SỐ CUỐI NGÀY của các phiên TRƯỚC ngày đang xét (không cần lịch sử dữ liệu trong phiên,
không nhìn trước). Chỉ cần số trong phiên của chính ngày đó để so.

    ratio = ròng từ đầu phiên / TB |ròng| một ngày của 20 phiên trước

|ratio| ≥ 2 → "Chú ý", ≥ 3 → "Mạnh"; bỏ qua khi |ròng| < 10 tỷ (mã ít giao dịch khối ngoại: tỷ lệ dễ phình to).
So với cả ngày nên giữa phiên đã vượt là tín hiệu càng mạnh.
"""
from dataclasses import dataclass

BASELINE_SESSIONS = 20
MIN_SESSIONS = 10
RATIO_WATCH = 2.0
RATIO_STRONG = 3.0
MIN_ABS_NET = 10_000_000_000   # 10 tỷ đồng
STRONG, WATCH = "Mạnh", "Chú ý"


@dataclass(frozen=True, slots=True)
class Baseline:
    avg_abs: int
    max_abs: int
    sessions: int


def baseline(nets: list[int | None]) -> Baseline | None:
    """`nets`: ròng cuối ngày các phiên TRƯỚC, cũ → mới. Lấy tối đa BASELINE_SESSIONS phiên gần nhất có số."""
    window = [abs(n) for n in nets if n is not None][-BASELINE_SESSIONS:]
    if len(window) < MIN_SESSIONS or not any(window):
        return None
    return Baseline(avg_abs=round(sum(window) / len(window)), max_abs=max(window), sessions=len(window))


def level(net: int, ratio: float) -> str | None:
    if abs(net) < MIN_ABS_NET:
        return None
    if abs(ratio) >= RATIO_STRONG:
        return STRONG
    if abs(ratio) >= RATIO_WATCH:
        return WATCH
    return None
