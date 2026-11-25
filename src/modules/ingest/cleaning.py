"""Làm sạch payload REST SSI → domain. Hàm thuần, không I/O, nên test trực tiếp được.

SSI trả mọi số dưới dạng chuỗi ("12162200", "-3.97"), ô trống là null hoặc "". Quy tắc chung:
- không phải số / NaN → None; số âm ở cột không thể âm (khối lượng, giá trị, room) → None.
- ngày "YYYY/MM/DD" (giờ VN). Trùng ngày → giữ dòng sau cùng.

Chất lượng indexSummary (đo 07/11/2026, VNINDEX mỗi 2 tuần 10/2024 → 07/2025):
- indexValue luôn đúng.
- indexChange / indexChangePercentage / số mã tăng-giảm SAI THANG ĐO trước 05/2025 (ví dụ 08/04/2025 ghi
  indexChange -7788 khi chỉ số mất ~78 điểm; trước 01/2025 số mã tăng luôn = 0). Từ 06/05/2025 khớp.
  → % thay đổi tự tính từ indexValue phiên trước; độ rộng chỉ giữ từ INDEX_BREADTH_FROM.
- Khối ngoại toàn sàn (netPurchasesForeignValue) dùng từ INDEX_FOREIGN_FROM (theo khảo sát trong kế hoạch).
"""
import math
from datetime import date, datetime

from src.domain.models import DailyForeign, IndexDaily, Security
from src.modules.ingest.sectors import sector_from_icb

INDEX_BREADTH_FROM = date(2025, 5, 1)
INDEX_FOREIGN_FROM = date(2024, 11, 1)


def to_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def to_int(value, allow_negative: bool = False) -> int | None:
    number = to_float(value)
    if number is None or (number < 0 and not allow_negative):
        return None
    return round(number)


def parse_date(value) -> date | None:
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------- securities
def clean_security(row: dict, vn30: set[str], sector_overrides: dict[str, str]) -> Security | None:
    """Một dòng securitiesByBoard. Chỉ giữ cổ phiếu (bỏ chứng quyền, ETF, trái phiếu)."""
    symbol = str(row.get("symbol") or "").strip().upper()
    if not symbol or row.get("stockType") != "Stock":
        return None
    icb_code = (str(row.get("icbCode")).strip() or None) if row.get("icbCode") is not None else None
    return Security(
        symbol=symbol,
        board=str(row.get("board") or "").upper(),
        type="stock",
        name=row.get("symbolNameVi") or row.get("symbolNameEn"),
        icb_code=icb_code,
        icb_name=row.get("icbName"),
        sector=sector_overrides.get(symbol) or sector_from_icb(icb_code),
        in_vn30=symbol in vn30,
        listed_share=to_int(row.get("listedShare")),
    )


# ---------------------------------------------------------------------- daily
def clean_daily(symbol: str, rows: list[dict]) -> tuple[list[DailyForeign], list[str]]:
    """securitiesSummary của một mã → (các phiên sắp theo ngày, danh sách vấn đề phát hiện)."""
    symbol = symbol.upper()
    out: dict[date, DailyForeign] = {}
    issues: list[str] = []
    for row in rows or []:
        day = parse_date(row.get("tradingDate"))
        if day is None:
            issues.append(f"{symbol}: bỏ dòng thiếu ngày")
            continue
        row_symbol = str(row.get("symbol") or symbol).upper()
        if row_symbol != symbol:
            issues.append(f"{symbol} {day}: bỏ dòng của mã {row_symbol}")
            continue
        close = to_float(row.get("close"))
        if close is None or close <= 0:
            issues.append(f"{symbol} {day}: bỏ dòng thiếu giá đóng cửa")
            continue
        room_total, room_left = to_int(row.get("totalForeignRoom")), to_int(row.get("remainForeignRoom"))
        if room_total is not None and room_left is not None and room_left > room_total:
            issues.append(f"{symbol} {day}: room còn lại > tổng room, bỏ room")
            room_total = room_left = None
        if day in out:
            issues.append(f"{symbol} {day}: trùng ngày, giữ dòng sau")
        out[day] = DailyForeign(
            date=day, symbol=symbol, close_adj=close,
            pct_change=to_float(row.get("priceChangePercentage")),
            match_vol=to_int(row.get("totalMatch")), match_val=to_int(row.get("totalMatchValue")),
            fbuy_vol=to_int(row.get("totalForeignBuy")), fbuy_val=to_int(row.get("totalForeignBuyValue")),
            fsell_vol=to_int(row.get("totalForeignSell")), fsell_val=to_int(row.get("totalForeignSellValue")),
            deal_vol=to_int(row.get("totalDeal")), deal_val=to_int(row.get("totalDealValue")),
            room_total=room_total, room_left=room_left,
        )
    return [out[d] for d in sorted(out)], issues


# ---------------------------------------------------------------------- index
def clean_index(index_code: str, row: dict | None, day: date, prev_close: float | None) -> IndexDaily | None:
    """Một dòng indexSummary. None nếu ngày nghỉ, sai ngày, hoặc thiếu giá trị chỉ số."""
    if not row:
        return None
    if parse_date(row.get("tradingDate")) != day:  # phòng server bỏ qua tham số ngày và trả phiên mới nhất
        return None
    close = to_float(row.get("indexValue"))
    if close is None or close <= 0:
        return None
    if prev_close:
        pct = round((close / prev_close - 1) * 100, 4)
    elif day >= INDEX_BREADTH_FROM:
        pct = to_float(row.get("indexChangePercentage"))
    else:
        pct = None
    breadth = [to_int(row.get(k)) for k in ("totalAdvanceStock", "totalDeclineStock", "totalNoChangeStock")]
    # VN30 trả độ rộng toàn 0 (SSI không tính độ rộng cho rổ): 0/0/0 là thiếu dữ liệu, không phải giá trị thật.
    breadth_ok = day >= INDEX_BREADTH_FROM and any(breadth)
    prop_buy, prop_sell = to_int(row.get("totalPropBuyValue")), to_int(row.get("totalPropSellValue"))
    return IndexDaily(
        index_code=index_code.upper(), date=day, close=close, pct=pct,
        advances=breadth[0] if breadth_ok else None,
        declines=breadth[1] if breadth_ok else None,
        unchanged=breadth[2] if breadth_ok else None,
        foreign_net_val=(to_int(row.get("netPurchasesForeignValue"), allow_negative=True)
                         if day >= INDEX_FOREIGN_FROM else None),
        prop_net_val=prop_buy - prop_sell if prop_buy is not None and prop_sell is not None else None,
    )
