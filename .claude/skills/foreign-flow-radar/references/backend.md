# Backend — FastAPI, repository pattern, Postgres

## Lớp và luồng phụ thuộc

```
router.py ──Depends(container.x_service)──► service.py ──► repositories/base.py (Protocol)
                                                │                 ├─ sql/      (Postgres thật, SQLite trong test)
                                                │                 └─ memory/   (repo giả cho test service)
                                                └─► hàm thuần: flow/indicators.py, alert/rules.py,
                                                    ingest/cleaning.py, recorder/parse.py, anomaly/features.py+model.py
```

- `src/container.py` là **nơi duy nhất** tạo engine, `SSIClient`, repo và service (`@lru_cache` cho engine/client).
  Test thay bằng `app.dependency_overrides[container.flow_service] = lambda: FlowService(memory repos...)`.
- `src/core/config.py`: `Settings` (frozen dataclass) đọc env + `.env`; biến môi trường thật (Compose) thắng `.env`.
  Biến: `DATABASE_URL` (mặc định `localhost:5434`), `API_URL`, `SSI_API_KEY`, `SSI_API_SECRET`, `SSI_API_URL`,
  `SSI_STREAM_URL`, `SSI_USER_AGENT`, `DATA_DIR`, `MODEL_DIR`, `RECORDER_TOPICS`, `LOG_LEVEL`. `now_vn()` = giờ VN.
- `src/core/errors.py`: mọi lỗi → `{"error": {"code", "message"}}`. `AppError(code, message, status)`;
  validation → `invalid_input` 422; lỗi lạ → `internal_error` 500 (đã log).
- `src/core/schemas.py`: response danh sách luôn là `ListOut[T] = {"as_of": date|datetime|None, "data": [...]}`.

## Đơn vị (domain/models.py)

Tiền = **đồng** (int/BIGINT), khối lượng = cổ phiếu, % = phần trăm (1.5 nghĩa là 1,5%). UI chia 1e9 để ra "tỷ".
`net_val = fbuy_val − fsell_val`, trả `None` nếu một trong hai thiếu.

Dataclass: `Security`, `DailyForeign` (một mã × một phiên), `IntradayRoom` (luỹ kế trong phiên tới `ts`),
`IndexIntraday`, `IndexDaily`, `Alert` (gộp mọi lý do của một mã/phiên).

## Bảng DB (repositories/sql/tables.py — SQLAlchemy Core, không ORM)

| Bảng | Khoá chính | Cột chính |
|---|---|---|
| `securities` | symbol | board, type, name, icb_code, icb_name, sector, in_vn30, listed_share |
| `daily_foreign` | (date, symbol) | close_adj, pct_change, match_vol/val, fbuy_vol/val, fsell_vol/val, deal_vol/val, room_total, room_left |
| `intraday_room` | (symbol, ts) | fbuy/fsell vol/val **luỹ kế**, room_total, room_left, session_flag, source (NULL = bộ ghi SSI, `sqlite_ngoai` = nhập file ngoài) |
| `index_daily` | (index_code, date) | close, pct, advances, declines, unchanged, foreign_net_val, prop_net_val |
| `index_intraday` | (index_code, ts) | value, pct, advances, declines, session_flag |
| `alerts` | id | date, symbol, level, source (zscore/rule/iforest), direction, score, reasons_json, pt_dominated, created_at |
| `model_runs` | id | trained_at, params_json, metrics_json, path (chỉ tên file) |
| `connection_log` | id | ts, kind, detail (chưa dùng nhiều — sự kiện thật nằm trong `_events.jsonl`) |

- Thời gian lưu `TIMESTAMPTZ`; JSON là JSONB trên Postgres, JSON thường trên SQLite.
- `upsert.py`: `INSERT ... ON CONFLICT DO UPDATE` cho Postgres + SQLite, chia lô 1.000 dòng.
- `create_schema()` tạo bảng thiếu và `add_missing_columns()` thêm cột MỚI nullable vào bảng đã có (ALTER ADD COLUMN).
  Không xoá/đổi kiểu cột — đổi kiểu vẫn cần `init_db --recreate <bảng>` (hỏi người dùng trước). Chưa có Alembic.
- Truy cập DB trực tiếp: `docker compose exec -T db psql -U foreign_flow -d foreign_flow -c "..."`.

## Danh sách API

| Method & path | Tham số | Ghi chú |
|---|---|---|
| `GET /flow/intraday-days` | `start, end` (mặc định 90 ngày) | Các ngày có dữ liệu trong phiên, mới nhất trước |
| `GET /flow/intraday-alerts` | `date, include_all` | Cảnh báo trong phiên (`modules/flow/intraday_alerts.py`): ròng từ đầu phiên / TB \|ròng\| một ngày của 20 phiên TRƯỚC (số cuối ngày, không cần lịch sử trong phiên). ≥2 lần "Chú ý", ≥3 "Mạnh", bỏ qua \|ròng\| < 10 tỷ. Có `first_crossed`, `crossed_at_start` (máy bật muộn), `exceeds_max`. Tính tại chỗ, không ghi bảng alerts. Thử 9 ngày 11/2026: 2–6 mã/ngày |
| `GET /health` | – | `status` ok/degraded **chỉ theo `db_ok` và `ssi_token_ok`** (bộ ghi là tuỳ chọn), `db_ok`, `ssi_token_ok`, `ws_connected` (status file tươi ≤ 180 s — heartbeat vẫn làm tươi khi SSI im lặng), **`room_stale`** (trong giờ khớp lệnh > 180 s không có room → degraded), `last_room_ts`, `last_daily_date`, `daily_stale` + `expected_daily_date` (chỉ thông tin; ngày lễ cũng bật). Giờ giao dịch: `src/core/market_hours.py` |
| `GET /health/stream` | `limit=12` | Luồng WebSocket: connected, session_open, last_message_at, seconds_since_last, messages_today, recent (bản tin room vừa nhận, đọc đuôi file thô `raw.tail_records`) — trang Trong phiên làm mới mỗi 3 giây |
| `GET /flow/net-history` | `end?` | Ròng cả rổ VN30 từng phiên từ đầu dữ liệu: số phiên mua/bán ròng, tổng ròng, theo năm (dòng "Bối cảnh") |
| `GET /health/data-quality` | `date` | Từ file thô: messages, symbols_received/expected, missing, duplicates, decreasing_cumulative, disconnects, end_of_day |
| `POST /ingest/securities` | `{board="HOSE", basket="VN30"}` | Danh mục + cờ VN30 (có chốt chặn glitch rổ, xem ssi.md) |
| `POST /ingest/daily` | `{start, end, symbols? \| basket?}` | securitiesSummary từng mã; một mã lỗi không hỏng cả lượt |
| `POST /ingest/index` | `{index, start, end}` | indexSummary từng ngày thường |
| `GET /securities` | `basket`, `sector` | |
| `GET /sectors` | `basket=VN30` | |
| `GET /flow/summary` | `date` | Tổng ròng VN30, số mã mua/bán, ngành mua/bán mạnh nhất, tổng thoả thuận |
| `GET /flow/ranking` | `date, side=buy\|sell, limit 1–30, window 1\|5\|20` | |
| `GET /flow/symbol/{symbol}` | `start, end` (mặc định 90 ngày) | Chuỗi FlowPoint đầy đủ chỉ báo |
| `GET /flow/intraday` | `date` (mặc định hôm nay) | Bản tin mới nhất của từng mã VN30, sắp theo ròng |
| `GET /flow/intraday/{symbol}` | `date` | Mọi bản tin trong ngày của một mã |
| `GET /flow/sector-heatmap` | `start, end` (mặc định 30 ngày) | `{sectors, dates, values[i][j]}`; ô `null` = cả ngành không có số |
| `GET /market/index` | `index=VNINDEX\|VN30, start, end` | Mặc định 90 ngày |
| `GET /market/live` | `index, date` | Giá trị chỉ số mới nhất trong phiên |
| `GET /alerts` | `date, level, symbol, sector, days 1–365` | Bỏ trống `date` = ngày có cảnh báo mới nhất |
| `POST /alerts/run` | `{date? \| start?, end?}` | Tính lại z-score + luật, không trùng |
| `GET /alerts/config` | – | Ngưỡng `AlertConfig` |
| `POST /anomaly/train` | `{train_end, valid_end, contamination=0.02, seed=42}` | ~10–20 s, rồi publish cờ ngoài mẫu |
| `GET /anomaly/scores` | `date, run_id, only_anomalies` | Điểm + 3 đặc trưng lệch nhất |
| `GET /anomaly/evaluation` | `run_id` | Chỉ số ngoài mẫu IF vs baseline |
| `GET /report/daily.pdf` | `date` (bỏ trống = phiên mới nhất) | `application/pdf`, `ffr_<ngày>.pdf`; ngày không có số khối ngoại → 404 `no_data` |

### Báo cáo PDF (modules/report/)

- `service.py` `ReportService.build/pdf` gom số từ `FlowService` (summary, ranking top 5), `AlertService.list(day)`,
  `AnomalyService.scores(only_anomalies)` và hàm chất lượng bản tin (`container._quality_check`). Phần học máy / chất
  lượng lỗi thì chỉ ghi chú, không hỏng báo cáo.
- `pdf.py` dựng bằng **fpdf2** (thuần Python). Font **DejaVu Sans nhúng ở `assets/fonts/`** (Dockerfile `COPY assets`),
  không dùng Helvetica (thiếu tiếng Việt), không dùng plotly + kaleido (cần Chrome). Số/ngày qua `src/core/formatting.py`.
- Test: `tests/test_report.py` (pypdf đọc ngược chữ có dấu, 404, AppTest nút trên dashboard).

Mã lỗi hay gặp: `no_data` 404, `not_found` 404, `invalid_input` 422, `no_securities` 409, `unknown_basket` 400,
`source_empty` 502, `ssi_not_configured` / `not_configured` 503, `no_model` 404, `model_missing` 410,
`not_enough_data` 422.

## Chỉ báo khối ngoại (modules/flow/indicators.py — hàm thuần, không nhìn trước)

| Chỉ báo | Công thức |
|---|---|
| `net_val` | fbuy_val − fsell_val |
| `total_val` | match_val + (deal_val or 0) |
| `net_intensity` | net_val / total_val × 100 — mẫu gồm thoả thuận vì số khối ngoại SSI gồm thoả thuận → nằm trong [−100, 100] |
| `cum_net_5`, `cum_net_20` | tổng net 5/20 phiên gần nhất gồm t; thiếu phiên hoặc có None → None |
| `streak` | +n mua ròng n phiên liên tiếp, −n bán ròng; 0 nếu net = 0 hoặc thiếu |
| `room_used_pct` | (room_total − room_left) / room_total × 100 |
| `room_speed_5` | room_used_pct(t) − room_used_pct(t−5), điểm % |

`FlowService` lấy thêm 45 ngày lịch trước `start` để đủ cửa sổ 20 phiên. Ngành lấy từ `securities.sector`;
mã không có ngành → "Chưa phân ngành". Heatmap sắp ngành theo tổng |net| giảm dần.

## Luật cảnh báo (modules/alert/rules.py, `AlertConfig`)

| Lý do | Điều kiện | Mức |
|---|---|---|
| z-score | z = (net_t − mean)/std của **20 phiên trước t** (std mẫu, cần đủ 20 phiên, std > 0) | \|z\| ≥ 2 medium, ≥ 3 high |
| Chuỗi | báo ở **mốc**: \|streak\| = 5 → low; = 10, 15, 20… → medium (không báo mỗi ngày) | |
| Room | room_used_pct ≥ 95 **và** room_speed_5 > 0 | low; tăng ≥ 1 điểm % → medium |

- Gộp một cảnh báo / mã / phiên, mức = cao nhất; **≥ 2 lý do mà cao nhất là medium → high**.
- `direction` theo dấu net phiên t (net = 0 thì theo dấu streak). `source` = "zscore" nếu có lý do z, ngược lại "rule".
- `pt_dominated` = deal_val / total_val ≥ 0,5 (xấp xỉ, vì SSI không tách thoả thuận của khối ngoại).
- Mã kín room đứng yên (MWG 100%) không báo — trạng thái, không phải sự kiện.
- `AlertService.run` lấy thêm 60 ngày lịch trước `start`, ghi bằng `replace_range(start, end, ["zscore","rule"], ...)`.
  Cờ học máy (`source="iforest"`, luôn high) do `AnomalyService.publish_alerts` ghi riêng.

## Ingest (modules/ingest/)

- `IngestService(source, securities_repo, daily_repo, index_repo, sector_overrides)` — `source` là Protocol
  `MarketDataSource` (SSIClient thật hoặc nguồn giả trong test).
- `ingest_securities`: thành phần rổ qua `_basket_members()` (chốt chặn: SSI trả < nửa danh sách đang có → giữ danh
  sách DB, rồi tới `config/sectors_vn30.csv`), danh mục HOSE, chỉ giữ `stockType == "Stock"`.
- `ingest_daily`: `cleaning.clean_daily` → upsert. `ingest_index`: lặp thứ 2–6, tự tính % từ phiên trước.
- Ngành: `sectors.py` gộp icbCode 4 số lên **ICB supersector** theo 2 số đầu (83 → Ngân hàng, 95 → Công nghệ,
  13 → Hoá chất…); CSV `config/sectors_vn30.csv` ghi đè. Lập lại CSV: `python -m scripts.build_sectors`.

## Recorder → processor (modules/recorder/)

- `raw.py` `RawRecorder`: ghi `{"recv_ts", "msg"}` mỗi dòng, flush ngay, tách file theo loại topic và ngày VN:
  `data/raw/<ngày>/room.jsonl`, `indexsummary.jsonl`, `market.jsonl`, `_events.jsonl`;
  `data/raw/_status.json` (connected, topics.count/last_ts, last_event) cập nhật ≤ 5 s một lần — `/health` đọc file này.
- `parse.py`: hàm thuần raw → domain (định dạng bản tin: xem ssi.md). `cumulative_drop` phát hiện luỹ kế bị giảm.
- `process.py` `RawProcessor`: giữ offset từng file, chỉ đọc dòng đã có `\n`; gắn `session_flag` = cờ `market.flag`
  HOSE gần nhất trước bản tin; bỏ bản tin trùng y hệt; upsert theo (symbol, ts) nên chạy lại không trùng.
- `quality.py` `check_day`: tính lại từ file thô — thiếu mã, trùng, luỹ kế giảm, khoảng mất kết nối, đối chiếu bản tin
  room cuối ngày với `daily_foreign` (lệch ròng %). `daily_job` ghi ra `data/raw/<ngày>/_quality.json`.

## Test

- `tests/conftest.py`: fixture `settings` (SQLite `sqlite://`, tmp data_dir), `Clock` giả.
- Repo SQL test trên SQLite in-memory; service test bằng `src/repositories/memory/`; SSI test bằng
  `httpx.MockTransport` và WebSocket giả (`connect=` inject vào `MarketStream`).
- Chạy: `.\.venv\Scripts\python.exe -m pytest -q` (≈ 120 test, vài giây).

## Thêm một endpoint — checklist

1. Hàm thuần (nếu có công thức) + test.
2. Thêm method vào Protocol trong `repositories/base.py`, cài ở `sql/` **và** `memory/`.
3. Method service; lỗi bằng `AppError`.
4. Pydantic schema trong `schemas.py`; danh sách → `ListOut[...]`.
5. Route trong `router.py` với `Depends(container.x_service)`; router mới → thêm vào vòng `include_router` ở `api/main.py`.
6. Test API bằng `TestClient` + `dependency_overrides`.
7. Rebuild: ngoài giờ `docker compose up -d --build`; trong giờ xem luật số 1 trong SKILL.md.
