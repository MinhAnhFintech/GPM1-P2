"""Chỉ báo khối ngoại cho rổ VN30. Mọi phép tính dựa trên indicators.compute (chỉ dùng dữ liệu đến phiên t)."""
from collections import defaultdict
from datetime import date, time, timedelta

from src.core.config import VN_TZ, now_vn
from src.core.errors import AppError
from src.core.formatting import date_short
from src.core.schemas import ListOut
from src.domain.models import IntradayRoom
from src.modules.flow import indicators, intraday_alerts
from src.modules.flow.indicators import FlowPoint
from src.modules.flow.schemas import (FlowPointOut, FlowSummaryOut, HeatmapOut, IntradayAlertOut, IntradayPointOut,
                                      NetHistoryOut, RankingRow, SectorNet, YearNet)
from src.repositories.base import DailyForeignRepository, IntradayRoomRepository, SecurityRepository

LOOKBACK_DAYS = 45          # ngày lịch lấy thêm trước `start` để đủ 20 phiên cho luỹ kế/chuỗi
DEFAULT_RANGE_DAYS = 90
WINDOWS = (1, 5, 20)
UNCLASSIFIED = "Chưa phân ngành"
HISTORY_FROM = date(2000, 1, 1)   # net_history: lấy từ đầu dữ liệu đang có


class FlowService:
    def __init__(self, daily: DailyForeignRepository, securities: SecurityRepository,
                 rooms: IntradayRoomRepository | None = None, clock=now_vn):
        self._daily, self._securities, self._rooms = daily, securities, rooms
        self._clock = clock

    # ------------------------------------------------------------------ trong phiên (GD 5)
    def intraday_snapshot(self, day: date | None = None) -> ListOut[IntradayPointOut]:
        """Luỹ kế mới nhất của từng mã VN30 trong ngày, sắp theo ròng giảm dần."""
        day = day or self._clock().date()
        vn30 = set(self._sector_map())
        rows = [r for r in self._intraday().snapshot(day) if r.symbol in vn30]
        rows.sort(key=lambda r: r.net_val if r.net_val is not None else 0, reverse=True)
        return ListOut[IntradayPointOut](as_of=max((r.ts for r in rows), default=None),
                                         data=[_intraday_out(r) for r in rows])

    def intraday_symbol(self, symbol: str, day: date | None = None) -> ListOut[IntradayPointOut]:
        day = day or self._clock().date()
        rows = self._intraday().get_day(symbol, day)
        return ListOut[IntradayPointOut](as_of=rows[-1].ts if rows else None, data=[_intraday_out(r) for r in rows])

    def intraday_days(self, start: date | None = None, end: date | None = None) -> ListOut[date]:
        """Các ngày có dữ liệu trong phiên (bộ ghi có chạy), mới nhất trước. Mặc định 90 ngày gần nhất."""
        end = end or self._clock().date()
        start = start or end - timedelta(days=DEFAULT_RANGE_DAYS)
        days = sorted(self._intraday().days(start, end), reverse=True)
        return ListOut[date](as_of=days[0] if days else None, data=days)

    def intraday_alerts(self, day: date | None = None, include_all: bool = False) -> ListOut[IntradayAlertOut]:
        """Ròng từ đầu phiên của từng mã so với TB |ròng| một ngày của 20 phiên TRƯỚC `day` (số cuối ngày).
        Mặc định chỉ trả mã vượt ngưỡng, sắp theo |tỷ lệ| giảm dần."""
        day = day or self._clock().date()
        vn30 = list(self._sector_map())
        snapshot = {r.symbol: r for r in self._intraday().snapshot(day) if r.symbol in vn30 and r.net_val is not None}
        history: dict[str, list] = defaultdict(list)
        for row in self._daily.get_range(list(snapshot), day - timedelta(days=LOOKBACK_DAYS), day - timedelta(days=1)):
            history[row.symbol].append(row.net_val)   # repo sắp theo (symbol, date): cũ → mới
        out = []
        for symbol, r in snapshot.items():
            base = intraday_alerts.baseline(history.get(symbol, []))
            if base is None:
                continue
            ratio = r.net_val / base.avg_abs
            lvl = intraday_alerts.level(r.net_val, ratio)
            if lvl is None and not include_all:
                continue
            crossed, at_start = None, False
            if lvl is not None:
                points = [p for p in self._intraday().get_day(symbol, day) if p.net_val is not None]
                crossed = next((p.ts for p in points if intraday_alerts.level(p.net_val, p.net_val / base.avg_abs)),
                               None)
                at_start = (bool(points) and crossed == points[0].ts
                            and points[0].ts.astimezone(VN_TZ).time() > time(9, 20))
            out.append(IntradayAlertOut(
                symbol=symbol, ts=r.ts, side="buy" if r.net_val >= 0 else "sell", net_val=r.net_val,
                baseline_abs_net=base.avg_abs, max_abs_net=base.max_abs, ratio=round(ratio, 2),
                exceeds_max=abs(r.net_val) > base.max_abs, level=lvl, first_crossed=crossed,
                crossed_at_start=at_start,
                sessions=base.sessions, source=r.source))
        out.sort(key=lambda a: abs(a.ratio), reverse=True)
        return ListOut[IntradayAlertOut](as_of=max((r.ts for r in snapshot.values()), default=None), data=out)

    def _intraday(self) -> IntradayRoomRepository:
        if self._rooms is None:
            raise AppError("not_configured", "Chưa cấu hình dữ liệu trong phiên", 503)
        return self._rooms

    # ------------------------------------------------------------------ API
    def summary(self, day: date | None = None) -> FlowSummaryOut:
        day = self._resolve_day(day)
        points = [p for p in self._points_on(day) if p.net_val is not None]
        if not points:
            raise AppError("no_data", f"Không có dữ liệu khối ngoại phiên {date_short(day)}", 404)
        by_sector: dict[str, int] = defaultdict(int)
        sectors = self._sector_map()
        for p in points:
            by_sector[sectors.get(p.symbol) or UNCLASSIFIED] += p.net_val
        best = max(by_sector.items(), key=lambda kv: kv[1])
        worst = min(by_sector.items(), key=lambda kv: kv[1])
        return FlowSummaryOut(
            date=day, as_of=self._latest(),
            total_net_val=sum(p.net_val for p in points),
            net_buy_count=sum(p.net_val > 0 for p in points),
            net_sell_count=sum(p.net_val < 0 for p in points),
            symbols=len(points),
            top_buy_sector=SectorNet(sector=best[0], net_val=best[1]) if best[1] > 0 else None,
            top_sell_sector=SectorNet(sector=worst[0], net_val=worst[1]) if worst[1] < 0 else None,
            total_deal_val=sum(p.deal_val or 0 for p in points),
        )

    def ranking(self, day: date | None = None, side: str = "buy", limit: int = 10,
                window: int = 1) -> ListOut[RankingRow]:
        if window not in WINDOWS:
            raise AppError("invalid_input", f"window phải thuộc {WINDOWS}", 422)
        if side not in ("buy", "sell"):
            raise AppError("invalid_input", "side phải là buy hoặc sell", 422)
        day = self._resolve_day(day)
        sectors = self._sector_map()
        rows = []
        for symbol, points in self._series(None, day, day).items():
            i = _index_of(points, day)
            if i is None:
                continue
            net, total = indicators.window_sum(points, i, window)
            if net is None or (side == "buy" and net <= 0) or (side == "sell" and net >= 0):
                continue
            p = points[i]
            rows.append(RankingRow(symbol=symbol, sector=sectors.get(symbol), net_val=net,
                                   net_intensity=indicators.intensity(net, total), streak=p.streak,
                                   room_used_pct=p.room_used_pct))
        rows.sort(key=lambda r: r.net_val, reverse=(side == "buy"))
        return ListOut[RankingRow](as_of=self._latest(), data=rows[:max(1, min(limit, 30))])

    def symbol_series(self, symbol: str, start: date | None = None, end: date | None = None) -> ListOut[FlowPointOut]:
        symbol = symbol.upper()
        start, end = self._resolve_range(start, end)
        points = self._series([symbol], start, end).get(symbol)
        if not points:
            raise AppError("not_found", f"Không có dữ liệu cho mã {symbol}", 404)
        data = [_point_out(p) for p in points if start <= p.date <= end]
        return ListOut[FlowPointOut](as_of=self._latest(), data=data)

    def sector_heatmap(self, start: date | None = None, end: date | None = None) -> HeatmapOut:
        start, end = self._resolve_range(start, end, default_days=30)
        sectors = self._sector_map()
        cells: dict[tuple[str, date], int] = defaultdict(int)
        dates: set[date] = set()
        for row in self._daily.get_range(list(sectors), start, end):
            if row.net_val is None:
                continue
            cells[(sectors.get(row.symbol) or UNCLASSIFIED, row.date)] += row.net_val
            dates.add(row.date)
        names = sorted({s for s, _ in cells}, key=lambda s: -sum(abs(v) for (n, _), v in cells.items() if n == s))
        ordered = sorted(dates)
        return HeatmapOut(as_of=self._latest(), sectors=names, dates=ordered,
                          values=[[cells.get((s, d)) for d in ordered] for s in names])

    def net_history(self, end: date | None = None) -> NetHistoryOut:
        """Ròng cả rổ VN30 từng phiên từ đầu dữ liệu tới `end`: bao nhiêu phiên mua / bán ròng, tổng ròng, theo năm.
        Cho người xem bối cảnh: khối ngoại bán ròng kéo dài thì số âm chiếm đa số là bình thường, không phải lỗi."""
        end = self._resolve_day(end)
        by_day: dict[date, int] = defaultdict(int)
        for row in self._daily.get_range(list(self._sector_map()), HISTORY_FROM, end):
            if row.net_val is not None:
                by_day[row.date] += row.net_val
        if not by_day:
            raise AppError("no_data", f"Không có dữ liệu khối ngoại tới phiên {date_short(end)}", 404)
        per_year: dict[int, list[int]] = defaultdict(list)
        for d, net in by_day.items():
            per_year[d.year].append(net)
        nets = list(by_day.values())
        return NetHistoryOut(
            as_of=self._latest(), start=min(by_day), end=max(by_day), sessions=len(nets),
            net_sell_sessions=sum(v < 0 for v in nets), net_buy_sessions=sum(v > 0 for v in nets),
            total_net_val=sum(nets),
            years=[YearNet(year=y, sessions=len(v), net_sell_sessions=sum(x < 0 for x in v),
                           net_buy_sessions=sum(x > 0 for x in v), total_net_val=sum(v))
                   for y, v in sorted(per_year.items())],
        )

    # ------------------------------------------------------------------ nội bộ
    def _sector_map(self) -> dict[str, str | None]:
        return {s.symbol: s.sector for s in self._securities.list(in_vn30=True)}

    def _series(self, symbols: list[str] | None, start: date, end: date) -> dict[str, list[FlowPoint]]:
        if symbols is None:
            symbols = list(self._sector_map())
        grouped: dict[str, list] = defaultdict(list)
        for row in self._daily.get_range(symbols, start - timedelta(days=LOOKBACK_DAYS), end):
            grouped[row.symbol].append(row)  # repo đã sắp theo (symbol, date)
        return {symbol: indicators.compute(rows) for symbol, rows in grouped.items()}

    def _points_on(self, day: date) -> list[FlowPoint]:
        out = []
        for points in self._series(None, day, day).values():
            i = _index_of(points, day)
            if i is not None:
                out.append(points[i])
        return out

    def _latest(self) -> date | None:
        return self._daily.latest_date()

    def _resolve_day(self, day: date | None) -> date:
        day = day or self._latest()
        if day is None:
            raise AppError("no_data", "Chưa có dữ liệu: chạy python -m scripts.backfill", 404)
        return day

    def _resolve_range(self, start, end, default_days: int = DEFAULT_RANGE_DAYS) -> tuple[date, date]:
        end = end or self._resolve_day(None)
        start = start or end - timedelta(days=default_days)
        if start > end:
            raise AppError("invalid_input", "start phải ≤ end", 422)
        return start, end


def _index_of(points: list[FlowPoint], day: date) -> int | None:
    for i in range(len(points) - 1, -1, -1):
        if points[i].date == day:
            return i
        if points[i].date < day:
            return None
    return None


def _intraday_out(r: IntradayRoom) -> IntradayPointOut:
    return IntradayPointOut(symbol=r.symbol, ts=r.ts, fbuy_val=r.fbuy_val, fsell_val=r.fsell_val, net_val=r.net_val,
                            room_left=r.room_left, session_flag=r.session_flag, source=r.source)


def _point_out(p: FlowPoint) -> FlowPointOut:
    return FlowPointOut(date=p.date, close_adj=p.close_adj, pct_change=p.pct_change, net_val=p.net_val,
                        net_intensity=p.net_intensity, cum_net_5=p.cum_net_5, cum_net_20=p.cum_net_20,
                        streak=p.streak, room_used_pct=p.room_used_pct, room_speed_5=p.room_speed_5,
                        deal_val=p.deal_val)
