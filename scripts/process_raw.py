"""Đưa bản tin thô của bộ ghi vào DB (intraday_room, index_intraday).

python -m scripts.process_raw                      # xử lý hôm nay một lần
python -m scripts.process_raw --date 2026-11-09    # xử lý lại một ngày (chạy lại không trùng)
python -m scripts.process_raw --watch 30           # lặp mỗi 30 giây, tự sang ngày mới (docker compose: processor)
"""
import argparse
import logging
import time
from datetime import date

from src import container
from src.core.config import get_settings, now_vn
from src.core.log import setup_logging
from src.repositories.sql.db import create_schema

log = logging.getLogger("processor")


def run_once(processor, day: date) -> None:
    stats = processor.process(day)
    if stats.room_rows or stats.index_rows or stats.unparsed or stats.decreasing:
        log.info("%s: room %d dòng, chỉ số %d dòng, bỏ trùng %d, không đọc được %d%s", day, stats.room_rows,
                 stats.index_rows, stats.duplicates_dropped, stats.unparsed,
                 f", LUỸ KẾ GIẢM ở {sorted(stats.decreasing)}" if stats.decreasing else "")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--watch", type=float, default=0, help="số giây giữa hai vòng (0 = chạy một lần)")
    args = parser.parse_args()

    setup_logging(get_settings().log_level)
    create_schema(container.engine())
    processor = container.raw_processor()
    if not args.watch:
        run_once(processor, args.date or now_vn().date())
        return
    log.info("Xử lý %s mỗi %.0f giây", get_settings().raw_dir, args.watch)
    while True:
        try:
            run_once(processor, now_vn().date())
        except Exception:  # noqa: BLE001 — DB tạm sập: thử lại vòng sau, bản tin thô vẫn còn trên đĩa
            log.exception("Vòng xử lý lỗi, thử lại sau %.0f giây", args.watch)
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
