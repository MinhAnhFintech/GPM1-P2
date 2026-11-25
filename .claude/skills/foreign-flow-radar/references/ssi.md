# SSI Developer API v3 — giao thức và các lỗi dữ liệu đã gặp

Chỉ đọc dữ liệu thị trường. Token không kèm OTP nên không đặt lệnh được. **Không dùng/lưu private key.**

## REST — `src/ssi/client.py` (`SSIClient`)

- Gốc `https://api.ssi.com.vn`. **Bắt buộc User-Agent kiểu trình duyệt** (`DEFAULT_SSI_USER_AGENT`), thiếu là bị cắt
  ở tầng TLS.
- Token: `POST /api/v3/auth/token {apiKey, apiSecret}` → `accessToken` (~15 phút), `refreshToken` (~8 giờ),
  `expiresAt` (epoch giây; nếu > 1e12 là mili-giây). Làm mới: `POST /api/v3/auth/refresh`; lỗi thì xin token mới.
  Coi token hết hạn sớm 120 s. `access_token()` dùng chung cho REST và WebSocket.
- Tần suất: server công bố 20 req; client giữ ≤ 5 req/giây, tôn trọng `429 Retry-After`. Chỉ GET được tự thử lại
  (429/5xx/rớt mạng, lùi 2^n, tối đa 4 lần); 401 → bỏ token, thử lại.
- Body có thể là list, `{"data": list}` hoặc `null` (ngày nghỉ) — dùng `_rows()`. `code` khác 200/204 → `SSIError`.

| Hàm | Endpoint | Ghi chú |
|---|---|---|
| `securities(board=)` / `securities(index=)` | `/api/v3/data/securitiesByBoard` | Truyền **đúng một** trong hai, không thì lỗi 504208. HOSE ~800 mã gồm CW/ETF. Có `icbCode`/`icbName` cấp 4 |
| `securities_summary(symbol, start, end)` | `/api/v3/data/securitiesSummary` | Ngày `YYYY/MM/DD`, phân trang 1.000, lịch sử từ 2024. Có khối ngoại, room, thoả thuận |
| `index_summary(index, day)` | `/api/v3/data/indexSummary` | **Chỉ một phiên mỗi lần** (bỏ qua from/to, nhận `tradingDate`) |

Trường `securitiesSummary` dùng: `tradingDate, close, priceChangePercentage, totalMatch, totalMatchValue,
totalForeignBuy(Value), totalForeignSell(Value), totalDeal(Value), totalForeignRoom, remainForeignRoom`.
Mọi số trả dưới dạng **chuỗi**; ô trống là `null` hoặc `""` → `cleaning.to_int/to_float` đổi thành `None`.

## WebSocket — `src/ssi/stream.py` (`MarketStream`)

- `wss://stream.ssi.com.vn/ws/v3`, header `Authorization: Bearer <token>` + User-Agent trình duyệt.
- Đăng ký: `{"method":"SUBSCRIBE","channel":"DATA","topics":[...]}`; frame > 4.096 byte bị bỏ → `subscribe_frames`
  tự tách. Ack: `{"method","channel","status","message"}`.
- Server gửi `{"method":"PING","channel":"HEARTBEAT","time":…}` → **phải** trả `PONG` cùng định dạng.
- Ngoài giờ giao dịch SSI **không gửi PING** (im 37 phút đã thấy) → client tỉnh dậy mỗi 30 s, báo `heartbeat`.
- Server không tự đóng khi token hết hạn → client chủ động kết nối lại 30 s trước hạn (`token_renew`, ~15 phút/lần).
- Rớt mạng/server đóng → lùi 1..60 s, xin token (ép token mới nếu handshake 401/403), đăng ký lại. **Vòng lặp không
  bao giờ tự dừng**; sự kiện báo qua `on_event(kind, detail)` → `_events.jsonl`.
- **Không gộp nhiều mã bằng `-` trong một topic**: `quote.ACB-BID` bị hiểu là KHOẢNG mã theo alphabet.

Topic mặc định (`RECORDER_TOPICS`): `room.VN30@*`, `indexsummary.VNINDEX`, `market.flag`.

### Định dạng bản tin (kiểm chứng phiên thật 09/11/2026)

| Topic | Trường |
|---|---|
| `room.<mã>` (từ `room.VN30@*`) | `t` "2026/11/09 09:16:00", `s` mã, `tr` tổng room, `cr` room còn lại, `bq`/`bv` mua KL/giá trị, `sq`/`sv` bán KL/giá trị |
| `market.flag` | `b` sàn, `t`, `f` cờ phiên. HOSE: ATO 09:00:01, LO 09:15:00 |
| `indexsummary.VNINDEX` | `v` giá trị, `c` **điểm** thay đổi, `cr` % thay đổi, `adv`/`dec`/`nc` số mã tăng/giảm/đứng, `tmv`/`tmq`, `tvp`/`tqp`, `tv`/`tq` |

- room: **mỗi phút một bản tin / mã**, bắt đầu khoảng **09:16** (sau LO 09:15). `bq/bv/sq/sv` là **LUỸ KẾ từ đầu
  ngày** (không giảm). Cuối ngày khớp `securitiesSummary` (30/30 mã ngày 09/11 và 12/11).
- `parse.py` thử nhiều tên trường cho chỉ số (phòng SSI đổi định dạng); không đọc được thì đếm `unparsed`.

## Lỗi/quirk dữ liệu SSI đã gặp (và cách dự án xử lý)

| Hiện tượng | Ngày | Xử lý |
|---|---|---|
| `securitiesByBoard?index=VN30` trả đúng một dòng `{"symbol":"VN30"}` thay vì 30 mã → job ngày lỗi `no_securities` | 09/11/2026 | `IngestService._basket_members` giữ danh sách cũ (DB → CSV ngành) nếu kết quả < nửa danh sách hiện có |
| **GVR**: room khối ngoại = 0 (hết room) → khối ngoại không mua được; phiên khối ngoại không giao dịch thì SSI để **null** cả mua lẫn bán; có ngày SSI không phát `room.GVR` cả ngày (29/30 mã) | 10/11/2026 | Giữ `None` (UI "–"), không điền 0; ô trống heatmap có khung ghi chú ở trang Tổng quan |
| `indexSummary`: `indexChange`, `%`, số mã tăng/giảm **sai thang đo trước 05/2025**; trước 01/2025 số mã tăng = 0 | khảo sát 07/11/2026 | % tự tính từ `indexValue` phiên trước; độ rộng chỉ giữ từ `INDEX_BREADTH_FROM = 2025-05-01` |
| VN30 trả độ rộng 0/0/0 | – | Coi là thiếu dữ liệu (None) |
| Khối ngoại toàn sàn `netPurchasesForeignValue` | – | Chỉ dùng từ `INDEX_FOREIGN_FROM = 2024-11-01` |
| Số khối ngoại SSI **gồm cả thoả thuận**, CafeF chỉ khớp lệnh (ACB 04/11 lệch 27% ròng) | 08/11/2026 | Mẫu số cường độ gồm thoả thuận; cờ `pt_dominated`. Xem `docs/doi-chieu-cafef.md` |
| Room còn lại lệch 0,1–0,3% so với CafeF | – | Dùng số SSI cho nhất quán |
| `room_left > room_total` | – | Bỏ room dòng đó (`clean_daily`) |
| `close` của securitiesSummary là **giá đã điều chỉnh tại thời điểm gọi**; khi có sự kiện quyền SSI điều chỉnh lại cả lịch sử. Job ngày chỉ tải lại 10 ngày → DB lẫn hai gốc giá (VNM, GVR: trước 02/11/2026 chưa điều chỉnh, từ 02/11 đã điều chỉnh; lệch giả −5,8% / −8,2%) | phát hiện và sửa 17/11/2026 | `IngestService._rebased_since`: giá vừa tải khác giá đang lưu cùng ngày → tải lại toàn bộ lịch sử mã đó (`IngestDailyOut.readjusted`). Dữ liệu cũ đã sửa bằng backfill từ 2024-01-01 |
| 09/04/2025: SSI để trống mua/bán khối ngoại của cả rổ | – | Giữ None; báo cáo PDF trả 404 với lý do "SSI để trống" |
| **Cloudflare WAF chặn IP** ("Blocked - SSI", 403 kể cả handshake) dù tần suất bình thường | 10/11/2026 14:34 | Không phải lỗi code/credential. Đổi mạng hoặc liên hệ SSI gỡ chặn; bộ ghi tự nối lại khi được gỡ. Kiểm tra bằng `check_ssi`, không bằng curl ẩn danh |

## Kiểm tra nhanh

```powershell
.\.venv\Scripts\python.exe -m scripts.check_ssi            # chỉ xin token (không in token)
.\.venv\Scripts\python.exe -m scripts.check_ssi --ws 20    # nghe WS 20 giây (ngoài giờ có thể 0 bản tin — bình thường)
docker compose run --rm daily python -m scripts.check_ssi  # cùng lệnh, từ trong container (cùng IP với bộ ghi)
```
