from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from src import container
from src.api.main import app
from src.core.config import VN_TZ
from src.domain.models import DailyForeign, IntradayRoom, Security
from src.modules.flow.service import FlowService
from src.modules.health.service import HealthService
from src.modules.market.service import MarketService
from src.modules.recorder import parse
from src.modules.recorder.process import RawProcessor
from src.modules.recorder.quality import check_day
from src.modules.recorder.raw import RawRecorder
from src.repositories.memory.daily_foreign import MemoryDailyForeignRepository
from src.repositories.memory.index import MemoryIndexRepository
from src.repositories.memory.intraday import MemoryIndexIntradayRepository, MemoryIntradayRoomRepository
from src.repositories.memory.securities import MemorySecurityRepository
from src.repositories.sql.db import create_schema, make_engine
from src.repositories.sql.intraday import SqlIntradayRoomRepository
from tests.conftest import Clock

DAY = date(2026, 11, 9)
T0 = datetime(2026, 11, 9, 9, 15, tzinfo=VN_TZ)


def room_msg(symbol, t, bv, sv, bq=None, sq=None, cr=1000, tr=5000):
    return {"channel": "DATA", "topic": "room.VN30@*",
            "data": {"t": t, "s": symbol, "tr": str(tr), "cr": str(cr), "bq": str(bq or bv // 10), "bv": str(bv),
                     "sq": str(sq or sv // 10), "sv": str(sv)}}


def flag_msg(f, board="HOSE"):
    return {"channel": "DATA", "topic": "market.flag", "data": {"b": board, "t": "09:15:00", "f": f}}


def index_msg(value, adv=150, dec=120):
    return {"channel": "DATA", "topic": "indexsummary.VNINDEX",
            "data": {"t": "2026/11/09 09:20:00", "indexValue": str(value), "indexChangePercentage": "0.5",
                     "totalAdvanceStock": str(adv), "totalDeclineStock": str(dec)}}


def record_session(tmp_path, messages):
    """Ghi bản tin qua RawRecorder thật; mỗi bản tin cách nhau 1 giây."""
    clock = Clock(T0)
    rec = RawRecorder(tmp_path, clock=clock)
    for item in messages:
        if isinstance(item, tuple):  # sự kiện kết nối
            rec.event(*item)
        else:
            rec.write(item)
        clock.t += timedelta(seconds=1)
    rec.close()


# ---------------------------------------------------------------------- parse
def test_parse_room_follows_sdk_fields():
    record = {"recv_ts": T0.isoformat(), "msg": room_msg("fpt", "2026/11/09 09:15:03", 5_000_000, 1_000_000)}
    row = parse.parse_room(record)
    assert row.symbol == "FPT" and row.ts == T0.replace(second=3)
    assert (row.fbuy_val, row.fsell_val, row.net_val, row.room_left, row.room_total) == \
        (5_000_000, 1_000_000, 4_000_000, 1000, 5000)


def test_parse_ts_variants():
    assert parse.parse_ts("09:30:01", T0) == T0.replace(minute=30, second=1)
    assert parse.parse_ts("2026/11/09 13:14:27.061", T0).microsecond == 61000
    assert parse.parse_ts("", T0) == T0 and parse.parse_ts("rác", T0) == T0


def test_parse_index_real_payload_2026_11_09():
    rec = {"recv_ts": "2026-11-09T09:16:56+07:00", "msg": {"channel": "DATA", "topic": "indexsummary.VNINDEX", "data": {
        "s": "VNINDEX", "b": "HOSE", "ss": "C", "t": "2026/11/09 09:16:55", "v": "1726.64", "c": "1.28", "cr": "0.07",
        "adv": "101", "dec": "72", "nc": "72", "ce": "1", "fl": "1", "tmv": "244126521510", "tmq": "13930409"}}}
    row = parse.parse_index(rec)
    assert (row.index_code, row.value, row.pct, row.advances, row.declines) == ("VNINDEX", 1726.64, 0.07, 101, 72)
    assert row.ts == datetime(2026, 11, 9, 9, 16, 55, tzinfo=VN_TZ)


def test_parse_room_real_payload_2026_11_09():
    rec = {"recv_ts": "2026-11-09T09:16:00+07:00", "msg": {"channel": "DATA", "topic": "room.ACB", "data": {
        "s": "ACB", "t": "2026/11/09 09:16:00", "tr": "1741326587.0", "cr": "463987303", "bq": "6300",
        "bv": "128205000", "sq": "1700", "sv": "34595000"}}}
    row = parse.parse_room(rec)
    assert (row.room_total, row.room_left, row.fbuy_vol, row.net_val) == (1741326587, 463987303, 6300, 93610000)


def test_parse_index_tries_several_keys():
    rec = {"recv_ts": T0.isoformat(), "msg": {"topic": "indexsummary.VN30", "data": {"value": "1850.5", "t": ""}}}
    assert parse.parse_index(rec).index_code == "VN30" and parse.parse_index(rec).value == 1850.5
    bad = {"recv_ts": T0.isoformat(), "msg": {"topic": "indexsummary.VN30", "data": {"foo": 1}}}
    assert parse.parse_index(bad) is None


# ---------------------------------------------------------------------- bộ xử lý
def test_processor_flags_dedupes_and_detects_decrease(tmp_path):
    record_session(tmp_path, [
        flag_msg("ATO"),
        room_msg("FPT", "09:15:01", 100, 50),
        room_msg("FPT", "09:15:01", 100, 50),       # trùng y hệt → bỏ
        flag_msg("LO"), flag_msg("C", board="HNX"),  # cờ HNX bị bỏ qua
        room_msg("FPT", "09:15:05", 300, 60),
        room_msg("ACB", "09:15:06", 80, 10),
        room_msg("ACB", "09:15:07", 70, 10),        # luỹ kế giảm
        index_msg(1730.5),
    ])
    rooms, indexes = MemoryIntradayRoomRepository(), MemoryIndexIntradayRepository()
    stats = RawProcessor(tmp_path, rooms, indexes).process(DAY)
    assert (stats.room_rows, stats.duplicates_dropped, stats.index_rows) == (4, 1, 1)
    assert stats.decreasing == {"ACB"}
    fpt = rooms.get_day("FPT", DAY)
    assert [r.session_flag for r in fpt] == ["ATO", "LO"]
    assert indexes.latest("VNINDEX", DAY).value == 1730.5 and indexes.latest("VNINDEX", DAY).session_flag == "LO"


def test_processor_reads_only_new_complete_lines(tmp_path):
    record_session(tmp_path, [room_msg("FPT", "09:15:01", 100, 50)])
    path = tmp_path / DAY.isoformat() / "room.jsonl"
    rooms = MemoryIntradayRoomRepository()
    processor = RawProcessor(tmp_path, rooms, MemoryIndexIntradayRepository())
    assert processor.process(DAY).room_rows == 1
    with path.open("a", encoding="utf-8") as f:
        f.write('{"recv_ts": "2026-11-09T09:16:00+07:00", "msg": {"topic": "room.VN30@*", "data": {"s": "FP')
    assert processor.process(DAY).room_rows == 0  # dòng dở dang: để vòng sau
    with path.open("a", encoding="utf-8") as f:
        f.write('T", "t": "09:16:00", "bv": "500", "sv": "50"}}}\n')
    assert processor.process(DAY).room_rows == 1
    assert [r.fbuy_val for r in rooms.get_day("FPT", DAY)] == [100, 500]


def test_processor_restart_does_not_duplicate_in_sql(tmp_path):
    record_session(tmp_path, [room_msg("FPT", "09:15:01", 100, 50), room_msg("FPT", "09:15:02", 200, 50)])
    engine = make_engine("sqlite://")
    create_schema(engine)
    repo = SqlIntradayRoomRepository(engine)
    for _ in range(2):  # khởi động lại = đọc lại từ đầu file
        RawProcessor(tmp_path, repo, MemoryIndexIntradayRepository()).process(DAY)
    assert [r.fbuy_val for r in repo.get_day("FPT", DAY)] == [100, 200]
    assert [r.fbuy_val for r in repo.snapshot(DAY)] == [200]
    assert repo.snapshot(DAY)[0].ts.tzinfo is not None


# ---------------------------------------------------------------------- chất lượng dữ liệu
def test_quality_report(tmp_path):
    record_session(tmp_path, [
        ("connected", "3 topic"),
        room_msg("FPT", "09:15:01", 100, 50),
        room_msg("FPT", "09:15:01", 100, 50),
        ("disconnected", "OSError"),
        ("connected", "3 topic"),
        room_msg("FPT", "09:20:00", 90, 60),
        room_msg("ACB", "09:20:01", 1_000, 2_000),
    ])
    daily = MemoryDailyForeignRepository([DailyForeign(date=DAY, symbol="ACB", fbuy_val=1_000, fsell_val=2_100)])
    q = check_day(tmp_path, DAY, ["ACB", "FPT", "VCB"], daily)
    assert q["symbols_received"] == 2 and q["missing"] == ["VCB"]
    assert q["duplicates_dropped"] == 1
    assert q["decreasing_cumulative"] == [{"symbol": "FPT", "count": 1}]
    assert len(q["disconnects"]) == 1 and q["disconnects"][0]["to"] is not None
    acb = q["end_of_day"][0]
    assert acb["symbol"] == "ACB" and acb["buy_diff_pct"] == 0.0 and acb["net_diff_pct"] == round(100 / 1100 * 100, 3)


def test_quality_without_files(tmp_path):
    q = check_day(tmp_path, DAY, ["FPT"])
    assert q["messages"] == 0 and q["missing"] == ["FPT"] and q["end_of_day"] == []


# ---------------------------------------------------------------------- API
def test_intraday_api(tmp_path):
    securities = MemorySecurityRepository([Security("FPT", "HOSE", "stock", in_vn30=True),
                                           Security("ACB", "HOSE", "stock", in_vn30=True)])
    rooms = MemoryIntradayRoomRepository([
        IntradayRoom("FPT", T0, fbuy_val=100, fsell_val=50, session_flag="LO"),
        IntradayRoom("FPT", T0 + timedelta(minutes=5), fbuy_val=300, fsell_val=60, session_flag="LO"),
        IntradayRoom("ACB", T0, fbuy_val=10, fsell_val=80),
        IntradayRoom("GDT", T0, fbuy_val=999, fsell_val=0),  # ngoài VN30
    ])
    indexes = MemoryIndexIntradayRepository()
    now = lambda: T0 + timedelta(hours=1)  # noqa: E731
    flow = FlowService(MemoryDailyForeignRepository(), securities, rooms, clock=now)
    market = MarketService(MemoryIndexRepository(), indexes, clock=now)
    health = HealthService(lambda: True, lambda: True, lambda: None, MemoryDailyForeignRepository(), clock=now,
                           quality=lambda day: check_day(tmp_path, day, ["ACB", "FPT"]))
    app.dependency_overrides.update({container.flow_service: lambda: flow, container.market_service: lambda: market,
                                     container.health_service: lambda: health})
    try:
        c = TestClient(app)
        snap = c.get("/flow/intraday").json()
        assert [r["symbol"] for r in snap["data"]] == ["FPT", "ACB"]  # ròng giảm dần, GDT bị loại
        assert snap["data"][0]["net_val"] == 240
        series = c.get("/flow/intraday/FPT").json()["data"]
        assert [r["net_val"] for r in series] == [50, 240]
        assert c.get("/market/live").status_code == 404
        q = c.get("/health/data-quality").json()
        assert q["date"] == "2026-11-09" and q["missing"] == ["ACB", "FPT"]
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------- ngày đã ghi (dữ liệu trong phiên là tuỳ chọn)
def test_recorded_days_sql_memory_and_api():
    rows = [IntradayRoom("FPT", datetime(2026, 11, d, h, 0, tzinfo=VN_TZ), fbuy_val=1, fsell_val=0)
            for d, h in ((9, 9), (9, 14), (12, 13), (17, 0))]   # 17/11 00:00 giờ VN = 16/11 17:00 UTC
    engine = make_engine("sqlite://")
    create_schema(engine)
    sql = SqlIntradayRoomRepository(engine)
    sql.upsert_many(rows)
    memory = MemoryIntradayRoomRepository(rows)
    expected = [date(2026, 11, 9), date(2026, 11, 12), date(2026, 11, 17)]
    for repo in (sql, memory):
        assert repo.days(date(2026, 11, 1), date(2026, 11, 30)) == expected
        assert repo.days(date(2026, 11, 10), date(2026, 11, 16)) == [date(2026, 11, 12)]

    flow = FlowService(MemoryDailyForeignRepository(), MemorySecurityRepository(), memory,
                       clock=lambda: datetime(2026, 11, 18, 10, 0, tzinfo=VN_TZ))
    app.dependency_overrides[container.flow_service] = lambda: flow
    try:
        body = TestClient(app).get("/flow/intraday-days").json()
    finally:
        app.dependency_overrides.clear()
    assert body["data"] == ["2026-11-17", "2026-11-12", "2026-11-09"] and body["as_of"] == "2026-11-17"