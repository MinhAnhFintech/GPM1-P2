"""Bảng đặc trưng (mã × phiên) cho Isolation Forest.

Đặc trưng ở phiên t CHỈ dùng dữ liệu đến hết phiên t (rolling trên quá khứ, z-score so với 20 phiên TRƯỚC t).
Mọi đặc trưng là tỷ lệ / chuẩn hoá nên không phụ thuộc quy mô mã: một mô hình chung cho cả rổ VN30.

Nhãn đánh giá (CHỈ dùng để đánh giá, không đưa vào mô hình) nhìn về tương lai:
- fwd_abn_5 = lợi suất 5 phiên tới của mã − lợi suất 5 phiên tới của chỉ số VN30 (lợi suất vượt trội).
- net_sign  = dấu của ròng phiên t (+1 mua ròng, −1 bán ròng), để xét "dòng tiền có đi trước giá không".
"""
import math
from dataclasses import asdict

import numpy as np
import pandas as pd

from src.domain.models import DailyForeign, IndexDaily
from src.modules.flow.indicators import next_streak

WINDOW = 20
HORIZON = 5
FEATURES = ["intensity", "z_net", "cum5_ratio", "cum20_ratio", "streak", "log_turnover", "room_speed_5",
            "deal_share", "ret_1", "abn_ret_1"]
FEATURE_LABELS = {
    "intensity": "Cường độ ròng",
    "z_net": "z của ròng (20 phiên trước)",
    "cum5_ratio": "Ròng 5 phiên / giá trị giao dịch",
    "cum20_ratio": "Ròng 20 phiên / giá trị giao dịch",
    "streak": "Chuỗi mua/bán ròng",
    "log_turnover": "Giá trị giao dịch so với TB 20 phiên (log)",
    "room_speed_5": "Tốc độ room 5 phiên",
    "deal_share": "Tỷ trọng thoả thuận",
    "ret_1": "Lợi suất phiên",
    "abn_ret_1": "Lợi suất vượt VN30",
}
COLUMNS = ["date", "symbol", *FEATURES, "net_val", "deal_val", "fwd_abn_5", "net_sign"]


def _streaks(nets: pd.Series) -> pd.Series:
    out, current = [], 0
    for value in nets:
        current = next_streak(current, None if pd.isna(value) else int(value))
        out.append(current)
    return pd.Series(out, index=nets.index, dtype=float)


def build_frame(rows: list[DailyForeign], index_rows: list[IndexDaily]) -> pd.DataFrame:
    """rows: dữ liệu ngày của các mã; index_rows: chỉ số VN30 (để tính lợi suất vượt trội)."""
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame([asdict(r) for r in rows]).sort_values(["symbol", "date"]).reset_index(drop=True)
    num = ["close_adj", "pct_change", "match_val", "fbuy_val", "fsell_val", "deal_val", "room_total", "room_left"]
    df[num] = df[num].astype(float)
    df["net_val"] = df["fbuy_val"] - df["fsell_val"]
    df["total"] = df["match_val"] + df["deal_val"].fillna(0)
    by = df.groupby("symbol", group_keys=False)

    def roll(col, window, fn, shift=0):
        return by[col].transform(lambda s: getattr(s.shift(shift).rolling(window, min_periods=window), fn)())

    std = roll("net_val", WINDOW, "std", shift=1).replace(0, np.nan)
    df["z_net"] = (df["net_val"] - roll("net_val", WINDOW, "mean", shift=1)) / std
    df["intensity"] = df["net_val"] / df["total"].replace(0, np.nan)
    df["cum5_ratio"] = roll("net_val", 5, "sum") / roll("total", 5, "sum").replace(0, np.nan)
    df["cum20_ratio"] = roll("net_val", WINDOW, "sum") / roll("total", WINDOW, "sum").replace(0, np.nan)
    df["streak"] = by["net_val"].transform(_streaks)
    df["log_turnover"] = np.log(df["total"] / roll("total", WINDOW, "mean", shift=1).replace(0, np.nan))
    used = (df["room_total"] - df["room_left"]) / df["room_total"].replace(0, np.nan) * 100
    df["room_speed_5"] = (used - used.groupby(df["symbol"]).shift(5)).fillna(0.0)  # thiếu room → coi như đứng yên
    df["deal_share"] = df["deal_val"].fillna(0) / df["total"].replace(0, np.nan)
    df["ret_1"] = df["pct_change"] / 100
    df.loc[df["ret_1"].isna(), "ret_1"] = by["close_adj"].pct_change()

    idx = pd.DataFrame([{"date": r.date, "idx_close": r.close} for r in index_rows]).drop_duplicates("date")
    if idx.empty:
        df["abn_ret_1"] = df["ret_1"]
        df["fwd_abn_5"] = by["close_adj"].transform(lambda s: s.shift(-HORIZON) / s - 1)
    else:
        idx = idx.sort_values("date")
        idx["idx_ret_1"] = idx["idx_close"].pct_change()
        idx["idx_fwd_5"] = idx["idx_close"].shift(-HORIZON) / idx["idx_close"] - 1
        df = df.merge(idx[["date", "idx_ret_1", "idx_fwd_5"]], on="date", how="left")
        df["abn_ret_1"] = df["ret_1"] - df["idx_ret_1"]
        fwd = df.groupby("symbol", group_keys=False)["close_adj"].transform(lambda s: s.shift(-HORIZON) / s - 1)
        df["fwd_abn_5"] = fwd - df["idx_fwd_5"]
    df["net_sign"] = np.sign(df["net_val"])
    return df[COLUMNS].reset_index(drop=True)


def ready(frame: pd.DataFrame) -> pd.DataFrame:
    """Dòng đủ mọi đặc trưng (bỏ ~20 phiên đầu của mỗi mã và phiên thiếu dữ liệu)."""
    clean = frame.replace([math.inf, -math.inf], np.nan)
    return clean.dropna(subset=FEATURES).reset_index(drop=True)
