"""Tác vụ hằng ngày (Docker service `daily`), mặc định 15:45 thứ 2–6 giờ Việt Nam:

1. Cập nhật 10 ngày gần nhất (lùi tới phiên mới nhất đang có nếu máy tắt lâu hơn): dữ liệu ngày, chỉ số, cảnh báo,
   cờ học máy (scripts.backfill.run).
2. Báo cáo chất lượng bản tin room của hôm nay, gồm đối chiếu số cuối ngày với securitiesSummary,
   ghi vào log và data/raw/<ngày>/_quality.json.

Khi khởi động (máy vừa bật, container vừa chạy lại): nếu đã qua giờ chạy của một phiên mà DB chưa có số cuối ngày
của phiên đó → chạy bù ngay rồi mới vào lịch.

python -m scripts.daily_job              # chạy lặp theo lịch
python -m scripts.daily_job --now        # chạy một lần ngay rồi thoát
python -m scripts.daily_job --at 16:00   # đổi giờ chạy
"""
import argparse
import json
import logging
import statistics
import time as clock
from datetime import date, datetime, time, timedelta

from scripts import backfill
from src import container
from src.core.config import VN_TZ, get_settings, now_vn
from src.core.log import setup_logging
from src.core.market_hours import latest_due_session
from src.modules.recorder.quality import check_day
from src.repositories.sql.daily_foreign import SqlDailyForeignRepository
from src.repositories.sql.securities import SqlSecurityRepository

log = logging.getLogger("daily")
LOOKBACK_DAYS = 10
MAX_SLEEP = 300  # giây: ngủ từng đoạn ngắn để không lệch giờ khi máy ngủ/đổi giờ
RETRIES = 3
RETRY_AFTER = 1800  # giây
NOT_READY_RETRY = 3600        # giây: SSI chưa công bố số cuối ngày → thử lại sau chừng này
NOT_READY_UNTIL = time(23, 0)  # thôi thử lại sau giờ này (hôm sau cửa sổ 10 ngày sẽ phủ lại)


def next_run(now: datetime, at: time) -> datetime:
    """Lần chạy kế tiếp: ngày thường (thứ 2–6) gần nhất, lúc `at` giờ VN, SAU thời điểm `now`."""
    now = now.astimezone(VN_TZ)
    candidate = datetime.combine(now.date(), at, tzinfo=VN_TZ)
    while candidate <= now or candidate.weekday() >= 5:
        candidate = datetime.combine(candidate.date() + timedelta(days=1), at, tzinfo=VN_TZ)
    return candidate


def quality_lines(q: dict) -> list[str]:
    lines = [f"Bản tin room {q['date']}: {q['messages']} bản tin, {q['symbols_received']}/{q['symbols_expected']} mã, "
             f"bỏ trùng {q['duplicates_dropped']}, mất kết nối {len(q['disconnects'])} lần"]
    if q["missing"]:
        lines.append(f"  Thiếu mã: {', '.join(q['missing'])}")
    if q["decreasing_cumulative"]:
        lines.append("  LUỸ KẾ GIẢM (giả định luỹ kế có thể sai): "
                     + ", ".join(f"{d['symbol']}×{d['count']}" for d in q["decreasing_cumulative"]))
    diffs = [abs(r["net_diff_pct"]) for r in q["end_of_day"] if r["net_diff_pct"] is not None]
    if diffs:
        close = sum(d <= 1 for d in diffs)
        lines.append(f"  Đối chiếu cuối ngày với securitiesSummary: {len(diffs)} mã, lệch ròng trung vị "
                     f"{statistics.median(diffs):.2f}%, lớn nhất {max(diffs):.2f}%, {close}/{len(diffs)} mã lệch ≤ 1%")
    elif q["messages"]:
        lines.append("  Chưa đối chiếu được: securitiesSummary của ngày này chưa có trong DB")
    return lines


def window_start(day: date, last_daily: date | None) -> date:
    """Đầu khoảng cập nhật: 10 ngày trước `day`, lùi thêm tới phiên mới nhất đang có nếu máy tắt lâu hơn thế."""
    start = day - timedelta(days=LOOKBACK_DAYS)
    return min(start, last_daily) if last_daily else start


def catch_up_day(now: datetime, at: time, last_daily: date | None) -> date | None:
    """Phiên cần chạy bù khi khởi động: phiên gần nhất đã qua giờ `at` mà DB chưa có số cuối ngày, hoặc None.
    16/11/2026 máy tắt lúc 15:45 → không ai chạy, phải backfill tay. Ngày lễ thứ 2–6 cũng bị chạy bù: vô hại."""
    due = latest_due_session(now, at)
    return due if last_daily is None or last_daily < due else None


def run_once(day: date) -> None:
    engine = container.engine()
    last_daily = SqlDailyForeignRepository(engine).latest_date()
    for line in backfill.run(window_start(day, last_daily), day):
        log.info(line)
    expected = [s.symbol for s in SqlSecurityRepository(engine).list(in_vn30=True)]
    raw_dir = get_settings().raw_dir
    q = check_day(raw_dir, day, expected, SqlDailyForeignRepository(engine))
    for line in quality_lines(q):
        log.info(line)
    if q["messages"]:
        path = raw_dir / day.isoformat() / "_quality.json"
        path.write_text(json.dumps(q, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--now", action="store_true", help="chạy một lần ngay rồi thoát")
    parser.add_argument("--at", type=time.fromisoformat, default=time(15, 45))
    args = parser.parse_args()

    setup_logging(get_settings().log_level)
    if args.now:
        run_once(now_vn().date())
        return
    try:
        last_daily = SqlDailyForeignRepository(container.engine()).latest_date()
        if missed := catch_up_day(now_vn(), args.at, last_daily):
            log.info("Chạy bù tác vụ ngày %s (số cuối ngày mới nhất trong DB: %s)", missed, last_daily)
            run_day(missed)
    except Exception:  # noqa: BLE001 — chạy bù lỗi thì lần chạy theo lịch sẽ phủ lại (cửa sổ lùi tới last_daily)
        log.exception("Chạy bù tác vụ ngày lỗi")
    while True:
        target = next_run(now_vn(), args.at)
        log.info("Lần chạy kế tiếp: %s", target.strftime("%A %d/%m/%Y %H:%M"))
        _sleep_until(target)
        run_day(target.date())


def run_day(day: date) -> None:
    """run_once có thử lại: lỗi (SSI/DB tạm thời) → thử lại sau 30 phút, tối đa 3 lần. Chạy được nhưng SSI chưa công
    bố số cuối ngày của `day` → thử lại mỗi giờ tới 23:00 (17/11/2026: 16:07 securitiesSummary vẫn chưa có phiên
    hôm đó dù indexSummary đã có). Ngày lễ thứ 2–6 cũng thử lại vài lần: vô hại."""
    for attempt in range(1, RETRIES + 1):
        try:
            run_once(day)
            break
        except Exception:  # noqa: BLE001 — SSI/DB lỗi tạm thời: ghi log rồi thử lại
            log.exception("Tác vụ ngày %s lỗi (lần %d/%d)", day, attempt, RETRIES)
            if attempt == RETRIES:
                return
            clock.sleep(RETRY_AFTER)
    while not has_session(day) and (retry_at := not_ready_retry_at(now_vn(), day)) is not None:
        log.info("SSI chưa có số cuối ngày %s, thử lại lúc %s", day, retry_at.strftime("%H:%M"))
        _sleep_until(retry_at)
        try:
            run_once(day)
        except Exception:  # noqa: BLE001
            log.exception("Thử lại tác vụ ngày %s lỗi", day)


def not_ready_retry_at(now: datetime, day: date) -> datetime | None:
    """Lần thử lại kế tiếp khi SSI chưa có số cuối ngày `day`: sau NOT_READY_RETRY giây, không quá 23:00 ngày đó."""
    retry = now.astimezone(VN_TZ) + timedelta(seconds=NOT_READY_RETRY)
    return retry if retry <= datetime.combine(day, NOT_READY_UNTIL, tzinfo=VN_TZ) else None


def has_session(day: date) -> bool:
    latest = SqlDailyForeignRepository(container.engine()).latest_date()
    return latest is not None and latest >= day


def _sleep_until(target: datetime) -> None:
    while (remaining := (target - now_vn()).total_seconds()) > 0:
        clock.sleep(min(remaining, MAX_SLEEP))


if __name__ == "__main__":
    main()
