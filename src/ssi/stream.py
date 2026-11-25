"""Client WebSocket chỉ đọc cho dữ liệu thị trường SSI Developer API v3.

Giao thức:
- wss://stream.ssi.com.vn/ws/v3, header Authorization: Bearer <accessToken> và User-Agent kiểu trình duyệt.
- Đăng ký: {"method": "SUBSCRIBE", "channel": "DATA", "topics": [...]}. Server bỏ frame > 4.096 byte nên danh sách
  topic dài được tách thành nhiều frame. Server trả ack {"method", "channel", "status", "message"}.
- Bản tin dữ liệu: {"channel": "DATA", "topic": "...", "data": ...}.
- Server gửi {"method": "PING", "channel": "HEARTBEAT", "time": ...}; client PHẢI trả PONG cùng định dạng.
- Không gộp nhiều mã bằng "-" trong một topic: server hiểu "quote.ACB-BID" là KHOẢNG mã theo thứ tự chữ cái.

Kết nối lại: rớt mạng/server đóng → chờ lùi dần 1..60 giây, xin token và đăng ký lại toàn bộ topic. Server không tự
đóng khi token hết hạn, nên client chủ động kết nối lại ngay trước hạn token (~15 phút một lần). Vòng lặp không bao giờ
tự dừng: bộ ghi phải sống qua mọi lỗi mạng/xác thực, lỗi được báo qua on_event.

Ngoài giờ giao dịch SSI KHÔNG gửi PING (đã thấy 07/11/2026: 37 phút im lặng), nên client không chờ bản tin vô hạn:
cứ tối đa idle_tick giây lại tỉnh dậy để kiểm tra hạn token và báo "heartbeat" (kết nối còn mở; thư viện websockets
tự ping tầng giao thức mỗi 20 giây và đóng kết nối nếu server không trả lời).
"""
import asyncio
import json
import logging
import time
from typing import AsyncIterator, Callable

from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException

from src.ssi.client import SSIError

log = logging.getLogger(__name__)

MAX_FRAME_BYTES = 4096
HANDSHAKE_TIMEOUT = 30.0
MAX_BACKOFF = 60.0
TOKEN_RENEW_BEFORE = 30.0  # giây
IDLE_TICK = 30.0           # giây tối đa giữa hai lần tỉnh dậy khi không có bản tin
AUTH_STATUSES = {401, 403}

EventHandler = Callable[[str, str], None]


def subscribe_frames(topics: list[str], method: str = "SUBSCRIBE") -> list[dict]:
    """Tách yêu cầu thành nhiều frame, mỗi frame JSON ≤ MAX_FRAME_BYTES."""
    frames, current = [], []
    for topic in topics:
        trial = {"method": method, "channel": "DATA", "topics": current + [topic]}
        if current and len(json.dumps(trial).encode()) > MAX_FRAME_BYTES:
            frames.append({"method": method, "channel": "DATA", "topics": current})
            current = []
        current.append(topic)
    if current:
        frames.append({"method": method, "channel": "DATA", "topics": current})
    return frames


class MarketStream:
    def __init__(self, url: str, user_agent: str, topics: list[str],
                 token_provider: Callable[[bool], str],
                 token_expiry: Callable[[], float] = lambda: 0.0,
                 on_event: EventHandler = lambda kind, detail: None,
                 min_backoff: float = 1.0, idle_tick: float = IDLE_TICK,
                 connect=ws_connect, clock=time.time, sleep=asyncio.sleep):
        self._url, self._user_agent, self._topics = url, user_agent, list(topics)
        self._token_provider, self._token_expiry = token_provider, token_expiry
        self._on_event = on_event
        self._min_backoff, self._idle_tick = min_backoff, idle_tick
        self._connect, self._clock, self._sleep = connect, clock, sleep

    async def messages(self) -> AsyncIterator[dict]:
        """Các bản tin dữ liệu (có `topic` và `data`). Tự kết nối lại, không bao giờ tự dừng."""
        backoff, force_token = self._min_backoff, False
        while True:
            renew = False
            try:
                token = await asyncio.to_thread(self._token_provider, force_token)
                headers = {"Authorization": f"Bearer {token}", "User-Agent": self._user_agent}
                async with self._connect(self._url, additional_headers=headers,
                                         open_timeout=HANDSHAKE_TIMEOUT, max_size=2 ** 22) as ws:
                    for frame in subscribe_frames(self._topics):
                        await ws.send(json.dumps(frame))
                    self._on_event("connected", f"{len(self._topics)} topic: {', '.join(self._topics)}")
                    backoff, force_token = self._min_backoff, False
                    renew_at = self._token_expiry() - TOKEN_RENEW_BEFORE
                    while not renew:
                        wait = self._idle_tick
                        if renew_at > 0:
                            wait = max(0.0, min(wait, renew_at - self._clock()))
                        try:
                            raw = await asyncio.wait_for(ws.recv(), wait)
                        except TimeoutError:
                            self._on_event("heartbeat", "")  # im lặng nhưng kết nối còn mở
                        else:
                            msg = _decode(raw)
                            if msg is None:
                                pass
                            elif msg.get("method") == "PING":
                                await ws.send(json.dumps({"method": "PONG", "channel": "HEARTBEAT",
                                                          "time": msg.get("time")}))
                                self._on_event("heartbeat", "")
                            elif "topic" in msg and "data" in msg:
                                yield msg
                            else:
                                self._handle_control(msg)
                        if renew_at > 0 and self._clock() >= renew_at:
                            self._on_event("token_renew", "kết nối lại với token mới trước khi hết hạn")
                            renew = True
                continue  # chỉ tới đây khi cần làm mới token; mọi kiểu ngắt kết nối đi qua except bên dưới
            except InvalidStatus as err:
                status = err.response.status_code
                self._on_event("disconnected", f"handshake HTTP {status}")
                force_token = status in AUTH_STATUSES
            except SSIError as err:
                self._on_event("disconnected", f"không lấy được token: {err}")
            except ConnectionClosed as err:
                self._on_event("disconnected", f"server đóng kết nối: {err}")
            except (WebSocketException, OSError, TimeoutError) as err:
                self._on_event("disconnected", f"{type(err).__name__}: {err}")
            log.info("Kết nối lại sau %.0f giây", backoff)
            await self._sleep(backoff)
            backoff = min(backoff * 2, MAX_BACKOFF)

    def _handle_control(self, msg: dict) -> None:
        if "status" in msg:  # ack của SUBSCRIBE
            kind = "server_error" if str(msg.get("status")).lower() == "error" else "subscribe_ack"
            self._on_event(kind, json.dumps(msg, ensure_ascii=False))
        elif "code" in msg and ("msg" in msg or "message" in msg):
            self._on_event("server_error", f"{msg.get('code')}: {msg.get('msg') or msg.get('message')}")
        else:
            self._on_event("control", json.dumps(msg, ensure_ascii=False)[:500])


def _decode(raw) -> dict | None:
    try:
        msg = json.loads(raw)
    except (TypeError, ValueError):
        log.warning("Bỏ frame không phải JSON (%d byte)", len(raw or ""))
        return None
    return msg if isinstance(msg, dict) else None
