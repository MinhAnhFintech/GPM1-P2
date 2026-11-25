import pytest

from src.core.config import Settings


class Clock:
    """Đồng hồ giả: gọi như hàm, chỉnh .t để tua thời gian."""

    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        database_url="sqlite://",
        api_url="http://api.test",
        ssi_api_key="key",
        ssi_api_secret="secret",
        ssi_api_url="https://ssi.test",
        ssi_stream_url="wss://stream.test/ws/v3",
        ssi_user_agent="UA-test",
        data_dir=tmp_path,
        recorder_topics=("room.VN30@*", "market.flag"),
        log_level="INFO",
    )
