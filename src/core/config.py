"""Cấu hình đọc từ biến môi trường và file .env ở gốc repo.

load_dotenv không ghi đè biến đã có, nên biến môi trường thật (ví dụ của Docker Compose) luôn thắng .env.
"""
import os
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

DEFAULT_DATABASE_URL = "postgresql+psycopg://foreign_flow:foreign_flow@localhost:5434/foreign_flow"
# Cổng SSI cắt kết nối ở tầng TLS nếu thiếu User-Agent kiểu trình duyệt (chuỗi giống SDK chính thức ssi-sdk).
DEFAULT_SSI_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
# Bộ ghi thô GD 0: room khối ngoại VN30, chỉ số VNINDEX, cờ phiên. Đổi bằng RECORDER_TOPICS (phân cách bằng dấu phẩy).
DEFAULT_RECORDER_TOPICS = ("room.VN30@*", "indexsummary.VNINDEX", "market.flag")


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_url: str
    ssi_api_key: str
    ssi_api_secret: str
    ssi_api_url: str
    ssi_stream_url: str
    ssi_user_agent: str
    data_dir: Path
    recorder_topics: tuple[str, ...]
    log_level: str
    model_dir: Path = ROOT / "models"   # mô hình đã huấn luyện (joblib), không commit

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def has_ssi_credentials(self) -> bool:
        return bool(self.ssi_api_key and self.ssi_api_secret)


def load_settings(env_file: Path | None = ROOT / ".env") -> Settings:
    if env_file is not None:
        load_dotenv(env_file)
    env = os.getenv
    return Settings(
        database_url=env("DATABASE_URL", DEFAULT_DATABASE_URL),
        api_url=env("API_URL", "http://localhost:8001").rstrip("/"),
        ssi_api_key=env("SSI_API_KEY", "").strip(),
        ssi_api_secret=env("SSI_API_SECRET", "").strip(),
        ssi_api_url=env("SSI_API_URL", "https://api.ssi.com.vn").rstrip("/"),
        ssi_stream_url=env("SSI_STREAM_URL", "wss://stream.ssi.com.vn/ws/v3"),
        ssi_user_agent=env("SSI_USER_AGENT", DEFAULT_SSI_USER_AGENT),
        data_dir=Path(env("DATA_DIR", str(ROOT / "data"))),
        recorder_topics=_split_topics(env("RECORDER_TOPICS")),
        log_level=env("LOG_LEVEL", "INFO"),
        model_dir=Path(env("MODEL_DIR", str(ROOT / "models"))),
    )


@lru_cache
def get_settings() -> Settings:
    return load_settings()


def now_vn() -> datetime:
    return datetime.now(VN_TZ)


def _split_topics(value: str | None) -> tuple[str, ...]:
    topics = tuple(t.strip() for t in (value or "").split(",") if t.strip())
    return topics or DEFAULT_RECORDER_TOPICS
