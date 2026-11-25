"""Tải lịch sử vào DB: danh mục mã → khối ngoại từng mã VN30 → chỉ số → tính cảnh báo. Chạy lại không tạo trùng.

python -m scripts.backfill                       # 1 năm gần nhất
python -m scripts.backfill --start 2025-05-01    # từ ngày chỉ định
python -m scripts.backfill --days 10             # cập nhật 10 ngày gần nhất (tác vụ hằng ngày tự chạy, xem daily_job)
"""
import argparse
from datetime import date, timedelta

from src import container
from src.core.config import get_settings, now_vn
from src.core.errors import AppError
from src.core.log import setup_logging
from src.repositories.sql.db import create_schema

DEFAULT_INDEXES = ("VNINDEX", "VN30")


def run(start: date, end: date, indexes=DEFAULT_INDEXES) -> list[str]:
    """Cả chuỗi cập nhật; trả các dòng tóm tắt (để in ra hoặc ghi log)."""
    lines = []
    create_schema(container.engine())
    service = container.ingest_service()

    sec = service.ingest_securities()
    lines.append(f"Danh mục: {sec.inserted} mới, {sec.updated} cập nhật, VN30 = {sec.basket_size} mã")

    daily = service.ingest_daily(start, end, basket="VN30")
    lines.append(f"Khối ngoại {start} → {end}: {daily.rows_upserted} dòng, {daily.symbols_ok} mã OK, "
                 f"lỗi {daily.symbols_failed or 'không'}, {daily.duration_s} giây")
    if daily.readjusted:
        lines.append(f"  · SSI điều chỉnh lại giá lịch sử (sự kiện quyền), đã tải lại toàn bộ: {daily.readjusted}")
    lines += [f"  · {issue}" for issue in daily.issues[:20]]
    if len(daily.issues) > 20:
        lines.append(f"  · ... và {len(daily.issues) - 20} vấn đề khác")

    for index in indexes:
        result = service.ingest_index(index, start, end)
        lines.append(f"{index}: {result.rows_upserted} phiên, lỗi {len(result.days_failed)} ngày, "
                     f"{result.duration_s} giây")

    alerts = container.alert_service().run(start=start, end=end)
    lines.append(f"Cảnh báo {alerts.start} → {alerts.end}: {alerts.created} (cao {alerts.by_level['high']}, "
                 f"trung bình {alerts.by_level['medium']}, thấp {alerts.by_level['low']})")

    try:  # có mô hình học máy thì chấm luôn các phiên mới (chỉ phần ngoài mẫu)
        lines.append(f"Isolation Forest: {container.anomaly_service().publish_alerts(start, end)} cảnh báo mức Cao")
    except AppError as err:
        lines.append(f"Isolation Forest: bỏ qua ({err.message})")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--days", type=int, default=365, help="số ngày lùi lại nếu không có --start (mặc định 365)")
    parser.add_argument("--indexes", default=",".join(DEFAULT_INDEXES))
    args = parser.parse_args()

    setup_logging(get_settings().log_level)
    end = args.end or now_vn().date()
    start = args.start or end - timedelta(days=args.days)
    for line in run(start, end, [i.strip() for i in args.indexes.split(",") if i.strip()]):
        print(line)


if __name__ == "__main__":
    main()
