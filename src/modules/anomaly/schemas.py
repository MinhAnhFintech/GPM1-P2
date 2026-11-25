import datetime as dt

from pydantic import BaseModel, Field, model_validator


class TrainIn(BaseModel):
    train_end: dt.date | None = Field(None, description="Mặc định: valid_end − 6 tháng")
    valid_end: dt.date | None = Field(None, description="Mặc định: phiên mới nhất − 6 tháng")
    contamination: float = Field(0.02, gt=0, lt=0.5)
    seed: int = 42

    @model_validator(mode="after")
    def _check(self):
        if self.train_end and self.valid_end and self.train_end >= self.valid_end:
            raise ValueError("train_end phải < valid_end")
        return self


class TrainOut(BaseModel):
    run_id: int
    n_train: int
    n_valid: int
    n_test: int
    params: dict
    trained_at: dt.datetime


class FeatureOut(BaseModel):
    name: str
    label: str
    value: float
    z: float


class AnomalyScoreOut(BaseModel):
    date: dt.date
    symbol: str
    score: float
    is_anomaly: bool
    top_features: list[FeatureOut]


class MethodMetrics(BaseModel):
    n: int
    n_flags: int
    flag_rate: float | None
    event_base_rate: float | None
    event_hit_rate: float | None
    lift: float | None
    fwd_ret_diff: float | None
    p_value: float | None
    fwd_abs_diff: float | None
    p_value_abs: float | None


class EvaluationOut(BaseModel):
    run_id: int
    trained_at: dt.datetime
    params: dict
    test_period: dict            # {"start", "end"}
    event_threshold: float
    iforest: MethodMetrics
    baseline: MethodMetrics
    seed_stability: dict         # {"seeds", "jaccard_mean", "jaccard_min"}
