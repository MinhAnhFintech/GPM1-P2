from datetime import date

from pydantic import BaseModel, Field, model_validator


class IngestSecuritiesIn(BaseModel):
    board: str = "HOSE"
    basket: str = "VN30"


class IngestSecuritiesOut(BaseModel):
    inserted: int
    updated: int
    basket_size: int


class IngestDailyIn(BaseModel):
    symbols: list[str] | None = Field(default=None, description="Danh sách mã; bỏ trống thì dùng basket")
    basket: str | None = Field(default=None, examples=["VN30"])
    start: date
    end: date

    @model_validator(mode="after")
    def _check(self):
        if self.start > self.end:
            raise ValueError("start phải ≤ end")
        if not self.symbols and not self.basket:
            raise ValueError("cần symbols hoặc basket")
        return self


class IngestDailyOut(BaseModel):
    rows_upserted: int
    symbols_ok: int
    symbols_failed: list[str]
    issues: list[str]
    readjusted: list[str] = Field(default_factory=list,
                                  description="Mã SSI đã điều chỉnh lại giá lịch sử → đã tải lại toàn bộ lịch sử")
    duration_s: float


class IngestIndexIn(BaseModel):
    index: str = "VNINDEX"
    start: date
    end: date

    @model_validator(mode="after")
    def _check(self):
        if self.start > self.end:
            raise ValueError("start phải ≤ end")
        return self


class IngestIndexOut(BaseModel):
    rows_upserted: int
    days_failed: list[date]
    duration_s: float
