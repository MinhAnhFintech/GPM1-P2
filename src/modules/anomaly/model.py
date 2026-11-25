"""Isolation Forest + đánh giá ngoài mẫu.

Quy trình (chia theo THỜI GIAN, không xáo trộn):
1. train ≤ train_end: học mô hình; cũng là nơi lấy ngưỡng "sự kiện" (phân vị 90% của |fwd_abn_5|).
2. valid (train_end, valid_end]: chọn ngưỡng điểm bất thường sao cho tỷ lệ gắn cờ = contamination.
3. test > valid_end: chỉ để đánh giá. Baseline = z-score: gắn cờ k dòng có |z_net| lớn nhất, với k = số cờ của
   Isolation Forest trên test, để hai bên so ở CÙNG tỷ lệ gắn cờ.

Chỉ số đánh giá trên test (chỉ dòng đã biết lợi suất 5 phiên tới):
- flag_rate        tỷ lệ dòng bị gắn cờ.
- event_hit_rate   P(sự kiện | gắn cờ); so với event_base_rate = P(sự kiện) → lift.
- fwd_ret_diff     TB(fwd_abn_5 × dấu ròng | gắn cờ) − TB(… | không gắn cờ): giá có đi theo chiều dòng tiền
                   khối ngoại sau cờ không. p_value: kiểm định t Welch.
- fwd_abs_diff     TB(|fwd_abn_5| | gắn cờ) − TB(… | không): sau cờ giá có biến động mạnh hơn không.
                   p_value_abs: Mann-Whitney một phía.
- seed_stability   Jaccard giữa tập cờ trên test của seed gốc và 4 seed khác.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import IsolationForest

from src.modules.anomaly.features import FEATURES

N_ESTIMATORS = 1000  # 300 cây cho Jaccard giữa các seed chỉ 0,57 trên dữ liệu thật; nhiều cây hơn giảm phương sai
EVENT_QUANTILE = 0.9


@dataclass
class TrainedModel:
    forest: IsolationForest
    center: np.ndarray
    scale: np.ndarray
    threshold: float
    seed: int
    contamination: float

    def scores(self, frame: pd.DataFrame) -> np.ndarray:
        """Điểm bất thường: càng lớn càng bất thường."""
        if frame.empty:
            return np.array([])
        return -self.forest.score_samples(self._x(frame))

    def robust_z(self, frame: pd.DataFrame) -> np.ndarray:
        return self._x(frame)

    def _x(self, frame: pd.DataFrame) -> np.ndarray:
        return (frame[FEATURES].to_numpy(dtype=float) - self.center) / self.scale


def fit(train: pd.DataFrame, valid: pd.DataFrame, contamination: float, seed: int) -> TrainedModel:
    x = train[FEATURES].to_numpy(dtype=float)
    center = np.median(x, axis=0)
    scale = stats.median_abs_deviation(x, axis=0, scale="normal")
    scale[scale == 0] = 1.0
    forest = IsolationForest(n_estimators=N_ESTIMATORS, contamination="auto", random_state=seed, n_jobs=-1)
    forest.fit((x - center) / scale)
    model = TrainedModel(forest, center, scale, 0.0, seed, contamination)
    model.threshold = float(np.quantile(model.scores(valid), 1 - contamination))
    return model


def top_features(model: TrainedModel, frame: pd.DataFrame, k: int = 3) -> list[list[dict]]:
    """Với mỗi dòng: k đặc trưng lệch xa trung vị train nhất (theo độ lệch chuẩn hoá MAD) — lời giải thích dễ đọc."""
    z = model.robust_z(frame)
    raw = frame[FEATURES].to_numpy(dtype=float)
    out = []
    for i in range(len(frame)):
        order = np.argsort(-np.abs(z[i]))[:k]
        out.append([{"name": FEATURES[j], "value": round(float(raw[i, j]), 6), "z": round(float(z[i, j]), 2)}
                    for j in order])
    return out


def event_threshold(train: pd.DataFrame) -> float:
    known = train["fwd_abn_5"].dropna().abs()
    return float(np.quantile(known, EVENT_QUANTILE)) if len(known) else float("nan")


def baseline_flags(test: pd.DataFrame, k: int) -> np.ndarray:
    flags = np.zeros(len(test), dtype=bool)
    if k > 0:
        flags[np.argsort(-test["z_net"].abs().to_numpy())[:k]] = True
    return flags


def evaluate(test: pd.DataFrame, flags: np.ndarray, event_thr: float) -> dict:
    known = test["fwd_abn_5"].notna().to_numpy()
    t, f = test[known], flags[known]
    events = (t["fwd_abn_5"].abs() >= event_thr).to_numpy()
    signed = (t["fwd_abn_5"] * t["net_sign"]).to_numpy()
    absolute = t["fwd_abn_5"].abs().to_numpy()
    n_flags = int(f.sum())
    base_rate = float(events.mean()) if len(events) else None
    hit = float(events[f].mean()) if n_flags else None
    enough = n_flags >= 2 and (len(f) - n_flags) >= 2
    return {
        "n": int(len(t)),
        "n_flags": n_flags,
        "flag_rate": round(n_flags / len(t), 4) if len(t) else None,
        "event_base_rate": _r(base_rate),
        "event_hit_rate": _r(hit),
        "lift": _r(hit / base_rate) if hit is not None and base_rate else None,
        "fwd_ret_diff": _r(float(signed[f].mean() - signed[~f].mean())) if enough else None,
        "p_value": _r(float(stats.ttest_ind(signed[f], signed[~f], equal_var=False).pvalue)) if enough else None,
        "fwd_abs_diff": _r(float(absolute[f].mean() - absolute[~f].mean())) if enough else None,
        "p_value_abs": _r(float(stats.mannwhitneyu(absolute[f], absolute[~f], alternative="greater").pvalue))
        if enough else None,
    }


def jaccard(a: np.ndarray, b: np.ndarray) -> float:
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 1.0


def _r(value: float | None, digits: int = 4) -> float | None:
    return None if value is None or np.isnan(value) else round(value, digits)
