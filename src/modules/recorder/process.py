"""Bộ xử lý: đọc PHẦN MỚI của file thô trong ngày → parse → intraday_room / index_intraday.

Chạy lặp (scripts/process_raw.py --watch 30). Giữ vị trí đã đọc của từng file nên mỗi vòng chỉ xử lý dòng mới;
dòng cuối chưa có "\n" (bộ ghi đang ghi dở) để vòng sau. Khởi động lại thì đọc lại từ đầu file: upsert theo
(symbol, ts) nên không tạo trùng.

- Gắn cờ phiên: mỗi bản tin room nhận cờ market.flag (sàn HOSE) gần nhất nhận được trước nó.
- Chống trùng: bản tin có giá trị y hệt bản tin trước của cùng mã thì bỏ (không thêm thông tin).
"""
import bisect
import json
import logging
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

from src.domain.models import IntradayRoom
from src.modules.recorder import parse
from src.repositories.base import IndexIntradayRepository, IntradayRoomRepository

log = logging.getLogger(__name__)
FLAG_BOARD = "HOSE"


@dataclass
class ProcessStats:
    room_rows: int = 0
    index_rows: int = 0
    duplicates_dropped: int = 0
    unparsed: int = 0
    decreasing: set[str] = field(default_factory=set)


class RawProcessor:
    def __init__(self, raw_dir: Path, rooms: IntradayRoomRepository, indexes: IndexIntradayRepository):
        self._dir = Path(raw_dir)
        self._rooms, self._indexes = rooms, indexes
        self._reset(None)

    def _reset(self, day: date | None) -> None:
        self._day = day
        self._offsets: dict[str, int] = {}
        self._flag_times: list[datetime] = []
        self._flags: list[str] = []
        self._last: dict[str, IntradayRoom] = {}

    def process(self, day: date) -> ProcessStats:
        if day != self._day:
            self._reset(day)
        stats = ProcessStats()
        for record in self._new_records("market"):
            flag = parse.parse_flag(record)
            if flag and flag[1] == FLAG_BOARD:
                self._flag_times.append(flag[0])
                self._flags.append(flag[2])

        rooms = []
        for record in self._new_records("room"):
            row = parse.parse_room(record)
            if row is None:
                stats.unparsed += 1
                continue
            row = replace(row, session_flag=self._flag_at(parse.recv_time(record)))
            previous = self._last.get(row.symbol)
            if previous is not None:
                if parse.same_values(previous, row):
                    stats.duplicates_dropped += 1
                    continue
                if parse.cumulative_drop(previous, row):
                    stats.decreasing.add(row.symbol)
            self._last[row.symbol] = row
            rooms.append(row)
        stats.room_rows = self._rooms.upsert_many(rooms) if rooms else 0

        indexes = []
        for record in self._new_records("indexsummary"):
            row = parse.parse_index(record)
            if row is None:
                stats.unparsed += 1
                continue
            indexes.append(replace(row, session_flag=self._flag_at(parse.recv_time(record))))
        stats.index_rows = self._indexes.upsert_many(indexes) if indexes else 0
        return stats

    def _flag_at(self, moment: datetime) -> str | None:
        i = bisect.bisect_right(self._flag_times, moment)
        return self._flags[i - 1] if i else None

    def _new_records(self, kind: str):
        path = self._dir / self._day.isoformat() / f"{kind}.jsonl"
        if not path.exists():
            return
        offset = self._offsets.get(kind, 0)
        with path.open("rb") as f:
            f.seek(offset)
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1  # chỉ lấy dòng đã ghi xong
        self._offsets[kind] = offset + end
        for line in chunk[:end].splitlines():
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except ValueError:
                log.warning("Bỏ dòng hỏng trong %s", path)
