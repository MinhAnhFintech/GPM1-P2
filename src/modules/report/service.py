"""Báo cáo cuối ngày: gom số liệu từ các service sẵn có (cùng công thức với API/dashboard) rồi dựng PDF.

Ngày không có số liệu khối ngoại (cuối tuần, ngày lễ, chưa cập nhật) → AppError 404, không trả PDF rỗng.
Phần học máy và chất lượng bản tin là phụ: lỗi ở đó chỉ ghi chú trong báo cáo, không làm hỏng cả báo cáo.
"""
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Callable

from src.core.config import now_vn
from src.core.errors import AppError
from src.core.formatting import date_short
from src.modules.alert.schemas import AlertOut
from src.modules.alert.service import AlertService
from src.modules.anomaly.schemas import AnomalyScoreOut
from src.modules.anomaly.service import AnomalyService
from src.modules.flow.schemas import NetHistoryOut, RankingRow
from src.modules.flow.service import FlowService
from src.modules.report import pdf
from src.repositories.base import DailyForeignRepository, SecurityRepository

log = logging.getLogger(__name__)
TOP_N = 5


@dataclass(frozen=True)
class DailyReport:
    day: date
    generated_at: datetime
    total_buy: int                    # tổng trên các mã có đủ số mua và bán (cùng tập với total_net)
    total_sell: int
    total_net: int
    total_deal: int                   # thoả thuận cả rổ, mọi nhà đầu tư
    net_buy_count: int
    net_sell_count: int
    symbols_with_data: int
    symbols_expected: int
    missing_daily: list[str]          # mã VN30 không có số khối ngoại cuối ngày (SSI để trống / thiếu dòng)
    top_buy: list[RankingRow]
    top_sell: list[RankingRow]
    alerts: list[AlertOut]
    anomalies: list[AnomalyScoreOut] | None
    anomaly_note: str | None = None   # lý do không có phần học máy (chưa có mô hình…)
    intraday: dict | None = None      # kết quả recorder.quality.check_day, None nếu không đọc được
    sectors: dict[str, str | None] = field(default_factory=dict)
    history: NetHistoryOut | None = None   # bối cảnh dài hạn tới phiên này (vì sao số âm nhiều); None nếu lỗi


class ReportService:
    def __init__(self, daily: DailyForeignRepository, securities: SecurityRepository, flow: FlowService,
                 alerts: AlertService, anomaly: AnomalyService | None = None,
                 quality: Callable[[date], dict] | None = None, clock: Callable[[], datetime] = now_vn):
        self._daily, self._securities, self._flow = daily, securities, flow
        self._alerts, self._anomaly, self._quality, self._clock = alerts, anomaly, quality, clock

    def build(self, day: date | None = None) -> DailyReport:
        day = day or self._daily.latest_date()
        if day is None:
            raise AppError("no_data", "Chưa có dữ liệu khối ngoại: chạy python -m scripts.backfill", 404)
        sectors = {s.symbol: s.sector for s in self._securities.list(in_vn30=True)}
        all_rows = self._daily.get_range(list(sectors), day, day)
        rows = [r for r in all_rows if r.net_val is not None]
        if not rows:
            if all_rows:   # có phiên (có giá) nhưng SSI để trống mua/bán khối ngoại, ví dụ 09/04/2025
                reason = "SSI để trống số liệu khối ngoại của phiên này"
            else:
                reason = "ngày cuối tuần" if day.weekday() >= 5 else "ngày nghỉ hoặc chưa cập nhật"
            raise AppError("no_data", f"Không có số liệu khối ngoại phiên {date_short(day)} ({reason}): "
                                      "không tạo báo cáo.", 404)
        have = {r.symbol for r in rows}
        summary = self._flow.summary(day)
        return DailyReport(
            day=day, generated_at=self._clock(),
            total_buy=sum(r.fbuy_val for r in rows), total_sell=sum(r.fsell_val for r in rows),
            total_net=summary.total_net_val, total_deal=summary.total_deal_val,
            net_buy_count=summary.net_buy_count, net_sell_count=summary.net_sell_count,
            symbols_with_data=len(rows), symbols_expected=len(sectors),
            missing_daily=sorted(set(sectors) - have),
            top_buy=self._flow.ranking(day, "buy", TOP_N, 1).data,
            top_sell=self._flow.ranking(day, "sell", TOP_N, 1).data,
            alerts=self._alerts.list(day).data,   # luôn truyền ngày cụ thể (bỏ trống = ngày có cảnh báo mới nhất)
            **self._anomalies(day), intraday=self._intraday(day), sectors=sectors, history=self._history(day),
        )

    def pdf(self, day: date | None = None) -> tuple[date, bytes]:
        report = self.build(day)
        return report.day, pdf.render(report)

    # ------------------------------------------------------------------ phần phụ
    def _anomalies(self, day: date) -> dict:
        if self._anomaly is None:
            return {"anomalies": None, "anomaly_note": "Chưa cấu hình mô hình học máy."}
        try:
            return {"anomalies": self._anomaly.scores(day, only_anomalies=True).data, "anomaly_note": None}
        except AppError as err:
            if err.code in ("no_model", "model_missing"):
                return {"anomalies": None, "anomaly_note": "chưa có mô hình học máy đã huấn luyện."}
            return {"anomalies": None, "anomaly_note": err.message}

    def _history(self, day: date) -> NetHistoryOut | None:
        try:
            return self._flow.net_history(day)
        except AppError as err:   # phần phụ: thiếu bối cảnh không được làm hỏng báo cáo
            log.warning("Không tính được bối cảnh dài hạn tới %s: %s", day, err.message)
            return None

    def _intraday(self, day: date) -> dict | None:
        if self._quality is None:
            return None
        try:
            return self._quality(day)
        except Exception as err:  # noqa: BLE001 — chất lượng bản tin là phần phụ, không được làm hỏng báo cáo
            log.warning("Không đọc được chất lượng bản tin ngày %s: %s", day, err)
            return None
