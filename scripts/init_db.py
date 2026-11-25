"""Tạo các bảng còn thiếu trong DATABASE_URL. Chạy lại nhiều lần không sao.

python -m scripts.init_db
python -m scripts.init_db --recreate alerts     # XOÁ rồi tạo lại bảng (khi schema bảng đổi). Mất dữ liệu bảng đó!

Dự án chưa dùng migration (Alembic): create_all chỉ tạo bảng thiếu, không sửa bảng đã có.
"""
import argparse

from sqlalchemy.engine import make_url

from src.core.config import get_settings
from src.repositories.sql.db import create_schema, make_engine
from src.repositories.sql.tables import metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--recreate", nargs="*", default=[], metavar="BẢNG")
    args = parser.parse_args()

    url = get_settings().database_url
    engine = make_engine(url)
    unknown = [t for t in args.recreate if t not in metadata.tables]
    if unknown:
        raise SystemExit(f"Không có bảng: {unknown}")
    for name in args.recreate:
        metadata.tables[name].drop(engine, checkfirst=True)
        print(f"Đã xoá bảng {name}")
    tables = create_schema(engine)
    print(f"DB {make_url(url).render_as_string(hide_password=True)}: {len(tables)} bảng — {', '.join(tables)}")


if __name__ == "__main__":
    main()
