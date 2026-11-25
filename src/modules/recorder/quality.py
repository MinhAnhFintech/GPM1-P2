"""Chất lượng dữ liệu một ngày, tính lại từ file thô (không phụ thuộc trạng thái bộ xử lý).

- symbols_received / missing: mã VN30 có / không có bản tin room trong ngày.
- duplicates_dropped: bản tin y hệt bản tin trước của cùng mã.
- decreasing_cumulative: mã có số luỹ kế mua/bán bị GIẢM (nếu nhiều mã → giả định luỹ kế sai, xem parse.py).
- disconnects: khoảng mất kết nối, từ sự kiện disconnected đến connected kế tiếp trong _events.jsonl.
- end_of_day: so bản tin room cuối ngày với securitiesSummary (daily_foreign) của cùng ngày, nếu đã có.
"""
import json
from datetime import date
from pathlib import Path

from src.modules.recorder import parse
from src.repositories.base import DailyForeignRepository


def _records(path: Path):
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def check_day(raw_dir: Path, day: date, expected: list[str], daily: DailyForeignRepository | None = None) -> dict:
    folder = Path(raw_dir) / day.isoformat()
    last, decreasing, duplicates, messages = {}, {}, 0, 0
    for record in _records(folder / "room.jsonl"):
        row = parse.parse_room(record)
        if row is None:
            continue
        messages += 1
        previous = last.get(row.symbol)
        if previous is not None:
            if parse.same_values(previous, row):
                duplicates += 1
                continue
            if parse.cumulative_drop(previous, row):
                decreasing[row.symbol] = decreasing.get(row.symbol, 0) + 1
        last[row.symbol] = row

    disconnects, down_since = [], None
    for event in _records(folder / "_events.jsonl"):
        if event.get("kind") == "disconnected" and down_since is None:
            down_since = event.get("ts")
        elif event.get("kind") == "connected" and down_since is not None:
            disconnects.append({"from": down_since, "to": event.get("ts")})
            down_since = None
    if down_since is not None:
        disconnects.append({"from": down_since, "to": None})

    end_of_day = []
    if daily is not None and last:
        summary = {r.symbol: r for r in daily.get_range(list(last), day, day)}
        for symbol, row in sorted(last.items()):
            ref = summary.get(symbol)
            if ref is None:
                continue
            end_of_day.append({
                "symbol": symbol,
                "room_net_val": row.net_val, "summary_net_val": ref.net_val,
                "net_diff_pct": _diff_pct(row.net_val, ref.net_val),
                "room_buy_val": row.fbuy_val, "summary_buy_val": ref.fbuy_val,
                "buy_diff_pct": _diff_pct(row.fbuy_val, ref.fbuy_val),
            })

    received = sorted(last)
    return {
        "date": day, "messages": messages, "symbols_expected": len(expected), "symbols_received": len(received),
        "missing": sorted(set(expected) - set(received)), "duplicates_dropped": duplicates,
        "decreasing_cumulative": [{"symbol": s, "count": n} for s, n in sorted(decreasing.items())],
        "disconnects": disconnects, "end_of_day": end_of_day,
    }


def _diff_pct(a: int | None, b: int | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return round((a - b) / abs(b) * 100, 3)
