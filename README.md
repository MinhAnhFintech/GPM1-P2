# Foreign Flow Radar — Ra-đa khối ngoại VN30

Theo dõi dòng tiền khối ngoại trên rổ VN30 bằng dữ liệu **SSI Developer API v3** (chỉ đọc dữ liệu thị trường):
chỉ báo theo phiên, cảnh báo thống kê và luật, phát hiện bất thường bằng Isolation Forest, theo dõi trong phiên qua
WebSocket. Backend FastAPI theo repository pattern, dashboard Streamlit chỉ gọi backend qua HTTP.

Kế hoạch và danh sách API: [Kế hoạch triển khai Foreign Flow Radar.md](Kế%20hoạch%20triển%20khai%20Foreign%20Flow%20Radar.md) ·
Đối chiếu dữ liệu với CafeF: [docs/doi-chieu-cafef.md](docs/doi-chieu-cafef.md)

## Kiến trúc

```
                 SSI REST ──► ingest ──┐
                                       ├─► Postgres ◄── flow / market / alert / anomaly ◄── FastAPI ◄── Streamlit
SSI WebSocket ──► recorder ──► data/raw/*.jsonl ──► processor ──┘
```

Mọi dịch vụ chạy trong Docker (`docker compose up -d --build`), dùng chung một image:

| Dịch vụ | Vai trò |
|---|---|
| `db` | Postgres 16, cổng 5434 |
| `recorder` | **Tuỳ chọn.** Ghi **nguyên văn** bản tin `room.VN30@*`, `indexsummary.VNINDEX`, `market.flag` ra `data/raw/<ngày>/` (không cần DB), chỉ ghi được khi máy bật trong giờ giao dịch |
| `processor` | Mỗi 30 giây đưa phần mới của file thô vào `intraday_room`, `index_intraday` |
| `daily` | 15:45 thứ 2–6: cập nhật 10 ngày gần nhất, cảnh báo, cờ học máy, báo cáo chất lượng bản tin (`data/raw/<ngày>/_quality.json`). Khởi động mà thiếu số cuối ngày → **chạy bù ngay**; SSI chưa công bố → thử lại mỗi giờ tới 23:00 |
| `api` | FastAPI, http://localhost:8001/docs |
| `dashboard` | Streamlit, http://localhost:8502 |

## Cài đặt

Cần Docker Desktop. Python 3.12+ chỉ cần nếu chạy script/test ngoài Docker.

```powershell
copy .env.example .env                       # điền SSI_API_KEY, SSI_API_SECRET
docker compose up -d --build                 # bật toàn bộ hệ thống

# Nạp lịch sử lần đầu (~8 phút) và huấn luyện mô hình — chạy trong container, không cần cài Python:
docker compose run --rm daily python -m scripts.backfill --start 2024-01-01
docker compose run --rm daily python -m scripts.train_anomaly
```

Mở http://localhost:8502. Chạy ngoài Docker (phát triển, test):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-app.txt
pytest                                       # test
python -m scripts.check_ssi --ws 20          # thử token và WebSocket SSI
```

## Chạy trên VPS Linux (24/7)

Trên VPS có IP công khai, luôn kèm `docker-compose.vps.yml`: Postgres (mật khẩu mặc định), API và dashboard chỉ
nghe trên 127.0.0.1, xem qua đường hầm SSH. Cần Docker Engine + Docker Compose ≥ 2.24.

```bash
tar -xzf ffr-source-*.tar.gz -C ~/ffr && cd ~/ffr      # .env đã có trong gói, hoặc: cp .env.example .env
alias dc='docker compose -f docker-compose.yml -f docker-compose.vps.yml'
dc build recorder                                                 # image chung cho mọi dịch vụ
dc run --rm --no-deps daily python -m scripts.check_ssi --ws 20  # THỬ TRƯỚC: SSI có chặn IP của VPS không
dc up -d
dc run --rm daily python -m scripts.backfill --start 2024-01-01     # ~8 phút
dc run --rm daily python -m scripts.train_anomaly
dc ps && curl -s localhost:8001/health
```

Xem từ máy mình: `ssh -L 8502:localhost:8502 <user>@<vps>` rồi mở http://localhost:8502. Các script `.ps1`
(start, keep_awake, register_schedule) chỉ dành cho laptop Windows; trên VPS `restart: unless-stopped` tự bật lại
dịch vụ sau khi khởi động lại máy. Đặt múi giờ không cần: container đã dùng `TZ=Asia/Ho_Chi_Minh`.

## Máy không cần bật thường xuyên

Hai loại dữ liệu:

| Loại | Dùng cho | Máy tắt thì sao |
|---|---|---|
| **Cuối ngày** (SSI `securitiesSummary`, `indexSummary`) | Tổng quan, xếp hạng, ngành, cảnh báo, học máy, Theo mã, Thị trường, báo cáo PDF | **Không mất**: SSI cho tải lại; bật máy là `daily` tự chạy bù mọi phiên còn thiếu |
| **Trong phiên** (WebSocket, từng phút) | Chỉ trang "Trong phiên" | Mất phần của ngày đó (SSI không cho tải lại). **Tuỳ chọn**: dashboard ghi rõ ngày nào đã ghi được |

Vì vậy chỉ cần bật máy **lúc nào đó** (vài ngày một lần cũng được); không cần cắm sạc qua đêm hay giữ máy thức.

## Tự bật khi đăng nhập / mở dự án

[scripts/start.ps1](scripts/start.ps1) mở Docker Desktop nếu đang tắt, `docker compose up -d --no-recreate` (bật dịch
vụ đang tắt, **không khởi động lại bộ ghi đang chạy**) rồi in trạng thái. Dịch vụ `daily` vừa lên là tự chạy bù.

- Khi đăng nhập Windows: `powershell -ExecutionPolicy Bypass -File scripts\register_schedule.ps1` (đã đăng ký; gỡ bằng
  `-Remove`; nhật ký `data\start.log`).
- Khi mở thư mục trong VS Code: task **"Bật Foreign Flow Radar"** ([.vscode/tasks.json](.vscode/tasks.json)).
- Chạy tay: `powershell -ExecutionPolicy Bypass -File scripts\start.ps1`.

**Muốn ghi trọn phiên một ngày** (tuỳ chọn): cắm sạc, chạy `scripts\start.ps1 -KeepAwake` (giữ máy và màn hình thức
tới 15:10, [scripts/keep_awake.ps1](scripts/keep_awake.ps1), hao pin nhanh). Muốn máy tự thức lúc 08:30 thứ 2–6:
`scripts\register_schedule.ps1 -WakeAt0830` (chỉ đánh thức được khi cắm sạc).

## Vận hành hằng ngày

| Khi nào | Việc |
|---|---|
| Bình thường | Không cần làm gì. Bật máy lúc nào đó → số cuối ngày tự bù; `GET /health` có `daily_stale` nếu còn thiếu |
| Xem tác vụ ngày | `docker compose logs daily` (có dòng "Đối chiếu cuối ngày với securitiesSummary") |
| Kiểm tra bộ ghi | `GET /health`, `GET /health/data-quality?date=YYYY-MM-DD`, `docker compose logs -f recorder processor` |
| Chạy cập nhật ngay | `docker compose run --rm daily python -m scripts.daily_job --now` |
| Xử lý lại một ngày | `docker compose run --rm daily python -m scripts.process_raw --date YYYY-MM-DD` |
| Huấn luyện lại | `docker compose run --rm daily python -m scripts.train_anomaly [--contamination 0.03]` |
| Đổi schema một bảng | `python -m scripts.init_db --recreate <bảng>` (xoá dữ liệu bảng đó) |
| Sau khi sửa code | Ngoài 9:00–15:00: `docker compose up -d --build`. Trong giờ: `docker compose build recorder` rồi `docker compose up -d --no-deps api dashboard processor daily` |

## Cấu trúc

```
src/
  core/          config (.env), logging, lỗi chung {"error": {code, message}}, vỏ {as_of, data}
  ssi/           client REST (token, giới hạn tần suất, thử lại) và WebSocket (heartbeat, kết nối lại)
  domain/        dataclass nghiệp vụ
  repositories/  interface (base.py), SQLAlchemy (sql/), repo giả cho test (memory/)
  modules/
    ingest/      tải + làm sạch REST (cleaning.py ghi rõ các lỗi dữ liệu SSI đã gặp)
    recorder/    ghi thô (raw.py), parse, xử lý tăng dần, chất lượng dữ liệu
    flow/        chỉ báo khối ngoại (indicators.py), xếp hạng, heatmap ngành, trong phiên
    market/      chỉ số, độ rộng, chỉ số trong phiên
    alert/       z-score + luật chuỗi/room (rules.py)
    anomaly/     đặc trưng, Isolation Forest, đánh giá ngoài mẫu
    health/      trạng thái hệ thống
    securities/  danh mục mã, ngành
  container.py   lắp ráp phụ thuộc
  api/           FastAPI app
  app/           Streamlit (chỉ gọi HTTP)
scripts/         backfill, daily_job, check_ssi, build_sectors, init_db, run_recorder, process_raw, train_anomaly
docs/            đối chiếu CafeF, đánh giá mô hình
config/          sectors_vn30.csv (ngành ICB, sửa tay được)
tests/           pytest — chạy: pytest
```

## Ghi chú về dữ liệu SSI

- Cổng SSI cắt kết nối ở tầng TLS nếu thiếu User-Agent kiểu trình duyệt (`SSI_USER_AGENT`, đã có mặc định).
- Access token sống ~15 phút; client tự làm mới. Ngoài giờ giao dịch SSI không gửi PING, bộ ghi tự báo trạng thái.
- `indexSummary` chỉ trả một phiên mỗi lần gọi; `%`, điểm thay đổi, độ rộng sai thang đo trước 05/2025.
- Số khối ngoại của SSI **gồm cả thoả thuận**; CafeF chỉ tính khớp lệnh (xem docs/doi-chieu-cafef.md).
- Không gộp nhiều mã bằng `-` trong một topic WebSocket: server hiểu là khoảng mã theo thứ tự chữ cái.
