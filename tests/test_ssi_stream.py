import asyncio
import json

from websockets.exceptions import ConnectionClosedOK

from src.ssi.client import SSIError
from src.ssi.stream import MAX_FRAME_BYTES, MarketStream, subscribe_frames
from tests.conftest import Clock

ROOM_FPT = {"channel": "DATA", "topic": "room.VN30@*", "data": {"s": "FPT"}}
ROOM_VNM = {"channel": "DATA", "topic": "room.VN30@*", "data": {"s": "VNM"}}


class FakeWS:
    """WebSocket giả. Hết bản tin thì server đóng kết nối, hoặc im lặng mãi nếu hang=True."""

    def __init__(self, incoming, hang=False):
        self.incoming = list(incoming)
        self.hang = hang
        self.sent: list[dict] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def send(self, data):
        self.sent.append(json.loads(data))

    async def recv(self):
        if self.incoming:
            item = self.incoming.pop(0)
            return item if isinstance(item, str) else json.dumps(item)
        if self.hang:
            await asyncio.Event().wait()
        raise ConnectionClosedOK(None, None)


class FakeConnect:
    def __init__(self, sessions):
        self.sessions = list(sessions)
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if not self.sessions:
            raise OSError("hết phiên giả")
        return self.sessions.pop(0)


async def _no_sleep(_):
    await asyncio.sleep(0)


def make_stream(sessions, token_provider=lambda force: "tok", token_expiry=lambda: 0.0, clock=None, idle_tick=30.0):
    events: list[tuple[str, str]] = []
    connect = FakeConnect(sessions)
    stream = MarketStream("wss://s.test/ws", "UA-test", ["room.VN30@*", "market.flag"], token_provider,
                          token_expiry, lambda k, d: events.append((k, d)), idle_tick=idle_tick, connect=connect,
                          clock=clock or Clock(0.0), sleep=_no_sleep)
    return stream, connect, events


def take(stream: MarketStream, n: int) -> list[dict]:
    async def run():
        out = []
        gen = stream.messages()
        async for msg in gen:
            out.append(msg)
            if len(out) == n:
                await gen.aclose()
                return out
    return asyncio.run(run())


def test_subscribe_frames_stay_under_limit_and_keep_all_topics():
    topics = [f"room.SYM{i:04d}" for i in range(600)]
    frames = subscribe_frames(topics)
    assert len(frames) > 1
    assert all(len(json.dumps(f).encode()) <= MAX_FRAME_BYTES for f in frames)
    assert [t for f in frames for t in f["topics"]] == topics


def test_subscribes_answers_ping_and_yields_data():
    ws = FakeWS([{"method": "PING", "channel": "HEARTBEAT", "time": 123},
                 {"method": "SUBSCRIBE", "channel": "DATA", "status": "success", "message": "ok"},
                 ROOM_FPT, "không phải json", ROOM_VNM])
    stream, connect, events = make_stream([ws])
    assert take(stream, 2) == [ROOM_FPT, ROOM_VNM]
    url, kwargs = connect.calls[0]
    assert kwargs["additional_headers"] == {"Authorization": "Bearer tok", "User-Agent": "UA-test"}
    assert ws.sent[0] == {"method": "SUBSCRIBE", "channel": "DATA", "topics": ["room.VN30@*", "market.flag"]}
    assert {"method": "PONG", "channel": "HEARTBEAT", "time": 123} in ws.sent
    kinds = [k for k, _ in events]
    assert kinds[:3] == ["connected", "heartbeat", "subscribe_ack"]


def test_subscribe_error_is_reported():
    ws = FakeWS([{"method": "SUBSCRIBE", "status": "error", "message": "topic không hợp lệ"}, ROOM_FPT])
    stream, _, events = make_stream([ws])
    take(stream, 1)
    assert any(k == "server_error" and "topic không hợp lệ" in d for k, d in events)


def test_reconnects_after_server_closes():
    stream, connect, events = make_stream([FakeWS([]), FakeWS([ROOM_FPT])])
    assert take(stream, 1) == [ROOM_FPT]
    assert len(connect.calls) == 2
    assert [k for k, _ in events] == ["connected", "disconnected", "connected"]


def test_survives_token_errors():
    calls = []

    def provider(force):
        calls.append(force)
        if len(calls) == 1:
            raise SSIError(0, "mất mạng")
        return "tok"

    stream, _, events = make_stream([FakeWS([ROOM_FPT])], token_provider=provider)
    assert take(stream, 1) == [ROOM_FPT]
    assert events[0][0] == "disconnected" and "mất mạng" in events[0][1]


def test_handshake_401_forces_fresh_token():
    from websockets.exceptions import InvalidStatus

    class FakeResponse:
        status_code = 401

    calls = []

    def provider(force):
        calls.append(force)
        return "tok"

    sessions = [InvalidStatus(FakeResponse()), FakeWS([ROOM_FPT])]

    class Connect(FakeConnect):
        def __call__(self, url, **kwargs):
            item = self.sessions.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

    events: list = []
    stream = MarketStream("wss://s.test/ws", "UA", ["room.VN30@*"], provider, on_event=lambda k, d: events.append(k),
                          connect=Connect(sessions), clock=Clock(0.0), sleep=_no_sleep)
    assert take(stream, 1) == [ROOM_FPT]
    assert calls == [False, True]  # lần 2 xin token mới vì server từ chối token cũ
    assert events[0] == "disconnected"


def test_silent_connection_still_reports_heartbeat():
    """Ngoài giờ SSI không gửi gì: vẫn phải báo heartbeat để /health biết kết nối còn mở."""
    stream, _, events = make_stream([FakeWS([], hang=True)], idle_tick=0.01)

    async def run():
        gen = stream.messages()
        task = asyncio.ensure_future(gen.__anext__())
        await asyncio.sleep(0.1)
        task.cancel()

    asyncio.run(run())
    assert [k for k, _ in events].count("heartbeat") >= 3


def test_token_is_renewed_even_without_messages():
    """Lỗi thật 07/11/2026: không có bản tin thì không bao giờ kiểm tra hạn token."""
    clock = Clock(1000.0)
    tokens = iter(["t1", "t2"])
    expiries = iter([clock.t + 10, clock.t + 900])  # token 1 còn 10 giây (< TOKEN_RENEW_BEFORE), token 2 còn 15 phút
    stream, connect, events = make_stream(
        [FakeWS([], hang=True), FakeWS([ROOM_FPT], hang=True)],
        token_provider=lambda force: next(tokens),
        token_expiry=lambda: next(expiries),
        clock=clock,
    )
    assert take(stream, 1) == [ROOM_FPT]
    assert [c[1]["additional_headers"]["Authorization"] for c in connect.calls] == ["Bearer t1", "Bearer t2"]
    assert [k for k, _ in events][:3] == ["connected", "heartbeat", "token_renew"]
