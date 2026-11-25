"""Engine và kiểm tra kết nối DB."""
from sqlalchemy import Connection, Engine, create_engine, inspect, text

from src.repositories.sql.tables import metadata


def make_engine(url: str) -> Engine:
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("postgresql"):
        kwargs["connect_args"] = {"connect_timeout": 5}
    return create_engine(url, **kwargs)


def ping(engine: Engine) -> bool:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


SCHEMA_LOCK = 0x46465232  # khoá tư vấn Postgres ("FFR2"): các dịch vụ khởi động cùng lúc tạo bảng lần lượt


def create_schema(engine: Engine) -> list[str]:
    """Tạo các bảng còn thiếu và thêm các cột MỚI cho phép NULL vào bảng đã có (không xoá/đổi cột nào).
    Trả danh sách tên bảng. An toàn khi nhiều tiến trình gọi cùng lúc trên DB trống (lần đầu triển khai: processor,
    daily, backfill cùng tạo bảng → trước đây lỗi UniqueViolation pg_type_typname_nsp_index)."""
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": SCHEMA_LOCK})
        metadata.create_all(conn)
        _add_missing_columns(conn)
    return sorted(metadata.tables)


def add_missing_columns(engine: Engine) -> list[str]:
    """ALTER TABLE ... ADD COLUMN cho cột có trong tables.py mà DB chưa có (chỉ cột nullable, không khoá).
    Thay cho migration ở những thay đổi chỉ thêm cột. Trả danh sách "bảng.cột" đã thêm."""
    with engine.begin() as conn:
        return _add_missing_columns(conn)


def _add_missing_columns(conn: Connection) -> list[str]:
    inspector = inspect(conn)
    added = []
    for table in metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        have = {c["name"] for c in inspector.get_columns(table.name)}
        for col in table.columns:
            if col.name in have or col.primary_key or not col.nullable:
                continue
            kind = col.type.compile(dialect=conn.dialect)
            conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {kind}'))
            added.append(f"{table.name}.{col.name}")
    return added
