# Kế hoạch triển khai Foreign Flow Radar

Nov 6, 2026 · @Minh

*Kế hoạch code cho đề bài "Ra-đa khối ngoại và cảnh báo (SSI)". Backend FastAPI theo repository pattern, frontend Streamlit gọi backend qua HTTP. Đề nghị Minh duyệt mục 4 (danh sách API) trước khi code.*

## 1. Nguyên tắc

- **Dễ trước, khó sau:** REST lịch sử → chỉ báo → dashboard → cảnh báo thống kê → realtime → học máy.
- **Ngoại lệ bắt buộc:** dữ liệu `room` trong phiên không ghi là mất, nên ngay giai đoạn 0 chạy một **bộ ghi thô** (chỉ lưu JSON nguyên bản ra file). Phần xử lý, kết nối lại đầy đủ, hiển thị realtime để giai đoạn 4. Như vậy đến lúc làm ML đã có sẵn 10+ phiên.
- **Phụ thuộc một chiều:** `api` → `services` → `repositories` → DB. `services` không biết SQL, `api` không biết SSI.
- Mỗi giai đoạn kết thúc bằng một thứ chạy được và có test.

## 2. Kiến trúc và module

```
foreign-flow-radar/
├── src/
│   ├── core/            # config (.env), logging, timezone UTC+7, lỗi chung
│   ├── ssi/             # adapter SSI: auth token, REST client (rate limit, retry), WS client (reconnect)
│   ├── domain/          # dataclass/pydantic: Security, DailyForeign, IntradayRoom, IndexDaily, Alert
│   ├── repositories/
│   │   ├── base.py      # interface (ABC/Protocol)
│   │   ├── sql/         # cài đặt SQLAlchemy, chạy trên Postgres (DATABASE_URL)
│   │   └── memory/      # repo giả in-memory cho unit test
│   ├── modules/
│   │   ├── ingest/      # tải lịch sử REST → làm sạch → repo
│   │   ├── recorder/    # ghi WebSocket room, indexsummary, market.flag
│   │   ├── flow/        # chỉ báo khối ngoại (NET, cường độ, chuỗi, room, ngành)
│   │   ├── market/      # bối cảnh chỉ số, độ rộng
│   │   ├── alert/       # z-score, luật cảnh báo, mức ưu tiên, lý do
│   │   ├── anomaly/     # đặc trưng, Isolation Forest, đánh giá ngoài mẫu
│   │   └── health/      # trạng thái kết nối, chất lượng dữ liệu
│   ├── container.py     # composition root: lắp repo/SSI client vào service cho router
│   ├── api/             # FastAPI app, gom router của các module
│   └── app/             # Streamlit, chỉ gọi API backend
├── scripts/             # backfill.py, run_recorder.py, train_anomaly.py
├── tests/
├── docker-compose.yml   # Postgres 16, cổng 5434
└── .env.example         # mẫu cấu hình, copy thành .env
```

**Cơ sở dữ liệu: Postgres** (chạy bằng `docker compose up -d`). Lý do chọn thay vì SQLite: từ GD 5 recorder ghi liên tục trong phiên, cùng lúc với API, `POST /alerts/run` và `backfill.py`. SQLite chỉ cho một tiến trình ghi tại một thời điểm nên dễ gặp lỗi `database is locked`. Postgres còn có `TIMESTAMPTZ` cho thời gian UTC+7 và `JSONB` cho `reasons_json`, `params_json`. Code chỉ đi qua SQLAlchemy nên vẫn có thể trỏ `DATABASE_URL` sang `sqlite://` khi cần chạy thử nhanh.

Mỗi module trong `modules/` có cùng khuôn: `service.py` (logic), `schemas.py` (input/output), `router.py` (FastAPI). Service nhận repository qua constructor (dependency injection) nên test được bằng repo giả (in-memory).

### 2.1. Repository (interface)

| Repository | Hàm chính | Bảng |
| --- | --- | --- |
| `SecurityRepository` | `upsert_many(list[Security])`, `list(board, in_vn30, sector)`, `get(symbol)` | `securities(symbol PK, board, type, name, icb_code, icb_name, sector, in_vn30, listed_share)` |
| `DailyForeignRepository` | `upsert_many(rows)`, `get_range(symbols, start, end)`, `latest_date()` | `daily_foreign(date, symbol PK, close_adj, pct_change, match_vol, match_val, fbuy_vol, fbuy_val, fsell_vol, fsell_val, deal_vol, deal_val, room_total, room_left)` |
| `IntradayRoomRepository` | `append_many(rows)`, `get_day(symbol, date)`, `last_ts(symbol)` | `intraday_room(ts, symbol PK, fbuy_vol, fbuy_val, fsell_vol, fsell_val, room_total, room_left, session_flag)` |
| `IndexRepository` | `upsert_daily`, `append_intraday`, `get_range(index, start, end)` | `index_daily`, `index_intraday` |
| `AlertRepository` | `save_many(alerts)`, `query(date, level, symbol)` | `alerts(id, date, symbol, level, source, score, reasons_json)` |
| `ModelRunRepository` | `save(run)`, `latest()` | `model_runs(id, trained_at, params_json, metrics_json, path)` |
| `HealthRepository` | `log_event(kind, detail)`, `recent()` | `connection_log` |

### 2.2. Dữ liệu SSI đã kiểm chứng (07–08/11/2026)

- `securitiesByBoard?index=VN30` trả đúng 30 mã VN30 kèm `icbCode`/`icbName` (ICB cấp 4). Ngành dùng trên dashboard = ICB supersector (2 số đầu `icbCode`), lưu ở `config/sectors_vn30.csv` (sửa tay được). Thành phần VN30 là danh sách **hiện tại**, áp cho cả lịch sử 1 năm (thiên lệch sống sót đã biết).
- `securitiesSummary` có lịch sử từ 2024, một lần gọi trả cả khoảng ngày. Có khối ngoại mua/bán (KL, giá trị), room, và **tổng** thoả thuận (`totalDeal`) — SSI **không tách** thoả thuận của khối ngoại, nên cột `pt_fbuy_val/pt_fsell_val` đổi thành `deal_vol/deal_val` và cờ `pt_dominated` là xấp xỉ (xem mục 4.6).
- `indexSummary` chỉ trả **một phiên mỗi lần gọi** (tham số `tradingDate`), ngày nghỉ trả null. `indexValue` luôn đúng; `indexChange`, `%`, độ rộng **sai thang đo trước 05/2025** → % tự tính từ `indexValue`, độ rộng chỉ giữ từ 01/05/2025. VN30 không có độ rộng (SSI trả 0/0/0 → lưu null).
- `ohlc` không cần: `securitiesSummary` đã có giá đóng cửa điều chỉnh.

## 3. Các giai đoạn

| GD | Nội dung | Độ khó | Kết quả kiểm tra được |
| --- | --- | --- | --- |
| 0 | Khung dự án, config, logging, auth SSI, Postgres (docker-compose) + schema DB, **bộ ghi thô `room.VN30@*`** | Dễ | Token lấy được; `GET /health` báo `db_ok`; file JSON `room` tăng mỗi phiên |
| 1 | Module `ingest`: tải `securitiesByBoard`, `securitiesSummary` 1 năm, `indexSummary`, `ohlc` 1d → làm sạch → repo | Dễ | `scripts/backfill.py` chạy lại không tạo trùng; test làm sạch |
| 2 | Module `flow` + `market`: NET, cường độ, luỹ kế 5/20, chuỗi, room, ngành; API GET tương ứng | Dễ – TB | Unit test công thức; đối chiếu 3 mã × 3 ngày với CafeF |
| 3 | Dashboard Streamlit bản 1: KPI, bảng xếp hạng, heatmap ngành, đồ thị theo ngày, bộ lọc, mục phương pháp | TB | Chạy được ngoài giờ bằng dữ liệu đã lưu |
| 4 | Module `alert`: z-score không nhìn trước, luật chuỗi/room, 3 mức ưu tiên + lý do | TB | Test z-score dùng dữ liệu trước ngày t; bảng cảnh báo trên UI |
| 5 | Module `recorder` hoàn chỉnh: parse bản tin thô → `intraday_room`, kết nối lại, chống trùng, kiểm tra luỹ kế không giảm, `market.flag`, `indexsummary`; module `health`; trang realtime | Khó | Thử ngắt mạng giữa phiên; tổng `room` cuối ngày khớp `securitiesSummary` |
| 6 | Module `anomaly`: đặc trưng, Isolation Forest, chia theo thời gian, so baseline, đối chiếu sự kiện, gộp vào cảnh báo mức Cao | Khó nhất | Báo cáo metric ngoài mẫu; thử đổi seed |
| 7 | Hoàn thiện: xử lý lỗi UI, README, test bổ sung, báo cáo, video demo | TB | Người khác clone về chạy được theo README |

## 4. Danh sách API backend

Tất cả trả JSON, thời gian theo `Asia/Ho_Chi_Minh`, ngày dạng `YYYY-MM-DD`, tiền tính bằng VND. Lỗi trả `{"error": {"code", "message"}}`. Mọi response có `as_of` (thời điểm dữ liệu mới nhất): API trả danh sách bọc thành `{"as_of", "data": [...]}`, API trả object thì `as_of` là một trường của object.

### 4.1. Health (GD 0, 5)

| API | Input | Output |
| --- | --- | --- |
| `GET /health` | – | `{status, db_ok, ssi_token_ok, ws_connected, last_room_ts, last_daily_date, as_of}` |
| `GET /health/data-quality` | `date?` (mặc định hôm nay) | `{date, messages, symbols_expected, symbols_received, missing[], duplicates_dropped, decreasing_cumulative[{symbol, count}], disconnects[{from, to}], end_of_day[{symbol, room_net_val, summary_net_val, net_diff_pct, …}]}` |

### 4.2. Ingest (GD 1) – nội bộ, dùng cho script/quản trị

| API | Input | Output |
| --- | --- | --- |
| `POST /ingest/securities` | `{board: "HOSE", basket: "VN30"}` | `{inserted, updated, basket_size}` |
| `POST /ingest/daily` | `{symbols?: [..], basket?: "VN30", start, end}` | `{rows_upserted, symbols_ok, symbols_failed[], issues[], duration_s}` |
| `POST /ingest/index` | `{index: "VNINDEX", start, end}` | `{rows_upserted, days_failed[], duration_s}` |

### 4.3. Securities

| API | Input | Output |
| --- | --- | --- |
| `GET /securities` | `basket?=VN30`, `sector?` | `[{symbol, board, sector, in_vn30}]` |
| `GET /sectors` | – | `[{sector, symbols[]}]` |

### 4.4. Flow – khối ngoại (GD 2)

| API | Input | Output |
| --- | --- | --- |
| `GET /flow/summary` | `date?` (mặc định phiên mới nhất) | `{date, as_of, total_net_val, net_buy_count, net_sell_count, symbols, top_buy_sector:{sector, net_val}, top_sell_sector, total_deal_val}` (KPI cho dashboard) |
| `GET /flow/ranking` | `date?`, `side=buy\|sell`, `limit=10`, `window=1\|5\|20` | `[{symbol, sector, net_val, net_intensity, streak, room_used_pct}]` (`net_val` = tổng ròng `window` phiên) |
| `GET /flow/symbol/{symbol}` | `start?`, `end?` (mặc định 90 ngày) | `[{date, close_adj, pct_change, net_val, net_intensity, cum_net_5, cum_net_20, streak, room_used_pct, room_speed_5, deal_val}]` |
| `GET /flow/sector-heatmap` | `start?`, `end?` (mặc định 30 ngày) | `{as_of, sectors[], dates[], values[[net_val]]}` |
| `GET /flow/intraday` | `date?` (mặc định hôm nay) | `[{symbol, ts, fbuy_val, fsell_val, net_val, room_left, session_flag}]` — bản tin mới nhất từng mã VN30, ròng giảm dần (GD 5) |
| `GET /flow/intraday/{symbol}` | `date?` | cùng dạng, mọi bản tin của mã trong ngày (GD 5) |

Công thức (`src/modules/flow/indicators.py`, chỉ dùng dữ liệu đến phiên t): `net_val` = mua − bán (SSI **gồm cả thoả thuận**, xem [docs/doi-chieu-cafef.md](docs/doi-chieu-cafef.md)); `net_intensity` = `net_val` / (giá trị khớp + thoả thuận) × 100; `cum_net_5/20` = tổng 5/20 phiên, chưa đủ phiên → null; `streak` = +n/−n phiên mua/bán ròng liên tiếp; `room_used_pct` = (tổng room − room còn lại) / tổng room × 100; `room_speed_5` = thay đổi `room_used_pct` sau 5 phiên (điểm %).

### 4.5. Market (GD 2, 5)

| API | Input | Output |
| --- | --- | --- |
| `GET /market/index` | `index=VNINDEX`, `start`, `end` | `[{date, close, pct, advances, declines, unchanged, foreign_net_val, prop_net_val}]` (độ rộng chỉ trả từ 05/2025, khối ngoại từ 11/2024, còn lại `null`) |
| `GET /market/live` | `index=VNINDEX`, `date?` | `{index, ts, value, pct, advances, declines, session_flag}` (từ bản tin `indexsummary`; 404 nếu chưa có) |

### 4.6. Alert (GD 4, bổ sung ML ở GD 6)

| API | Input | Output |
| --- | --- | --- |
| `GET /alerts` | `date?` (mặc định ngày có cảnh báo mới nhất), `days=1`, `level?=high\|medium\|low`, `symbol?`, `sector?` | `[{id, date, symbol, sector, level, source: "zscore"\|"rule"\|"iforest", direction: "buy"\|"sell", score, reasons:[{indicator, value, threshold, level, text}], pt_dominated}]` |
| `POST /alerts/run` | `{date?}` hoặc `{start, end}` | `{start, end, created, by_level:{high, medium, low}}` (chạy lại không trùng) |
| `GET /alerts/config` | – | `{z_threshold: 2, z_high: 3, streak_min: 5, room_used_max: 95, room_speed_min: 1, window: 20, pt_share: 0.5}` |

Luật (`src/modules/alert/rules.py`): z-score so với 20 phiên **trước** t; luật chuỗi báo ở **mốc** 5, 10, 15… phiên; luật room chỉ báo khi room ≥ 95% **và còn tăng**. Hai luật sau báo theo sự kiện chứ không lặp mỗi ngày cho trạng thái kéo dài (bản đầu báo mỗi ngày cho 2.733 cảnh báo/năm, bản này 1.293). `pt_dominated` = thoả thuận ≥ 50% giá trị giao dịch của mã (xấp xỉ, vì SSI không tách thoả thuận của khối ngoại).

### 4.7. Anomaly – học máy (GD 6)

| API | Input | Output |
| --- | --- | --- |
| `POST /anomaly/train` | `{train_end?, valid_end?, contamination=0.02, seed=42}` (mặc định valid, test mỗi phần 6 tháng cuối) | `{run_id, n_train, n_valid, n_test, params, trained_at}`; ghi cờ ngoài mẫu vào `alerts` (mức Cao, `source=iforest`) |
| `GET /anomaly/scores` | `date?`, `run_id?`, `only_anomalies?` | `[{date, symbol, score, is_anomaly, top_features:[{name, label, value, z}]}]` |
| `GET /anomaly/evaluation` | `run_id?` | `{run_id, params, test_period, event_threshold, iforest:{n, n_flags, flag_rate, event_base_rate, event_hit_rate, lift, fwd_ret_diff, p_value, fwd_abs_diff, p_value_abs}, baseline:{…}, seed_stability:{seeds, jaccard_mean, jaccard_min}}` |

"Sự kiện" = |lợi suất vượt VN30 trong 5 phiên tới| ≥ phân vị 90% của tập train (SSI không có dữ liệu tin tức). Baseline z-score được gắn đúng số cờ của Isolation Forest trên test để so cùng tỷ lệ.

## 5. Luồng SSI → module

| Nguồn SSI | Module | Repository |
| --- | --- | --- |
| `securitiesByBoard` | ingest | Security |
| `securitiesSummary` | ingest | DailyForeign |
| `indexSummary` | ingest | Index |
| WS `room.VN30@*` | recorder → processor | IntradayRoom |
| WS `indexsummary.VNINDEX`, `market.flag` | recorder → processor | IndexIntraday, `session_flag` của IntradayRoom |

## 6. Quyết định đã chốt

- Danh sách API mục 4: giữ khung ban đầu, điều chỉnh theo dữ liệu SSI thật (thoả thuận, độ rộng, `as_of`); thêm `GET /flow/intraday` (toàn rổ) cho trang realtime.
- Phân ngành: `config/sectors_vn30.csv`, ICB supersector suy từ `icbCode` của SSI (`python -m scripts.build_sectors`), sửa tay được.
- Bộ ghi thô chạy từ 07/11/2026 (Docker, tự khởi động lại).
- CSDL: Postgres (xem mục 2).

## 7. Tiến độ (08/11/2026)

| GD | Trạng thái |
| --- | --- |
| 0–4 | Xong, kiểm chứng trên dữ liệu thật (backfill từ 2024, đối chiếu CafeF 8/9 khớp) |
| 5 | Xong phần code + test. **Chờ phiên thật đầu tiên (09/11/2026)** để xác nhận định dạng `room` (luỹ kế?), trường của `indexsummary`, và đối chiếu cuối ngày với `securitiesSummary` (`GET /health/data-quality`) |
| 6 | Xong, xem bảng đánh giá ở tab "Phương pháp" của dashboard hoặc `python -m scripts.train_anomaly` |
| 7 | Toàn bộ hệ thống chạy bằng `docker compose up -d --build` (db, recorder, processor, daily 15:45, api, dashboard); README; 112 test (pytest). Báo cáo và video demo do nhóm thực hiện |
