from datetime import date

from sqlalchemy import inspect

from src.domain.models import DailyForeign, IndexDaily, Security
from src.repositories.sql.daily_foreign import SqlDailyForeignRepository
from src.repositories.sql.db import create_schema, make_engine, ping
from src.repositories.sql.index import SqlIndexRepository
from src.repositories.sql.securities import SqlSecurityRepository

EXPECTED = {"securities", "daily_foreign", "intraday_room", "index_daily", "index_intraday", "alerts", "model_runs",
            "connection_log"}


def sqlite_engine():
    engine = make_engine("sqlite://")
    create_schema(engine)
    return engine


def test_schema_creates_all_tables_and_is_idempotent():
    engine = make_engine("sqlite://")
    assert set(create_schema(engine)) == EXPECTED
    create_schema(engine)
    assert set(inspect(engine).get_table_names()) == EXPECTED
    assert ping(engine)


def test_daily_upsert_is_idempotent_and_updates():
    repo = SqlDailyForeignRepository(sqlite_engine())
    assert repo.latest_date() is None
    rows = [DailyForeign(date=date(2026, 11, 5), symbol="FPT", fbuy_val=10),
            DailyForeign(date=date(2026, 11, 6), symbol="FPT", fbuy_val=20),
            DailyForeign(date=date(2026, 11, 6), symbol="ACB", fbuy_val=30)]
    repo.upsert_many(rows)
    repo.upsert_many([DailyForeign(date=date(2026, 11, 6), symbol="FPT", fbuy_val=99)])
    got = repo.get_range(None, date(2026, 11, 1), date(2026, 11, 30))
    assert [(r.symbol, r.date.day, r.fbuy_val) for r in got] == [("ACB", 6, 30), ("FPT", 5, 10), ("FPT", 6, 99)]
    assert [r.symbol for r in repo.get_range(["fpt"], date(2026, 11, 6), date(2026, 11, 6))] == ["FPT"]
    assert repo.latest_date() == date(2026, 11, 6)


def test_securities_repo_counts_inserted_and_updated():
    repo = SqlSecurityRepository(sqlite_engine())
    assert repo.upsert_many([Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
                             Security("HPG", "HOSE", "stock")]) == (2, 0)
    assert repo.upsert_many([Security("FPT", "HOSE", "stock", sector="Công nghệ", in_vn30=True),
                             Security("VNM", "HOSE", "stock")]) == (1, 1)
    assert [s.symbol for s in repo.list(in_vn30=True)] == ["FPT"]
    assert repo.get("fpt").sector == "Công nghệ" and repo.get("XXX") is None


def test_index_repo_latest_before():
    repo = SqlIndexRepository(sqlite_engine())
    repo.upsert_daily([IndexDaily("VNINDEX", date(2026, 11, 5), 1740.73), IndexDaily("VNINDEX", date(2026, 11, 6), 1725.36),
                       IndexDaily("VN30", date(2026, 11, 6), 1846.39)])
    assert repo.latest_before("VNINDEX", date(2026, 11, 6)).close == 1740.73
    assert repo.latest_before("VNINDEX", date(2026, 11, 5)) is None
    assert [r.date.day for r in repo.get_range("vnindex", date(2026, 11, 1), date(2026, 11, 30))] == [5, 6]
