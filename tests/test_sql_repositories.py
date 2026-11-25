"""Repository SQL chạy trên SQLite (cùng tầng SQLAlchemy với Postgres)."""
from datetime import date, datetime, timedelta

from src.core.config import VN_TZ
from src.domain.models import Alert, IndexIntraday
from src.repositories.sql.alerts import SqlAlertRepository
from src.repositories.sql.db import create_schema, make_engine
from src.repositories.sql.intraday import SqlIndexIntradayRepository
from src.repositories.sql.model_runs import SqlModelRunRepository

D = date(2026, 11, 6)


def engine():
    e = make_engine("sqlite://")
    create_schema(e)
    return e


def alert(symbol, level, source="zscore", score=None, day=D):
    return Alert(date=day, symbol=symbol, level=level, source=source, direction="buy", score=score,
                 reasons=[{"indicator": "zscore", "value": 3.1, "threshold": 2, "level": level, "text": "lý do"}])


def test_alert_replace_range_only_touches_given_sources_and_dates():
    repo = SqlAlertRepository(engine())
    repo.replace_range(D, D, ["zscore", "rule"], [alert("FPT", "high", score=4.0), alert("ACB", "low", "rule")])
    repo.replace_range(D, D, ["iforest"], [alert("VNM", "high", "iforest", 0.7)])
    repo.replace_range(D - timedelta(days=1), D - timedelta(days=1), ["zscore"], [alert("FPT", "medium",
                                                                                    day=D - timedelta(days=1))])
    repo.replace_range(D, D, ["zscore", "rule"], [alert("FPT", "high", score=4.0)])  # chạy lại: ACB biến mất
    got = repo.query(D, D)
    assert sorted((a.symbol, a.source) for a in got) == [("FPT", "zscore"), ("VNM", "iforest")]
    assert repo.latest_date() == D
    assert got[0].reasons[0]["text"] == "lý do" and got[0].id is not None


def test_alert_query_orders_by_date_level_score_and_filters():
    repo = SqlAlertRepository(engine())
    repo.replace_range(D - timedelta(days=1), D, ["zscore", "rule"], [
        alert("AAA", "low", "rule"), alert("BBB", "high", score=3.2), alert("CCC", "high", score=5.0),
        alert("DDD", "medium", score=None), alert("EEE", "high", day=D - timedelta(days=1), score=9.9)])
    ordered = [a.symbol for a in repo.query(D - timedelta(days=1), D)]
    assert ordered == ["CCC", "BBB", "DDD", "AAA", "EEE"]  # ngày mới trước, high trước, score lớn trước
    assert [a.symbol for a in repo.query(D, D, levels=["high"])] == ["CCC", "BBB"]
    assert [a.symbol for a in repo.query(D, D, symbols=["aaa"])] == ["AAA"]


def test_model_runs_save_get_latest():
    repo = SqlModelRunRepository(engine())
    assert repo.latest() is None
    at = datetime(2026, 11, 8, 16, 0, tzinfo=VN_TZ)
    first = repo.save(at, {"seed": 1}, {"iforest": {"lift": 2.0}}, "a.joblib")
    second = repo.save(at, {"seed": 2}, {}, "b.joblib")
    assert second > first
    assert repo.get(first)["params"] == {"seed": 1} and repo.get(first)["metrics"]["iforest"]["lift"] == 2.0
    assert repo.latest()["path"] == "b.joblib"
    assert repo.get(999) is None


def test_index_intraday_latest_of_day():
    repo = SqlIndexIntradayRepository(engine())
    t = datetime(2026, 11, 9, 9, 30, tzinfo=VN_TZ)
    repo.upsert_many([IndexIntraday("VNINDEX", t, 1730.0), IndexIntraday("VNINDEX", t + timedelta(hours=1), 1735.5),
                      IndexIntraday("VN30", t, 1850.0)])
    repo.upsert_many([IndexIntraday("VNINDEX", t + timedelta(hours=1), 1736.0)])  # cùng ts → cập nhật
    latest = repo.latest("vnindex", date(2026, 11, 9))
    assert latest.value == 1736.0 and latest.ts.tzinfo is not None
    assert repo.latest("VNINDEX", date(2026, 11, 10)) is None
