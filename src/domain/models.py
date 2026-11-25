"""Đơn vị: tiền tính bằng đồng, khối lượng tính bằng cổ phiếu, phần trăm là % (1.5 = 1,5%)."""
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class Security:
    symbol: str
    board: str
    type: str
    name: str | None = None
    icb_code: str | None = None
    icb_name: str | None = None
    sector: str | None = None
    in_vn30: bool = False
    listed_share: int | None = None


@dataclass(frozen=True, slots=True)
class DailyForeign:
    """Một phiên của một mã (nguồn: SSI securitiesSummary)."""
    date: date
    symbol: str
    close_adj: float | None = None     # giá đóng cửa đã điều chỉnh sự kiện quyền
    pct_change: float | None = None    # % so với giá tham chiếu
    match_vol: int | None = None       # khớp lệnh
    match_val: int | None = None
    fbuy_vol: int | None = None        # khối ngoại mua
    fbuy_val: int | None = None
    fsell_vol: int | None = None       # khối ngoại bán
    fsell_val: int | None = None
    deal_vol: int | None = None        # thoả thuận (mọi nhà đầu tư; SSI không tách phần khối ngoại)
    deal_val: int | None = None
    room_total: int | None = None      # room khối ngoại (cổ phiếu)
    room_left: int | None = None

    @property
    def net_val(self) -> int | None:
        if self.fbuy_val is None or self.fsell_val is None:
            return None
        return self.fbuy_val - self.fsell_val


@dataclass(frozen=True, slots=True)
class IntradayRoom:
    """Bản tin room trong phiên (WebSocket room.<mã>): mua/bán khối ngoại LUỸ KẾ từ đầu ngày tới `ts`."""
    symbol: str
    ts: datetime
    fbuy_vol: int | None = None
    fbuy_val: int | None = None
    fsell_vol: int | None = None
    fsell_val: int | None = None
    room_total: int | None = None
    room_left: int | None = None
    session_flag: str | None = None
    source: str | None = None   # None = bộ ghi SSI WebSocket; "sqlite_ngoai" = nhập từ file ngoài

    @property
    def net_val(self) -> int | None:
        if self.fbuy_val is None or self.fsell_val is None:
            return None
        return self.fbuy_val - self.fsell_val


@dataclass(frozen=True, slots=True)
class IndexIntraday:
    index_code: str
    ts: datetime
    value: float
    pct: float | None = None
    advances: int | None = None
    declines: int | None = None
    session_flag: str | None = None


@dataclass(frozen=True, slots=True)
class Alert:
    """Một cảnh báo cho một mã trong một phiên (gộp mọi lý do)."""
    date: date
    symbol: str
    level: str                 # high | medium | low
    source: str                # zscore | rule | iforest
    direction: str             # buy | sell
    score: float | None
    reasons: list[dict]        # [{indicator, value, threshold, level, text}]
    pt_dominated: bool = False
    id: int | None = None


@dataclass(frozen=True, slots=True)
class IndexDaily:
    """Một phiên của một chỉ số (nguồn: SSI indexSummary)."""
    index_code: str
    date: date
    close: float
    pct: float | None = None
    advances: int | None = None
    declines: int | None = None
    unchanged: int | None = None
    foreign_net_val: int | None = None
    prop_net_val: int | None = None    # tự doanh mua − bán
