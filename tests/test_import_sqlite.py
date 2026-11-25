"""Nhập số khối ngoại trong phiên từ file SQLite của bộ ghi khác (scripts.import_sqlite)."""
import sqlite3
from datetime import date, datetime, time

import pandas as pd
from sqlalchemy import Column, Integer, MetaData, String, Table, inspect, text

from scripts.import_sqlite import SOURCE, clean_minutes, read_file, session_flag
from src.core.config import VN_TZ
from src.repositories.sql.db import add_missing_columns, create_schema, make_engine
from src.repositories.sql.intraday import SqlIntradayRoomRepository

DAY = date(2026, 11, 6)


def _quotes(rows):
    return pd.DataFrame(rows, columns=["ts", "symbol", "f_buy_vol", "f_buy_val", "f_sell_vol", "f_sell_val",
                                       "f_remain"])


def _vn(h, m, s=0):
    return datetime(2026, 11, 6, h, m, s, tzinfo=VN_TZ)


def test_session_flag_by_hose_hours():
    assert [session_flag(time(*t)) for t in ((9, 0), (9, 15), (11, 30), (13, 0), (14, 30), (14, 45))] == \
           ["ATO", "LO", "BREAK", "LO", "ATC", "C"]


def test_clean_minutes_cummax_minute_and_window():
    q = _quotes([
        ("2026-11-05T14:40:00.000+07:00", "FPT", 9, 999, 9, 999, 5),     # ngày hôm trước → bỏ
        ("2026-11-06T08:55:00.000+07:00", "FPT", 0, 0, 0, 0, 5),         # trước 09:00 → bỏ
        ("2026-11-06T09:16:10.000+07:00", "FPT", 1, 100, 1, 50, 5),
        ("2026-11-06T09:16:40.500+07:00", "FPT", 1, 98, 1, 50, 5),       # nhảy lùi (luồng khác) → giữ 100
        ("2026-11-06T09:17:05.000+07:00", "FPT", 1, 98, 1, 50, 5),       # phút mới nhưng số không đổi → bỏ
        ("2026-11-06T09:18:01.000+07:00", "FPT", 2, 200, 1, 50, 4),
        ("2026-11-06T09:20:00.000+07:00", "FPT", 3, 300, 1, 60, 4),      # nằm trong khoảng đã ghi → bỏ
        ("2026-11-06T14:46:00.000+07:00", "FPT", 4, 400, 2, 70, 3),
        ("2026-11-06T15:01:00.000+07:00", "FPT", 4, 400, 2, 70, 3),      # sau 15:00 → bỏ
    ])
    rows = clean_minutes(q, DAY, {"FPT": 10}, skip=(_vn(9, 19), _vn(9, 30)))
    assert [(r.ts, r.fbuy_val, r.fsell_val, r.room_left) for r in rows] == [
        (_vn(9, 16), 100, 50, 5), (_vn(9, 18), 200, 50, 4), (_vn(14, 46), 400, 70, 3)]
    assert [r.session_flag for r in rows] == ["LO", "LO", "C"]
    assert all(r.source == SOURCE and r.room_total == 10 for r in rows)
    assert rows[0].ts.tzinfo is not None and rows[0].net_val == 50


def test_clean_minutes_blank_room_not_counted_as_change():
    q = _quotes([(f"2026-11-06T09:{m:02d}:00+07:00", "GVR", 0, 0, 0, 0, None) for m in range(20, 30)])
    assert len(clean_minutes(q, DAY)) == 1


def test_read_file_without_foreign_columns(tmp_path):
    path = tmp_path / "2026-11-09.sqlite"
    con = sqlite3.connect(path)
    con.executescript("""
        create table meta(key text, value text); insert into meta values ('trading_date', '2026-11-09');
        create table quote(ts text, symbol text, f_buy_vol int, f_buy_val int, f_sell_vol int, f_sell_val int,
                           f_remain int);
        insert into quote values ('2026-11-09T09:20:00+07:00', 'FPT', null, null, null, null, null);
        insert into quote values ('2026-11-09T09:20:00+07:00', 'GDT', 1, 1, 1, 1, 1);""")
    con.close()
    day, quotes = read_file(path, {"FPT"})
    assert day == date(2026, 11, 9) and quotes.empty                      # chỉ có sổ lệnh → bỏ qua
    assert not (tmp_path / "2026-11-09.sqlite-shm").exists()              # đọc immutable, không tạo file phụ


def test_add_missing_columns_on_old_table():
    engine = make_engine("sqlite://")
    old = MetaData()
    Table("intraday_room", old, Column("symbol", String(10), primary_key=True),
          Column("ts", Integer, primary_key=True), Column("fbuy_val", Integer))
    old.create_all(engine)
    create_schema(engine)
    cols = {c["name"] for c in inspect(engine).get_columns("intraday_room")}
    assert {"source", "session_flag", "room_left"} <= cols
    assert add_missing_columns(engine) == []                              # chạy lại không làm gì


def test_imported_rows_round_trip_with_source():
    engine = make_engine("sqlite://")
    create_schema(engine)
    repo = SqlIntradayRoomRepository(engine)
    q = _quotes([("2026-11-06T09:16:10+07:00", "FPT", 1, 100, 1, 50, 5)])
    repo.upsert_many(clean_minutes(q, DAY))
    [row] = repo.get_day("FPT", DAY)
    assert row.source == SOURCE and row.fbuy_val == 100
    with engine.connect() as conn:
        assert conn.execute(text("select count(*) from intraday_room where source is null")).scalar() == 0
