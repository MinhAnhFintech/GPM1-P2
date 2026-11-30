from datetime import date, datetime

from pydantic import BaseModel


class SectorNet(BaseModel):
    sector: str
    net_val: int


class FlowSummaryOut(BaseModel):
    date: date
    as_of: date
    total_net_val: int
    net_buy_count: int
    net_sell_count: int
    symbols: int
    top_buy_sector: SectorNet | None
    top_sell_sector: SectorNet | None
    total_deal_val: int          # tổng thoả thuận VN30 (mọi nhà đầu tư; SSI không tách khối ngoại)


class RankingRow(BaseModel):
    symbol: str
    sector: str | None
    net_val: int
    net_intensity: float | None
    streak: int
    room_used_pct: float | None


class FlowPointOut(BaseModel):
    date: date
    close_adj: float | None
    pct_change: float | None
    net_val: int | None
    net_intensity: float | None
    cum_net_5: int | None
    cum_net_20: int | None
    streak: int
    room_used_pct: float | None
    room_speed_5: float | None
    deal_val: int | None


class IntradayPointOut(BaseModel):
    """Luỹ kế từ đầu phiên tới `ts`."""
    symbol: str
    ts: datetime
    fbuy_val: int | None
    fsell_val: int | None
    net_val: int | None
    room_left: int | None
    session_flag: str | None
    source: str | None = None   # None = bộ ghi SSI; khác = dữ liệu nhập từ file ngoài


class IntradayAlertOut(BaseModel):
    """Ròng trong phiên so với mức thường ngày của chính mã đó (từ số cuối ngày các phiên TRƯỚC)."""
    symbol: str
    ts: datetime                 # bản tin trong phiên mới nhất
    side: str                    # buy | sell
    net_val: int                 # ròng từ đầu phiên tới ts
    baseline_abs_net: int        # TB |ròng| một ngày của `sessions` phiên trước
    max_abs_net: int             # |ròng| lớn nhất trong các phiên đó
    ratio: float                 # net_val / baseline_abs_net (có dấu)
    exceeds_max: bool            # |net_val| > mọi phiên trong cửa sổ
    level: str | None            # "Mạnh" | "Chú ý" | None (không vượt ngưỡng)
    first_crossed: datetime | None = None   # lần đầu trong ngày chạm ngưỡng "Chú ý" (chỉ tính cho mã vượt ngưỡng)
    crossed_at_start: bool = False          # đã vượt ngay ở bản tin đầu tiên (máy bật muộn: có thể vượt sớm hơn)
    sessions: int
    source: str | None = None


class YearNet(BaseModel):
    year: int
    sessions: int
    net_sell_sessions: int
    net_buy_sessions: int
    total_net_val: int


class NetHistoryOut(BaseModel):
    """Bối cảnh dài hạn: ròng cả rổ VN30 từng phiên, từ đầu dữ liệu tới `end`."""
    as_of: date | None
    start: date                  # phiên đầu tiên có số khối ngoại
    end: date
    sessions: int
    net_sell_sessions: int
    net_buy_sessions: int
    total_net_val: int
    years: list[YearNet]


class HeatmapOut(BaseModel):
    as_of: date | None
    sectors: list[str]
    dates: list[date]
    values: list[list[int | None]]   # values[i][j] = net_val của sectors[i] ở dates[j]
