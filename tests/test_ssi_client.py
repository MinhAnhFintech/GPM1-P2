import json
from dataclasses import replace

import httpx
import pytest

from src.ssi.client import SSIClient, SSIError
from tests.conftest import Clock

T0 = 1_800_000_000.0


class FakeSSI:
    """Server SSI giả: ghi lại request, trả token đánh số A1, A2..."""

    def __init__(self, clock: Clock, data_responses=None):
        self.clock = clock
        self.requests: list[httpx.Request] = []
        self.data_responses = list(data_responses or [])
        self.issued = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path in ("/api/v3/auth/token", "/api/v3/auth/refresh"):
            self.issued += 1
            return httpx.Response(200, json={"accessToken": f"A{self.issued}", "refreshToken": f"R{self.issued}",
                                             "expiresAt": self.clock.t + 900})
        if self.data_responses:
            return self.data_responses.pop(0)
        return httpx.Response(200, json={"code": "200", "data": [1]})

    def paths(self) -> list[str]:
        return [r.url.path for r in self.requests]


def make_client(settings, server, clock, sleeps=None):
    return SSIClient(settings, transport=httpx.MockTransport(server), clock=clock,
                     sleep=(sleeps.append if sleeps is not None else lambda s: None))


def test_get_sends_bearer_token_and_browser_user_agent(settings):
    clock = Clock(T0)
    server = FakeSSI(clock)
    client = make_client(settings, server, clock)
    assert client.get("/api/v3/data/x") == {"code": "200", "data": [1]}
    auth, data = server.requests
    assert json.loads(auth.content) == {"apiKey": "key", "apiSecret": "secret"}
    assert data.headers["Authorization"] == "Bearer A1"
    assert all(r.headers["User-Agent"] == "UA-test" for r in server.requests)


def test_token_is_reused_then_refreshed_before_expiry(settings):
    clock = Clock(T0)
    server = FakeSSI(clock)
    client = make_client(settings, server, clock)
    client.get("/d")
    client.get("/d")
    assert server.paths().count("/api/v3/auth/token") == 1
    clock.t += 800  # còn 100 giây < TOKEN_SKEW
    client.get("/d")
    refresh = [r for r in server.requests if r.url.path == "/api/v3/auth/refresh"]
    assert len(refresh) == 1 and json.loads(refresh[0].content) == {"refreshToken": "R1"}
    assert server.requests[-1].headers["Authorization"] == "Bearer A2"


def test_failed_refresh_falls_back_to_new_token(settings):
    clock = Clock(T0)
    server = FakeSSI(clock)

    def handler(request):
        if request.url.path == "/api/v3/auth/refresh":
            server.requests.append(request)
            return httpx.Response(401, json={"msg": "refresh expired"})
        return server(request)

    client = SSIClient(settings, transport=httpx.MockTransport(handler), clock=clock, sleep=lambda s: None)
    client.access_token()
    clock.t += 890
    assert client.access_token() == "A2"
    assert server.paths() == ["/api/v3/auth/token", "/api/v3/auth/refresh", "/api/v3/auth/token"]


def test_retries_429_honouring_retry_after(settings):
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200, json={"ok": 1})])
    sleeps: list[float] = []
    client = make_client(settings, server, clock, sleeps)
    assert client.get("/d") == {"ok": 1}
    assert 3.0 in sleeps


def test_401_on_data_gets_a_new_token(settings):
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(401), httpx.Response(200, json={"ok": 1})])
    client = make_client(settings, server, clock)
    assert client.get("/d") == {"ok": 1}
    assert server.requests[-1].headers["Authorization"] == "Bearer A2"


def test_business_error_code_raises(settings):
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(200, json={"code": "400213", "msg": "sai định dạng ngày"})])
    with pytest.raises(SSIError, match="400213"):
        make_client(settings, server, clock).get("/d")


def test_204_returns_none(settings):
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(204)])
    assert make_client(settings, server, clock).get("/d") is None


def test_auth_failure_raises(settings):
    transport = httpx.MockTransport(lambda r: httpx.Response(401, json={"msg": "Invalid apiKey"}))
    client = SSIClient(settings, transport=transport, sleep=lambda s: None)
    with pytest.raises(SSIError, match="Invalid apiKey"):
        client.access_token()


def test_securities_params_and_list_or_wrapped_body(settings):
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(200, json=[{"symbol": "ACB"}]),
                             httpx.Response(200, json={"code": "200", "data": [{"symbol": "FPT"}, "rác"]})])
    client = make_client(settings, server, clock)
    assert client.securities(board="HOSE") == [{"symbol": "ACB"}]
    assert client.securities(index="VN30") == [{"symbol": "FPT"}]  # bỏ phần tử không phải dict
    data_calls = [r for r in server.requests if "/data/" in r.url.path]
    assert data_calls[0].url.params["board"] == "HOSE" and data_calls[1].url.params["index"] == "VN30"
    with pytest.raises(ValueError):
        client.securities(board="HOSE", index="VN30")


def test_securities_summary_follows_pages(settings, monkeypatch):
    monkeypatch.setattr("src.ssi.client.PAGE_SIZE", 2)
    clock = Clock(T0)
    pages = [httpx.Response(200, json={"code": "200", "pagesCount": 2, "data": [{"d": 1}, {"d": 2}]}),
             httpx.Response(200, json={"code": "200", "pagesCount": 2, "data": [{"d": 3}]})]
    server = FakeSSI(clock, pages)
    from datetime import date
    rows = make_client(settings, server, clock).securities_summary("fpt", date(2026, 11, 1), date(2026, 11, 6))
    assert rows == [{"d": 1}, {"d": 2}, {"d": 3}]
    calls = [r.url.params for r in server.requests if "/data/" in r.url.path]
    assert [c["pageIndex"] for c in calls] == ["1", "2"]
    assert calls[0]["symbol"] == "FPT" and calls[0]["from"] == "2026/11/01"


def test_index_summary_holiday_is_none(settings):
    from datetime import date
    clock = Clock(T0)
    server = FakeSSI(clock, [httpx.Response(200, json={"code": "200", "data": None}),
                             httpx.Response(200, json=[{"tradingDate": "2026/11/06", "indexValue": "1725.36"}])])
    client = make_client(settings, server, clock)
    assert client.index_summary("vnindex", date(2026, 11, 8)) is None
    assert client.index_summary("VNINDEX", date(2026, 11, 6))["indexValue"] == "1725.36"
    last = [r for r in server.requests if "/data/" in r.url.path][-1]
    assert last.url.params["index"] == "VNINDEX" and last.url.params["tradingDate"] == "2026/11/06"


def test_missing_credentials_raise(settings):
    with pytest.raises(SSIError, match="SSI_API_KEY"):
        SSIClient(replace(settings, ssi_api_key=""))
