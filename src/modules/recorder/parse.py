"""Parse dòng JSONL thô của bộ ghi → domain. Hàm thuần.

Định dạng đã kiểm chứng trên phiên thật 09/11/2026 (khớp SDK chính thức ssi-sdk 3.3.2):
- room.<mã>:          {"t": "2026/11/09 09:16:00", "s", "tr" tổng room ("1741326587.0"), "cr" room còn lại,
                      "bq"/"bv" mua KL/giá trị, "sq"/"sv" bán KL/giá trị}. Topic `room.VN30@*` trả về topic từng mã
                      (`room.ACB`). SSI gửi MỖI PHÚT một bản tin/mã; bq/bv/sq/sv là LUỸ KẾ từ đầu ngày (29/29 cặp
                      liên tiếp không giảm; FPT giữ nguyên tiền mua khi không có lệnh mua mới; ACB mua thêm 102 triệu
                      thì room còn lại giảm đúng 5.000 cổ). quality.check_day vẫn kiểm tra mỗi ngày.
- market.flag:        {"b" sàn, "t", "f" cờ phiên}. HOSE: ATO 09:00:01, LO 09:15:00.
- indexsummary.<mã>:  {"s", "b", "ss", "t", "v" giá trị, "c" điểm thay đổi, "cr" % thay đổi, "adv"/"dec"/"nc" số mã
                      tăng/giảm/đứng, "ce"/"fl" trần/sàn, "tmv"/"tmq" khớp, "tvp"/"tqp" thoả thuận, "tv"/"tq" tổng}.
                      SDK không liệt kê trường nên parser vẫn thử nhiều tên; không có giá trị thì đếm vào `unparsed`.
"""
from datetime import datetime

from src.core.config import VN_TZ
from src.domain.models import IndexIntraday, IntradayRoom
from src.modules.ingest.cleaning import to_float, to_int

DATETIME_FORMATS = ("%Y/%m/%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M:%S")
TIME_FORMATS = ("%H:%M:%S.%f", "%H:%M:%S")

# Tên thật (phiên 09/11/2026) đứng đầu; các tên sau để phòng SSI đổi định dạng. "c" là ĐIỂM thay đổi, không phải giá.
INDEX_VALUE_KEYS = ("v", "indexValue", "IndexValue", "value", "close")
INDEX_PCT_KEYS = ("cr", "indexChangePercentage", "changePercent", "ratioChange", "pc", "percentChange")
INDEX_ADV_KEYS = ("adv", "totalAdvanceStock", "advances", "advance", "up", "Advances")
INDEX_DEC_KEYS = ("dec", "totalDeclineStock", "declines", "decline", "down", "Declines")
INDEX_TIME_KEYS = ("t", "time", "tradingTime", "tradingDate")


def recv_time(record: dict) -> datetime:
    return datetime.fromisoformat(record["recv_ts"])


def parse_ts(value, received: datetime) -> datetime:
    """Thời gian sàn (giờ VN, không múi giờ). Chỉ có giờ → ghép ngày nhận. Không đọc được → thời điểm nhận."""
    text = str(value or "").strip()
    if not text:
        return received
    if text.isdigit() and len(text) >= 10:
        stamp = int(text)
        return datetime.fromtimestamp(stamp / 1000 if stamp > 1e12 else stamp, VN_TZ)
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=VN_TZ)
        except ValueError:
            continue
    for fmt in TIME_FORMATS:
        try:
            clock = datetime.strptime(text, fmt).time()
            return datetime.combine(received.astimezone(VN_TZ).date(), clock, tzinfo=VN_TZ)
        except ValueError:
            continue
    return received


def _data(record: dict) -> dict | None:
    msg = record.get("msg")
    data = msg.get("data") if isinstance(msg, dict) else None
    return data if isinstance(data, dict) else None


def parse_room(record: dict) -> IntradayRoom | None:
    data = _data(record)
    symbol = str((data or {}).get("s") or "").strip().upper()
    if not data or not symbol:
        return None
    return IntradayRoom(
        symbol=symbol, ts=parse_ts(data.get("t"), recv_time(record)),
        fbuy_vol=to_int(data.get("bq")), fbuy_val=to_int(data.get("bv")),
        fsell_vol=to_int(data.get("sq")), fsell_val=to_int(data.get("sv")),
        room_total=to_int(data.get("tr")), room_left=to_int(data.get("cr")),
    )


def parse_flag(record: dict) -> tuple[datetime, str, str] | None:
    """(thời điểm nhận, sàn, cờ phiên)."""
    data = _data(record)
    if not data or not data.get("f"):
        return None
    return recv_time(record), str(data.get("b") or "").upper(), str(data["f"]).upper()


def _first(data: dict, keys: tuple[str, ...]):
    for key in keys:
        if data.get(key) not in (None, ""):
            return data[key]
    return None


def parse_index(record: dict) -> IndexIntraday | None:
    data = _data(record)
    topic = str((record.get("msg") or {}).get("topic") or "")
    code = topic.split(".", 1)[1].upper() if "." in topic else ""
    value = to_float(_first(data or {}, INDEX_VALUE_KEYS))
    if not data or not code or value is None or value <= 0:
        return None
    return IndexIntraday(
        index_code=code, ts=parse_ts(_first(data, INDEX_TIME_KEYS), recv_time(record)), value=value,
        pct=to_float(_first(data, INDEX_PCT_KEYS)),
        advances=to_int(_first(data, INDEX_ADV_KEYS)), declines=to_int(_first(data, INDEX_DEC_KEYS)),
    )


def cumulative_drop(previous: IntradayRoom, current: IntradayRoom) -> list[str]:
    """Các trường luỹ kế bị GIẢM so với bản tin trước của cùng mã (vi phạm giả định luỹ kế)."""
    fields = ("fbuy_vol", "fbuy_val", "fsell_vol", "fsell_val")
    return [f for f in fields if getattr(previous, f) is not None and getattr(current, f) is not None
            and getattr(current, f) < getattr(previous, f)]


def same_values(a: IntradayRoom, b: IntradayRoom) -> bool:
    fields = ("fbuy_vol", "fbuy_val", "fsell_vol", "fsell_val", "room_total", "room_left")
    return all(getattr(a, f) == getattr(b, f) for f in fields)
