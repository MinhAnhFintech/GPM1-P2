import json
from datetime import datetime, timedelta

from src.core.config import VN_TZ
from src.modules.recorder.raw import RawRecorder, read_status, topic_kind
from tests.conftest import Clock

MON_0915 = datetime(2026, 11, 9, 9, 15, tzinfo=VN_TZ)


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_writes_raw_messages_per_day_and_kind(tmp_path):
    rec = RawRecorder(tmp_path, clock=Clock(MON_0915))
    rec.event("connected", "2 topic")
    room = {"channel": "DATA", "topic": "room.VN30@*", "data": {"s": "FPT", "fBVol": "1000"}}
    rec.write(room)
    rec.write({"channel": "DATA", "topic": "market.flag", "data": {"b": "HOSE", "f": "LO"}})
    rec.close()

    day = tmp_path / "2026-11-09"
    assert lines(day / "room.jsonl") == [{"recv_ts": "2026-11-09T09:15:00+07:00", "msg": room}]
    assert lines(day / "market.jsonl")[0]["msg"]["data"]["f"] == "LO"
    assert [e["kind"] for e in lines(day / "_events.jsonl")] == ["connected", "stopped"]


def test_heartbeat_is_not_logged_as_event(tmp_path):
    rec = RawRecorder(tmp_path, clock=Clock(MON_0915))
    rec.event("connected", "")
    rec.event("heartbeat", "")
    assert [e["kind"] for e in lines(tmp_path / "2026-11-09" / "_events.jsonl")] == ["connected"]


def test_status_tracks_connection_and_last_message(tmp_path):
    clock = Clock(MON_0915)
    rec = RawRecorder(tmp_path, clock=clock)
    rec.event("connected", "")
    clock.t += timedelta(seconds=10)
    rec.write({"topic": "room.VN30@*", "data": {}})
    status = read_status(tmp_path)
    assert status["connected"] is True
    assert status["topics"]["room"] == {"count": 1, "last_ts": "2026-11-09T09:15:10+07:00"}
    rec.close()
    assert read_status(tmp_path)["connected"] is False


def test_new_day_goes_to_new_folder_and_resets_count(tmp_path):
    clock = Clock(MON_0915)
    rec = RawRecorder(tmp_path, clock=clock)
    rec.write({"topic": "room.VN30@*", "data": {}})
    clock.t += timedelta(days=1)
    rec.write({"topic": "room.VN30@*", "data": {}})
    rec.close()
    assert len(lines(tmp_path / "2026-11-09" / "room.jsonl")) == 1
    assert len(lines(tmp_path / "2026-11-10" / "room.jsonl")) == 1
    assert read_status(tmp_path)["topics"]["room"]["count"] == 1


def test_restart_keeps_last_room_timestamp(tmp_path):
    first = RawRecorder(tmp_path, clock=Clock(MON_0915))
    first.write({"topic": "room.VN30@*", "data": {}})
    first.close()
    second = RawRecorder(tmp_path, clock=Clock(MON_0915 + timedelta(hours=1)))
    second.event("connected", "")
    assert read_status(tmp_path)["topics"]["room"]["last_ts"] == "2026-11-09T09:15:00+07:00"


def test_topic_kind_is_safe_for_filenames():
    assert topic_kind("room.VN30@*") == "room"
    assert topic_kind("indexsummary.VNINDEX") == "indexsummary"
    assert topic_kind("../../etc") == "unknown"
    assert topic_kind("a/b\\c.d") == "abc"
    assert topic_kind(None) == "unknown"


def test_read_status_missing_or_broken(tmp_path):
    assert read_status(tmp_path) is None
    (tmp_path / "_status.json").write_text("{hỏng", encoding="utf-8")
    assert read_status(tmp_path) is None


def test_tail_records_newest_first_and_skips_cut_or_partial_lines(tmp_path, monkeypatch):
    """Luồng bản tin cho dashboard: chỉ đọc đuôi file thô, mới nhất trước; dòng đang ghi dở / bị cắt thì bỏ."""
    from datetime import date

    from src.modules.recorder import raw

    rec = RawRecorder(tmp_path, clock=Clock(MON_0915))
    for i in range(30):
        rec.write({"topic": "room.FPT", "data": {"s": "FPT", "bv": str(i)}})
    rec.close()
    with open(tmp_path / "2026-11-09" / "room.jsonl", "a", encoding="utf-8") as f:
        f.write('{"recv_ts": "đang ghi dở')                       # bộ ghi đang ghi dòng cuối
    got = raw.tail_records(tmp_path, date(2026, 11, 9), "room", 5)
    assert [r["msg"]["data"]["bv"] for r in got] == ["29", "28", "27", "26", "25"]
    monkeypatch.setattr(raw, "TAIL_BYTES", 400)                    # chỉ đọc 400 byte cuối: dòng đầu bị cắt, bỏ
    tail = raw.tail_records(tmp_path, date(2026, 11, 9), "room", 50)
    assert 0 < len(tail) < 30 and tail[0]["msg"]["data"]["bv"] == "29"
    assert raw.tail_records(tmp_path, date(2026, 11, 10)) == []    # ngày chưa có file
