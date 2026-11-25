import datetime as dt  # bí danh: trường tên `date` trong class sẽ che mất kiểu `date`

from pydantic import BaseModel, model_validator


class Reason(BaseModel):
    indicator: str
    value: float
    threshold: float
    level: str
    text: str


class AlertOut(BaseModel):
    id: int | None
    date: dt.date
    symbol: str
    sector: str | None
    level: str
    source: str
    direction: str
    score: float | None
    reasons: list[Reason]
    pt_dominated: bool


class AlertRunIn(BaseModel):
    date: dt.date | None = None
    start: dt.date | None = None
    end: dt.date | None = None

    @model_validator(mode="after")
    def _check(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("start phải ≤ end")
        return self


class AlertRunOut(BaseModel):
    start: dt.date
    end: dt.date
    created: int
    by_level: dict[str, int]
