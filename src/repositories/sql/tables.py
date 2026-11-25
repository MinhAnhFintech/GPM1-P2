"""Schema DB theo mục 2.1 của kế hoạch.

Đơn vị: tiền tính bằng đồng (BIGINT), khối lượng tính bằng cổ phiếu (BIGINT). Thời gian lưu TIMESTAMPTZ.
JSON dùng JSONB trên Postgres, JSON thường trên SQLite (test).
"""
from sqlalchemy import (JSON, BigInteger, Boolean, Column, Date, DateTime, Float, Index, Integer, MetaData, String,
                        Table, Text, func)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()

JSONType = JSON().with_variant(JSONB(), "postgresql")
TS = DateTime(timezone=True)


def _foreign_flow_columns() -> list[Column]:
    return [
        Column("fbuy_vol", BigInteger),
        Column("fbuy_val", BigInteger),
        Column("fsell_vol", BigInteger),
        Column("fsell_val", BigInteger),
    ]


securities = Table(
    "securities", metadata,
    Column("symbol", String(10), primary_key=True),
    Column("board", String(10), nullable=False),
    Column("type", String(20), nullable=False),
    Column("name", String(300)),
    Column("icb_code", String(10)),
    Column("icb_name", String(200)),
    Column("sector", String(100)),
    Column("in_vn30", Boolean, nullable=False, default=False),
    Column("listed_share", BigInteger),
)

daily_foreign = Table(
    "daily_foreign", metadata,
    Column("date", Date, primary_key=True),
    Column("symbol", String(10), primary_key=True),
    Column("close_adj", Float),
    Column("pct_change", Float),
    Column("match_vol", BigInteger),
    Column("match_val", BigInteger),
    *_foreign_flow_columns(),
    Column("deal_vol", BigInteger),      # thoả thuận, mọi nhà đầu tư (SSI không tách phần khối ngoại)
    Column("deal_val", BigInteger),
    Column("room_total", BigInteger),
    Column("room_left", BigInteger),
    Index("ix_daily_foreign_symbol_date", "symbol", "date"),
)

intraday_room = Table(
    "intraday_room", metadata,
    Column("symbol", String(10), primary_key=True),
    Column("ts", TS, primary_key=True),
    *_foreign_flow_columns(),            # luỹ kế trong phiên
    Column("room_total", BigInteger),
    Column("room_left", BigInteger),
    Column("session_flag", String(10)),
    Column("source", String(20)),        # NULL = bộ ghi SSI WebSocket; khác = nhập ngoài (scripts.import_sqlite)
)

index_daily = Table(
    "index_daily", metadata,
    Column("index_code", String(20), primary_key=True),
    Column("date", Date, primary_key=True),
    Column("close", Float),
    Column("pct", Float),
    Column("advances", Integer),
    Column("declines", Integer),
    Column("unchanged", Integer),
    Column("foreign_net_val", BigInteger),
    Column("prop_net_val", BigInteger),
)

index_intraday = Table(
    "index_intraday", metadata,
    Column("index_code", String(20), primary_key=True),
    Column("ts", TS, primary_key=True),
    Column("value", Float),
    Column("pct", Float),
    Column("advances", Integer),
    Column("declines", Integer),
    Column("session_flag", String(10)),
)

alerts = Table(
    "alerts", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("date", Date, nullable=False),
    Column("symbol", String(10), nullable=False),
    Column("level", String(10), nullable=False),    # high | medium | low
    Column("source", String(20), nullable=False),   # zscore | rule | iforest
    Column("direction", String(4), nullable=False),  # buy | sell
    Column("score", Float),
    Column("reasons_json", JSONType, nullable=False, default=list),
    Column("pt_dominated", Boolean, nullable=False, default=False),
    Column("created_at", TS, nullable=False, server_default=func.now()),
    Index("ix_alerts_date_level", "date", "level"),
)

model_runs = Table(
    "model_runs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("trained_at", TS, nullable=False),
    Column("params_json", JSONType, nullable=False, default=dict),
    Column("metrics_json", JSONType, nullable=False, default=dict),
    Column("path", String(500)),
)

connection_log = Table(
    "connection_log", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ts", TS, nullable=False),
    Column("kind", String(30), nullable=False),
    Column("detail", Text),
    Index("ix_connection_log_ts", "ts"),
)
