"""INSERT ... ON CONFLICT DO UPDATE cho Postgres và SQLite: chạy lại ingest không tạo dòng trùng."""
from sqlalchemy import Connection, Table
from sqlalchemy.dialects import postgresql, sqlite

CHUNK = 1000
_INSERTS = {"postgresql": postgresql.insert, "sqlite": sqlite.insert}


def upsert(conn: Connection, table: Table, rows: list[dict], keys: list[str]) -> int:
    if not rows:
        return 0
    insert = _INSERTS.get(conn.dialect.name)
    if insert is None:
        raise NotImplementedError(f"upsert chưa hỗ trợ {conn.dialect.name}")
    stmt = insert(table)
    stmt = stmt.on_conflict_do_update(
        index_elements=keys,
        set_={c.name: stmt.excluded[c.name] for c in table.columns if c.name not in keys},
    )
    for i in range(0, len(rows), CHUNK):
        conn.execute(stmt, rows[i:i + CHUNK])
    return len(rows)
