"""Client REST chỉ đọc cho SSI Developer API v3 (https://api.ssi.com.vn).

- Xác thực: POST /api/v3/auth/token {apiKey, apiSecret} → accessToken (Bearer), refreshToken, expiresAt (epoch giây).
  Access token sống ~15 phút, refresh token ~8 giờ. Làm mới: POST /api/v3/auth/refresh {refreshToken}; refresh lỗi
  thì xin token mới. Token không kèm OTP chỉ đọc được dữ liệu thị trường, không đặt lệnh được.
- Tần suất: server công bố X-RateLimit-Limit 20; client giữ ≤ max_rps (mặc định 5/giây) và tôn trọng 429 Retry-After.
  Chỉ GET được tự thử lại (429/5xx/rớt mạng, lùi dần).
- Cổng SSI cắt kết nối ở tầng TLS nếu thiếu User-Agent kiểu trình duyệt (core.config.DEFAULT_SSI_USER_AGENT).
"""
import logging
import threading
import time
from datetime import date

import httpx

from src.core.config import Settings

log = logging.getLogger(__name__)

MAX_RETRIES = 4
RETRY_STATUSES = {429, 500, 502, 503, 504}
TOKEN_SKEW = 120.0          # giây: coi token là hết hạn sớm hơn chừng này
FALLBACK_TOKEN_TTL = 600.0  # giây: dùng khi server không trả expiresAt
DATE_FORMAT = "%Y/%m/%d"
PAGE_SIZE = 1000
MAX_PAGES = 50


class SSIError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"SSI {status}: {message[:300]}")
        self.status = status


class SSIClient:
    def __init__(self, settings: Settings, max_rps: float = 5.0, timeout: float = 15.0,
                 transport: httpx.BaseTransport | None = None, sleep=time.sleep, clock=time.time):
        if not settings.has_ssi_credentials:
            raise SSIError(0, "Thiếu SSI_API_KEY hoặc SSI_API_SECRET trong .env")
        self._key, self._secret = settings.ssi_api_key, settings.ssi_api_secret
        self._http = httpx.Client(
            base_url=settings.ssi_api_url, timeout=timeout, transport=transport,
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": settings.ssi_user_agent},
        )
        self._min_interval = 1.0 / max_rps
        self._last_request = 0.0
        self._rate_lock, self._token_lock = threading.Lock(), threading.Lock()
        self._sleep, self._clock = sleep, clock
        self._token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at = 0.0

    # ------------------------------------------------------------------ token
    def access_token(self, force: bool = False) -> str:
        """Token còn hạn (tự làm mới nếu sắp hết). Dùng chung cho REST và WebSocket."""
        with self._token_lock:
            if not force and self._token and self._clock() < self._expires_at - TOKEN_SKEW:
                return self._token
            if self._refresh_token and not force:
                try:
                    return self._request_token("/api/v3/auth/refresh", {"refreshToken": self._refresh_token})
                except SSIError as err:
                    log.info("Làm mới token SSI thất bại (%s), xin token mới", err)
            return self._request_token("/api/v3/auth/token", {"apiKey": self._key, "apiSecret": self._secret})

    def token_expires_at(self) -> float:
        return self._expires_at

    def _request_token(self, path: str, payload: dict) -> str:
        try:
            response = self._http.post(path, json=payload)
        except httpx.TransportError as err:
            raise SSIError(0, f"lỗi mạng khi xin token: {err}") from err
        body = _json(response)
        if response.status_code != 200 or not isinstance(body, dict) or not body.get("accessToken"):
            message = (body.get("msg") or body.get("message")) if isinstance(body, dict) else response.text
            raise SSIError(response.status_code, f"xin token thất bại: {message}")
        self._token = body["accessToken"]
        self._refresh_token = body.get("refreshToken") or self._refresh_token
        expires_at = float(body.get("expiresAt") or 0)
        if expires_at > 1e12:  # phòng trường hợp server trả mili-giây
            expires_at /= 1000
        self._expires_at = expires_at or self._clock() + FALLBACK_TOKEN_TTL
        return self._token

    def _invalidate_token(self) -> None:
        with self._token_lock:
            self._token, self._expires_at = None, 0.0

    # ------------------------------------------------------------------ GET
    def _throttle(self) -> None:
        with self._rate_lock:
            wait = self._min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
            self._last_request = self._clock()

    def get(self, path: str, params: dict | None = None):
        """GET có xác thực. Trả JSON đã parse, hoặc None nếu server trả 204 (không có dữ liệu)."""
        for attempt in range(MAX_RETRIES + 1):
            last_attempt = attempt == MAX_RETRIES
            self._throttle()
            headers = {"Authorization": f"Bearer {self.access_token()}"}
            try:
                response = self._http.get(path, params=params, headers=headers)
            except httpx.TransportError as err:
                if last_attempt:
                    raise SSIError(0, f"lỗi mạng: {err}") from err
                log.warning("GET %s lỗi mạng (%s), thử lại", path, err)
                self._sleep(2 ** attempt)
                continue
            if response.status_code == 401 and not last_attempt:
                self._invalidate_token()  # token bị từ chối: vòng sau làm mới hoặc xin lại
                continue
            if response.status_code in RETRY_STATUSES and not last_attempt:
                wait = _retry_after(response) or 2 ** attempt
                log.warning("GET %s HTTP %s, thử lại sau %.0f giây", path, response.status_code, wait)
                self._sleep(wait)
                continue
            if response.status_code == 204:
                return None
            if response.status_code >= 400:
                raise SSIError(response.status_code, response.text)
            body = _json(response)
            if isinstance(body, dict) and str(body.get("code", "200")) not in {"200", "204"}:
                raise SSIError(response.status_code, f"code {body.get('code')}: {body.get('msg') or body.get('message')}")
            return body
        raise SSIError(0, "hết số lần thử")

    # ------------------------------------------------------------------ dữ liệu (đã thử thật 07/11/2026)
    def securities(self, board: str | None = None, index: str | None = None) -> list[dict]:
        """Danh sách mã theo sàn (board="HOSE", ~800 mã gồm cả chứng quyền/ETF) hoặc theo rổ (index="VN30").
        Chỉ truyền MỘT trong hai, nếu không server trả 504208. Có icbCode/icbName (ngành ICB cấp 4)."""
        if (board is None) == (index is None):
            raise ValueError("truyền đúng một trong board hoặc index")
        params = {"board": board} if board else {"index": index}
        return _rows(self.get("/api/v3/data/securitiesByBoard", params))

    def securities_summary(self, symbol: str, start: date, end: date) -> list[dict]:
        """Tóm tắt từng phiên trong [start, end], mọi trang (lịch sử có từ 2024). Có khối ngoại, room, thoả thuận."""
        rows: list[dict] = []
        for page in range(1, MAX_PAGES + 1):
            body = self.get("/api/v3/data/securitiesSummary", {
                "symbol": symbol.upper(), "from": start.strftime(DATE_FORMAT), "to": end.strftime(DATE_FORMAT),
                "pageIndex": page, "pageSize": PAGE_SIZE,
            })
            data = _rows(body)
            rows.extend(data)
            pages = int(body.get("pagesCount") or 1) if isinstance(body, dict) else 1
            if page >= pages or len(data) < PAGE_SIZE:
                break
        return rows

    def index_summary(self, index: str, day: date) -> dict | None:
        """Tóm tắt MỘT phiên của chỉ số (server bỏ qua from/to, chỉ nhận tradingDate). Ngày nghỉ → None."""
        rows = _rows(self.get("/api/v3/data/indexSummary", {"index": index.upper(),
                                                            "tradingDate": day.strftime(DATE_FORMAT)}))
        return rows[0] if rows else None

    def close(self) -> None:
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def _rows(body) -> list[dict]:
    """Server trả khi thì list, khi thì {"data": list}, ngày nghỉ thì null."""
    data = body.get("data") if isinstance(body, dict) else body
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def _json(response: httpx.Response):
    try:
        return response.json()
    except ValueError:
        return None


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers.get("Retry-After", ""))
    except ValueError:
        return None
