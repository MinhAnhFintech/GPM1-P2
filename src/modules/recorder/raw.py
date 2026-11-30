"""Bộ ghi thô: lưu NGUYÊN VĂN bản tin WebSocket ra file JSONL, không parse, không cần DB.

Bố cục (ngày theo giờ Việt Nam lúc nhận):
    data/raw/2026-11-09/room.jsonl           {"recv_ts": "...+07:00", "msg": {bản tin gốc}}
    data/raw/2026-11-09/indexsummary.jsonl
    data/raw/2026-11-09/market.jsonl
    data/raw/2026-11-09/_events.jsonl        {"ts", "kind", "detail"}: connected / disconnected / token_renew / ack...
    data/raw/_status.json                    trạng thái hiện tại, /health đọc file này

Mỗi dòng được flush ngay nên tiến trình chết cũng không mất dòng đã ghi. Không phụ thuộc DB: Postgres sập vẫn ghi.
"""
import json
import logging
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Callable, TextIO

from src.core.config import now_vn

log = logging.getLogger(__name__)

STATUS_FILE = "_status.json"
EVENTS_NAME = "_events"
STATUS_EVERY = 5.0  # giây giữa hai lần ghi _status.json khi chỉ có bản tin dữ liệu


class RawRecorder:
    def __init__(self, raw_dir: Path, clock: Callable[[], datetime] = now_vn):
        self._dir = Path(raw_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._day: str | None = None
        self._files: dict[str, TextIO] = {}
        self._connected = False
        self._last_event: dict | None = None
        self._last_status_write: datetime | None = None
        previous = read_status(self._dir) or {}
        # Giữ last_ts của lần chạy trước để /health không báo "chưa có dữ liệu" ngay sau khi khởi động lại.
        self._topics: dict[str, dict] = {
            kind: {"count": 0, "last_ts": info.get("last_ts")}
            for kind, info in (previous.get("topics") or {}).items() if isinstance(info, dict)
        }

    def write(self, msg: dict) -> None:
        now = self._clock()
        kind = topic_kind(msg.get("topic"))
        self._append(now, kind, {"recv_ts": now.isoformat(), "msg": msg})
        stats = self._topics.setdefault(kind, {"count": 0, "last_ts": None})
        stats["count"] += 1
        stats["last_ts"] = now.isoformat()
        self._write_status(now)

    def event(self, kind: str, detail: str) -> None:
        now = self._clock()
        if kind == "connected":
            self._connected = True
        elif kind in ("disconnected", "stopped"):
            self._connected = False
        if kind == "heartbeat":  # không ghi vào _events, chỉ làm tươi _status.json
            self._write_status(now)
            return
        record = {"ts": now.isoformat(), "kind": kind, "detail": detail}
        self._append(now, EVENTS_NAME, record)
        self._last_event = record
        self._write_status(now, force=True)

    def close(self) -> None:
        self.event("stopped", "bộ ghi dừng")
        for f in self._files.values():
            f.close()
        self._files.clear()

    # ------------------------------------------------------------------ nội bộ
    def _append(self, now: datetime, name: str, record: dict) -> None:
        day = now.date().isoformat()
        if day != self._day:
            self._rollover(day)
        f = self._files.get(name)
        if f is None:
            folder = self._dir / day
            folder.mkdir(parents=True, exist_ok=True)
            f = self._files[name] = open(folder / f"{name}.jsonl", "a", encoding="utf-8", newline="\n")
        f.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        f.flush()

    def _rollover(self, day: str) -> None:
        for f in self._files.values():
            f.close()
        self._files.clear()
        for stats in self._topics.values():
            stats["count"] = 0
        self._day = day

    def _write_status(self, now: datetime, force: bool = False) -> None:
        if not force and self._last_status_write and (now - self._last_status_write).total_seconds() < STATUS_EVERY:
            return
        status = {
            "updated_at": now.isoformat(),
            "connected": self._connected,
            "day": self._day,
            "topics": self._topics,
            "last_event": self._last_event,
            "pid": os.getpid(),
        }
        path, tmp = self._dir / STATUS_FILE, self._dir / f"{STATUS_FILE}.tmp"
        try:
            tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
            self._last_status_write = now
        except OSError as err:  # Windows: file đang bị đọc → bỏ qua lần này, lần sau ghi lại
            log.debug("Không ghi được %s: %s", path, err)


def topic_kind(topic) -> str:
    """'room.VN30@*' → 'room'. Chỉ giữ ký tự an toàn cho tên file."""
    head = str(topic or "").split(".", 1)[0]
    return re.sub(r"[^A-Za-z0-9_-]", "", head) or "unknown"


TAIL_BYTES = 256 * 1024   # đủ cho vài trăm bản tin room; không đọc cả file (cả ngày ~4 MB)


def tail_records(raw_dir: Path, day: date, kind: str = "room", limit: int = 12) -> list[dict]:
    """`limit` dòng cuối của data/raw/<day>/<kind>.jsonl, MỚI NHẤT TRƯỚC. Chỉ đọc phần đuôi file.

    Dòng đầu của phần đuôi có thể bị cắt giữa chừng, dòng cuối có thể đang ghi dở: cả hai bỏ qua."""
    path = Path(raw_dir) / day.isoformat() / f"{kind}.jsonl"
    try:
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - TAIL_BYTES))
            chunk = f.read()
    except OSError:
        return []
    lines = chunk.split(b"\n")
    if size > TAIL_BYTES:
        lines = lines[1:]
    out: list[dict] = []
    for line in reversed(lines):
        if len(out) >= limit:
            break
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def read_status(raw_dir: Path) -> dict | None:
    try:
        return json.loads((Path(raw_dir) / STATUS_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
