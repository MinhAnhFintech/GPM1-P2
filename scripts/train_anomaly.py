"""Huấn luyện Isolation Forest, in bảng đánh giá ngoài mẫu, ghi cờ bất thường vào bảng cảnh báo.

python -m scripts.train_anomaly
python -m scripts.train_anomaly --contamination 0.03 --seed 7
python -m scripts.train_anomaly --train-end 2025-06-30 --valid-end 2025-12-31
"""
import argparse
from datetime import date

from src import container
from src.core.config import get_settings
from src.core.log import setup_logging
from src.repositories.sql.db import create_schema

ROWS = [("Số dòng test", "n"), ("Số cờ", "n_flags"), ("Tỷ lệ gắn cờ", "flag_rate"),
        ("P(sự kiện) chung", "event_base_rate"), ("P(sự kiện | cờ)", "event_hit_rate"), ("Lift", "lift"),
        ("Chênh lợi suất theo chiều dòng tiền", "fwd_ret_diff"), ("  p (Welch)", "p_value"),
        ("Chênh |lợi suất| 5 phiên", "fwd_abs_diff"), ("  p (Mann-Whitney)", "p_value_abs")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train-end", type=date.fromisoformat)
    parser.add_argument("--valid-end", type=date.fromisoformat)
    parser.add_argument("--contamination", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    setup_logging("WARNING")
    create_schema(container.engine())
    service = container.anomaly_service()
    run = service.train(args.train_end, args.valid_end, args.contamination, args.seed)
    published = service.publish_alerts(run_id=run.run_id)
    ev = service.evaluation(run.run_id)
    print(f"Run {run.run_id}: train {run.n_train} dòng ({run.params['train_start']} → {run.params['train_end']}), "
          f"valid {run.n_valid} (→ {run.params['valid_end']}), test {run.n_test} "
          f"({ev.test_period['start']} → {ev.test_period['end']})")
    print(f"Sự kiện = |lợi suất vượt VN30 5 phiên tới| ≥ {ev.event_threshold:.2%} (phân vị 90% của train)\n")
    print(f"{'Chỉ số':38} {'Isolation Forest':>17} {'Baseline z-score':>17}")
    for label, key in ROWS:
        a, b = getattr(ev.iforest, key), getattr(ev.baseline, key)
        print(f"{label:38} {_fmt(a):>17} {_fmt(b):>17}")
    s = ev.seed_stability
    print(f"\nỔn định theo seed {s['seeds']}: Jaccard TB {s['jaccard_mean']:.2f}, thấp nhất {s['jaccard_min']:.2f}")
    print(f"Đã ghi {published} cảnh báo mức Cao (ngoài mẫu) · mô hình: {get_settings().model_dir}")


def _fmt(value) -> str:
    if value is None:
        return "–"
    return f"{value:,}" if isinstance(value, int) else f"{value:.4f}"


if __name__ == "__main__":
    main()
