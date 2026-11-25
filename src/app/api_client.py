"""Gọi backend FastAPI. Lỗi được đổi thành ApiError với thông điệp tiếng Việt để UI hiển thị."""
import os

import httpx

DEFAULT_TIMEOUT = 30.0


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.status, self.code = status, code


class ApiClient:
    def __init__(self, base_url: str | None = None, transport: httpx.BaseTransport | None = None):
        self.base_url = (base_url or os.getenv("API_URL", "http://localhost:8001")).rstrip("/")
        self._http = httpx.Client(base_url=self.base_url, timeout=DEFAULT_TIMEOUT, transport=transport)

    def get(self, path: str, **params):
        return self._request("GET", path, params=_clean(params)).json()

    def get_bytes(self, path: str, **params) -> bytes:
        """Tải file (ví dụ báo cáo PDF). Lỗi vẫn đổi thành ApiError như get()."""
        return self._request("GET", path, params=_clean(params)).content

    def post(self, path: str, body: dict | None = None):
        return self._request("POST", path, json=body or {}).json()

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TransportError as err:
            raise ApiError(f"Không kết nối được backend ở {self.base_url} ({type(err).__name__}). "
                           "Chạy: uvicorn src.api.main:app --port 8001") from err
        if response.status_code >= 400:
            try:
                error = response.json().get("error", {})
            except ValueError:
                error = {}
            raise ApiError(error.get("message") or f"HTTP {response.status_code}", response.status_code,
                           error.get("code", ""))
        return response


def _clean(params: dict) -> dict:
    return {k: v for k, v in params.items() if v is not None}
