from pydantic import BaseModel


class SecurityOut(BaseModel):
    symbol: str
    name: str | None
    board: str
    sector: str | None
    icb_name: str | None
    in_vn30: bool


class SectorOut(BaseModel):
    sector: str
    symbols: list[str]
