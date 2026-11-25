"""Huấn luyện, chấm điểm, đánh giá Isolation Forest và đưa cờ bất thường vào bảng cảnh báo (mức Cao)."""
import logging
from datetime import date, datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.core.config import now_vn
from src.core.errors import AppError
from src.core.schemas import ListOut
from src.domain.models import Alert
from src.modules.anomaly import model as m
from src.modules.anomaly.features import FEATURE_LABELS, build_frame, ready
from src.modules.anomaly.schemas import AnomalyScoreOut, EvaluationOut, FeatureOut, TrainOut
from src.repositories.base import (AlertRepository, DailyForeignRepository, IndexRepository, ModelRunRepository,
                                   SecurityRepository)

log = logging.getLogger(__name__)

MIN_ROWS = {"train": 500, "valid": 100, "test": 100}
STABILITY_SEEDS = 5
SPLIT_MONTHS = 6
PT_SHARE = 0.5
MIN_INDEX_COVERAGE = 0.95   # train cần chỉ số VN30 cho ≥ 95% số phiên có đặc trưng


class AnomalyService:
    def __init__(self, daily: DailyForeignRepository, index: IndexRepository, securities: SecurityRepository,
                 runs: ModelRunRepository, alerts: AlertRepository, model_dir: Path, clock=now_vn):
        self._daily, self._index, self._securities = daily, index, securities
        self._runs, self._alerts, self._dir, self._clock = runs, alerts, Path(model_dir), clock

    # ------------------------------------------------------------------ dữ liệu
    def _frame(self, start: date = date(2000, 1, 1), end: date = date(2100, 1, 1)) -> pd.DataFrame:
        symbols = [s.symbol for s in self._securities.list(in_vn30=True)]
        # Lấy thêm 60 ngày trước start để đủ cửa sổ 20 phiên cho đặc trưng.
        rows = self._daily.get_range(symbols, start - timedelta(days=60), end)
        index_rows = self._index.get_range("VN30", start - timedelta(days=60), end + timedelta(days=15))
        frame = ready(build_frame(rows, index_rows))
        return frame[(frame["date"] >= start) & (frame["date"] <= end)].reset_index(drop=True)

    # ------------------------------------------------------------------ huấn luyện
    def train(self, train_end: date | None = None, valid_end: date | None = None, contamination: float = 0.02,
              seed: int = 42) -> TrainOut:
        frame = self._frame()
        if frame.empty:
            raise AppError("no_data", "Chưa có dữ liệu: chạy python -m scripts.backfill --start 2024-01-01", 404)
        last = frame["date"].max()
        # Thiếu chỉ số VN30 thì build_frame lặng lẽ thay lợi suất vượt trội bằng lợi suất thường → mô hình lệch.
        # (18/11/2026 trên VPS: backfill dừng giữa bước chỉ số, train vẫn chạy.) Từ chối thay vì huấn luyện sai.
        sessions = frame["date"].nunique()
        have = len({r.date for r in self._index.get_range("VN30", frame["date"].min(), last)})
        if have < MIN_INDEX_COVERAGE * sessions:
            raise AppError("missing_index", f"Chỉ số VN30 mới có {have}/{sessions} phiên. Chạy hết "
                                            "python -m scripts.backfill --start 2024-01-01 (gồm bước tải chỉ số) "
                                            "rồi huấn luyện lại", 422)
        valid_end = valid_end or last - timedelta(days=30 * SPLIT_MONTHS)
        train_end = train_end or valid_end - timedelta(days=30 * SPLIT_MONTHS)
        train = frame[frame["date"] <= train_end]
        valid = frame[(frame["date"] > train_end) & (frame["date"] <= valid_end)]
        test = frame[frame["date"] > valid_end].reset_index(drop=True)
        for name, part in (("train", train), ("valid", valid), ("test", test)):
            if len(part) < MIN_ROWS[name]:
                raise AppError("not_enough_data", f"Tập {name} chỉ có {len(part)} dòng (cần ≥ {MIN_ROWS[name]}). "
                                                  "Tải thêm lịch sử: python -m scripts.backfill --start 2024-01-01",
                               422)

        trained = m.fit(train, valid, contamination, seed)
        flags = trained.scores(test) >= trained.threshold
        event_thr = m.event_threshold(train)
        # Đánh giá chỉ trên dòng đã biết lợi suất 5 phiên tới; baseline nhận ĐÚNG số cờ của IF trên cùng tập đó.
        known = test["fwd_abn_5"].notna().to_numpy()
        test_eval, flags_eval = test[known].reset_index(drop=True), flags[known]
        iforest = m.evaluate(test_eval, flags_eval, event_thr)
        baseline = m.evaluate(test_eval, m.baseline_flags(test_eval, int(flags_eval.sum())), event_thr)
        jaccards = []
        for other_seed in range(seed + 1, seed + STABILITY_SEEDS):
            other = m.fit(train, valid, contamination, other_seed)
            jaccards.append(m.jaccard(flags, other.scores(test) >= other.threshold))

        trained_at = self._clock()
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / f"iforest_{trained_at:%Y%m%d_%H%M%S}.joblib"
        joblib.dump(trained, path)
        params = {"train_start": str(train["date"].min()), "train_end": str(train_end),
                  "valid_end": str(valid_end), "contamination": contamination, "seed": seed,
                  "n_estimators": m.N_ESTIMATORS, "features": list(m.FEATURES), "threshold": trained.threshold}
        metrics = {
            "n_train": len(train), "n_valid": len(valid), "n_test": len(test),
            "test_period": {"start": str(test["date"].min()), "end": str(test["date"].max())},
            "event_threshold": event_thr, "iforest": iforest, "baseline": baseline,
            "seed_stability": {"seeds": list(range(seed, seed + STABILITY_SEEDS)),
                               "jaccard_mean": round(float(np.mean(jaccards)), 4),
                               "jaccard_min": round(float(np.min(jaccards)), 4)},
        }
        # Chỉ lưu TÊN file: máy và container có thư mục mô hình khác nhau (MODEL_DIR).
        run_id = self._runs.save(trained_at, params, metrics, path.name)
        log.info("Huấn luyện xong run %s: %s", run_id, metrics)
        return TrainOut(run_id=run_id, n_train=len(train), n_valid=len(valid), n_test=len(test), params=params,
                        trained_at=trained_at)

    # ------------------------------------------------------------------ dùng mô hình
    def _load(self, run_id: int | None) -> tuple[dict, m.TrainedModel]:
        run = self._runs.get(run_id) if run_id else self._runs.latest()
        if run is None:
            raise AppError("no_model", "Chưa có mô hình: gọi POST /anomaly/train", 404)
        stored = Path(run["path"])
        # Run cũ lưu đường dẫn tuyệt đối của máy khác (Windows ↔ container): tìm theo tên file trong MODEL_DIR.
        candidates = [stored] if stored.is_absolute() else []
        candidates.append(self._dir / Path(run["path"].replace("\\", "/")).name)
        for path in candidates:
            if path.exists():
                return run, joblib.load(path)
        raise AppError("model_missing", f"Không thấy file mô hình {stored.name} trong {self._dir}", 410)

    def scores(self, day: date | None = None, run_id: int | None = None,
               only_anomalies: bool = False) -> ListOut[AnomalyScoreOut]:
        run, trained = self._load(run_id)
        day = day or self._daily.latest_date()
        frame = self._frame(day, day) if day else pd.DataFrame()
        if frame.empty:
            return ListOut[AnomalyScoreOut](as_of=day, data=[])
        scores = trained.scores(frame)
        explain = m.top_features(trained, frame)
        data = [AnomalyScoreOut(date=row.date, symbol=row.symbol, score=round(float(s), 4),
                                is_anomaly=bool(s >= trained.threshold),
                                top_features=[FeatureOut(label=FEATURE_LABELS[f["name"]], **f) for f in feats])
                for row, s, feats in zip(frame.itertuples(), scores, explain)]
        data.sort(key=lambda a: -a.score)
        if only_anomalies:
            data = [a for a in data if a.is_anomaly]
        return ListOut[AnomalyScoreOut](as_of=day, data=data)

    def evaluation(self, run_id: int | None = None) -> EvaluationOut:
        run, _ = self._load(run_id)
        mt = run["metrics"]
        return EvaluationOut(run_id=run["id"], trained_at=run["trained_at"], params=run["params"],
                             test_period=mt["test_period"], event_threshold=mt["event_threshold"],
                             iforest=mt["iforest"], baseline=mt["baseline"], seed_stability=mt["seed_stability"])

    def publish_alerts(self, start: date | None = None, end: date | None = None, run_id: int | None = None) -> int:
        """Ghi cờ bất thường thành cảnh báo mức Cao (source = iforest). Mặc định chỉ phần NGOÀI MẪU (sau valid_end)."""
        run, trained = self._load(run_id)
        out_of_sample = date.fromisoformat(run["params"]["valid_end"]) + timedelta(days=1)
        start = max(start or out_of_sample, out_of_sample)
        end = end or self._daily.latest_date() or start
        if start > end:
            return 0
        frame = self._frame(start, end)
        if frame.empty:
            self._alerts.replace_range(start, end, ["iforest"], [])
            return 0
        scores = trained.scores(frame)
        flagged = frame[scores >= trained.threshold]
        explain = m.top_features(trained, flagged)
        items = []
        for row, s, feats in zip(flagged.itertuples(), scores[scores >= trained.threshold], explain):
            text = "Mẫu khối ngoại bất thường (Isolation Forest): " + "; ".join(
                f"{FEATURE_LABELS[f['name']]} lệch {f['z']:+.1f} độ lệch chuẩn".replace(".", ",") for f in feats)
            items.append(Alert(
                date=row.date, symbol=row.symbol, level="high", source="iforest",
                direction="sell" if row.net_sign < 0 else "buy", score=round(float(s), 4),
                reasons=[{"indicator": "iforest", "value": round(float(s), 4), "threshold": round(trained.threshold, 4),
                          "level": "high", "text": text}],
                pt_dominated=bool(row.deal_share >= PT_SHARE)))
        self._alerts.replace_range(start, end, ["iforest"], items)
        return len(items)
