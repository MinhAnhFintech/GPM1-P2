"""Nhập số khối ngoại TRONG PHIÊN từ file SQLite của bộ ghi khác (bảng `quote` có cột f_buy_val, f_sell_val, …)
vào intraday_room, để bù những ngày/buổi bộ ghi của mình không chạy.

python -m scripts.import_sqlite data/data/2026-11-04.sqlite data/data/2026-11-06.sqlite
python -m scripts.import_sqlite data/data/*.sqlite --dry-run      # chỉ in sẽ nhập gì

Nguyên tắc:
- Không ghi đè dữ liệu của bộ ghi SSI: trong ngày đã có dữ liệu, bỏ qua khoảng [phút đầu, phút cuối] đã ghi.
- Chỉ lấy 09:00–15:00 đúng ngày giao dịch (file có thể chứa số ngày hôm trước từ lúc khởi động sớm).
- Nguồn này nhảy qua lại giữa hai giá trị (trộn nhiều luồng) → luỹ kế lấy giá trị lớn nhất từ đầu ngày, gộp theo phút,
  chỉ giữ phút có số thay đổi (giống bộ ghi).
- Đánh dấu source="sqlite_ngoai". Số của nguồn này KHÔNG gồm thoả thuận nên mua/bán có thể thấp hơn số cuối ngày SSI.
- File không có cột khối ngoại (chỉ sổ lệnh/khớp lệnh) thì bỏ qua.
"""
import argparse
import sqlite3
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from src.core.config import VN_TZ, get_settings
from src.domain.models import IntradayRoom
from src.repositories.sql.db import create_schema, make_engine
from src.repositories.sql.intraday import SqlIntradayRoomRepository

SOURCE = "sqlite_ngoai"
OPEN, CLOSE = time(9, 0), time(15, 0)
CUM = ["fbuy_vol", "fbuy_val", "fsell_vol", "fsell_val"]
_RENAME = {"f_buy_vol": "fbuy_vol", "f_buy_val": "fbuy_val", "f_sell_vol": "fsell_vol", "f_sell_val": "fsell_val",
           "f_remain": "room_left"}


def session_flag(t: time) -> str:
    """Đợt giao dịch HOSE theo giờ (file ngoài không có cờ đợt tin cậy)."""
    if t < time(9, 15):
        return "ATO"
    if t < time(11, 30):
        return "LO"
    if t < time(13, 0):
        return "BREAK"
    if t < time(14, 30):
        return "LO"
    if t < time(14, 45):
        return "ATC"
    return "C"


def clean_minutes(quotes: pd.DataFrame, day: date, room_total: dict[str, int | None] | None = None,
                  skip: tuple[datetime, datetime] | None = None) -> list[IntradayRoom]:
    """quotes: ts (ISO có múi giờ), symbol, f_buy_vol, f_buy_val, f_sell_vol, f_sell_val, f_remain.
    Trả các dòng intraday_room theo phút (ts = đầu phút, giờ VN), bỏ các phút nằm trong `skip` (gồm hai đầu)."""
    if quotes.empty:
        return []
    q = quotes.rename(columns=_RENAME).copy()
    q["ts"] = pd.to_datetime(q["ts"], utc=True, format="ISO8601").dt.tz_convert(VN_TZ)
    local = q["ts"].dt
    q = q[(local.date == day) & (local.time >= OPEN) & (local.time <= CLOSE)]
    q = q.dropna(subset=["fbuy_val", "fsell_val"], how="all").sort_values("ts", kind="stable")
    room_total = room_total or {}
    out: list[IntradayRoom] = []
    for symbol, g in q.groupby("symbol", sort=True):
        g = g.set_index("ts")
        per_row = g[CUM].cummax().ffill()
        per_row["room_left"] = g["room_left"].ffill()
        per_min = per_row.groupby(g.index.floor("min")).last()
        if skip:
            per_min = per_min[(per_min.index < skip[0]) | (per_min.index > skip[1])]
        filled = per_min.fillna(-1)  # ô trống liên tiếp không tính là "thay đổi"
        changed = filled.ne(filled.shift()).any(axis=1)
        for ts, r in per_min[changed].iterrows():
            out.append(IntradayRoom(
                symbol=symbol, ts=ts.to_pydatetime(),
                **{c: _int(r[c]) for c in CUM}, room_total=room_total.get(symbol), room_left=_int(r["room_left"]),
                session_flag=session_flag(ts.time()), source=SOURCE))
    return out


def _int(v) -> int | None:
    return None if pd.isna(v) else int(v)


def read_file(path: Path, symbols: set[str]) -> tuple[date, pd.DataFrame]:
    """Đọc chỉ-đọc (immutable: không tạo file -shm/-wal cạnh file của người dùng)."""
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro&immutable=1", uri=True)
    try:
        meta = dict(con.execute("select key, value from meta").fetchall())
        day = date.fromisoformat(meta.get("trading_date") or path.stem)
        marks = ",".join("?" * len(symbols))
        quotes = pd.read_sql(
            "select ts, symbol, f_buy_vol, f_buy_val, f_sell_vol, f_sell_val, f_remain from quote "
            f"where (f_buy_val is not null or f_sell_val is not null) and symbol in ({marks})",
            con, params=sorted(symbols))
    finally:
        con.close()
    return day, quotes


def recorded_window(engine: Engine, day: date) -> tuple[datetime, datetime] | None:
    """Khoảng bộ ghi SSI của mình đã ghi trong ngày (không tính dòng nhập ngoài)."""
    with engine.connect() as conn:
        lo, hi = conn.execute(text(
            "select min(ts), max(ts) from intraday_room where source is null "
            "and ts >= :a and ts < :b"), _bounds(day)).one()
    return (lo.astimezone(VN_TZ), hi.astimezone(VN_TZ)) if lo else None


def _bounds(day: date) -> dict:
    start = datetime.combine(day, time.min, tzinfo=VN_TZ)
    return {"a": start, "b": start + pd.Timedelta(days=1)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    engine = make_engine(get_settings().database_url)
    create_schema(engine)  # thêm cột intraday_room.source nếu DB cũ chưa có
    with engine.connect() as conn:
        vn30 = set(conn.execute(text("select symbol from securities where in_vn30")).scalars())
    repo = SqlIntradayRoomRepository(engine)

    for path in sorted(args.files):
        day, quotes = read_file(path, vn30)
        if quotes.empty:
            print(f"{path.name}: bỏ qua — không có số khối ngoại (file chỉ có sổ lệnh/khớp lệnh)")
            continue
        with engine.connect() as conn:
            daily = {r.symbol: r for r in conn.execute(text(
                "select symbol, room_total, fbuy_val, fsell_val from daily_foreign where date = :d"), {"d": day})}
        skip = recorded_window(engine, day)
        rows = clean_minutes(quotes, day, {s: r.room_total for s, r in daily.items()}, skip)
        if not rows:
            print(f"{path.name}: không có phút nào cần bù")
            continue
        last = {r.symbol: r for r in rows}  # rows đã sắp theo (mã, ts)
        buy = sum(r.fbuy_val or 0 for r in last.values())
        ref = sum((daily[s].fbuy_val or 0) for s in last if s in daily)
        span = f"{min(r.ts for r in rows):%H:%M}→{max(r.ts for r in rows):%H:%M}"
        kept = f", giữ nguyên {skip[0]:%H:%M}–{skip[1]:%H:%M} của bộ ghi SSI" if skip else ""
        reaches_close = max(r.ts for r in rows).time() >= time(14, 45)
        note = (f"; mua KN cuối phiên {buy / 1e9:,.1f} tỷ vs số cuối ngày SSI {ref / 1e9:,.1f} tỷ"
                if ref and reaches_close else "")
        verb = "sẽ nhập" if args.dry_run else "đã nhập"
        if not args.dry_run:
            repo.upsert_many(rows)
        print(f"{path.name}: {verb} {len(rows)} dòng, {len(last)} mã, {span}{kept}{note}")


if __name__ == "__main__":
    main()
