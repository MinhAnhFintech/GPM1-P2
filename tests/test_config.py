from pathlib import Path

from src.core.config import DEFAULT_RECORDER_TOPICS, load_settings


def test_reads_environment_and_splits_topics(monkeypatch):
    monkeypatch.setenv("SSI_API_KEY", " k ")
    monkeypatch.setenv("SSI_API_SECRET", "s")
    monkeypatch.setenv("RECORDER_TOPICS", "room.FPT, market.flag ,")
    monkeypatch.setenv("DATA_DIR", "/tmp/ffr")
    s = load_settings(env_file=None)
    assert s.ssi_api_key == "k" and s.has_ssi_credentials
    assert s.recorder_topics == ("room.FPT", "market.flag")
    assert s.raw_dir == Path("/tmp/ffr") / "raw"


def test_defaults_without_credentials(monkeypatch):
    for name in ("SSI_API_KEY", "SSI_API_SECRET", "RECORDER_TOPICS", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    s = load_settings(env_file=None)
    assert not s.has_ssi_credentials
    assert s.recorder_topics == DEFAULT_RECORDER_TOPICS
    assert ":5434/foreign_flow" in s.database_url
