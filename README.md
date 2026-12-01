<div align="center">

# 📡 Foreign Flow Radar

### Ra-đa dòng tiền khối ngoại rổ VN30 · cảnh báo bất thường · học máy

Theo dõi nhà đầu tư nước ngoài mua – bán 30 cổ phiếu lớn nhất sàn HOSE bằng dữ liệu **SSI FastConnect Data**:
số liệu cuối ngày từ 2024, luồng **WebSocket** trực tiếp trong phiên, chỉ báo, cảnh báo thống kê và **Isolation Forest**.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-Isolation%20Forest-F7931E?logo=scikitlearn&logoColor=white)
<br>
![Tests](https://img.shields.io/badge/tests-165%20passed-2EA44F)
![Coverage](https://img.shields.io/badge/coverage-92%25-2EA44F)
![Data](https://img.shields.io/badge/d%E1%BB%AF%20li%E1%BB%87u-01%2F2024%20%E2%86%92%20nay-6F42C1)
![Realtime](https://img.shields.io/badge/WebSocket-realtime-059669)

[Tính năng](#-tính-năng) · [Dashboard](#️-dashboard) · [Kiến trúc](#️-kiến-trúc) · [Bắt đầu nhanh](#-bắt-đầu-nhanh) ·
[API](#-api) · [Phương pháp](#-phương-pháp) · [Kiểm chứng](#-kiểm-thử-và-kiểm-chứng) · [Vận hành](#️-vận-hành)

</div>

---

## ✨ Tính năng

| | |
|---|---|
| 📥 **Thu thập tự động** | Số liệu khối ngoại cuối ngày của 30 mã VN30 từ 01/2024, chỉ số VNINDEX/VN30. Tự chạy lúc 15:45, tự chạy bù khi máy tắt, tự thử lại khi SSI công bố trễ |
| ⚡ **Trực tiếp qua WebSocket** | Ghi nguyên văn bản tin `room.VN30` mỗi phút; trang *Trong phiên* hiện luồng bản tin làm mới mỗi 3 giây, bản tin mới chớp sáng |
| 📊 **Chỉ báo** | Giá trị ròng, cường độ, luỹ kế 5/20 phiên, chuỗi mua/bán, room đã dùng, tốc độ room, heatmap theo ngành ICB |
| 🚨 **Cảnh báo có lý do** | z-score so với 20 phiên **trước** (không nhìn trước), luật chuỗi và luật room theo sự kiện, 3 mức ưu tiên; cảnh báo trong phiên so với mức thường ngày |
| 🤖 **Học máy** | Isolation Forest phát hiện phiên bất thường, đánh giá **ngoài mẫu** và so với baseline z-score |
| 🧾 **Báo cáo PDF** | Một nút bấm ra báo cáo phiên: tổng quan, top mua/bán, cảnh báo, chất lượng dữ liệu, cách đọc số liệu |
| 🧭 **Dễ đọc cho người mới** | Số đồng đầy đủ (`−990.170.838.450 đ`), câu tóm tắt tự sinh, dòng *Bối cảnh* dài hạn, mục *Cách đọc các con số* |

## 🖥️ Dashboard

| Trang | Nội dung |
|---|---|
| 🏠 **Tổng quan** | Câu tóm tắt phiên, dòng *Bối cảnh* dài hạn, thẻ số liệu, mã mua/bán ròng nhiều nhất, heatmap ngành, nút tạo PDF |
| ⚡ **Trong phiên** | Thanh trạng thái WebSocket, luồng bản tin làm mới mỗi 3 giây, ròng từ đầu phiên 30 mã, cảnh báo trong phiên, lịch ngày đã ghi |
| 🚨 **Cảnh báo** | Lọc theo mức, khoảng thời gian, mã; mỗi dòng có chiều, lý do và nguồn (thống kê / luật / học máy) |
| 📈 **Theo mã** | Ròng từng phiên, luỹ kế 20 phiên, giá điều chỉnh, room đã dùng, cảnh báo 30 ngày của mã |
| 🌐 **Thị trường** | VNINDEX / VN30, khối ngoại ròng toàn sàn, tự doanh, độ rộng thị trường |
| 📖 **Phương pháp** | Thuật ngữ, công thức chỉ báo, quy tắc cảnh báo, bảng đánh giá mô hình |

Quy ước màu thống nhất: 🔵 xanh lam = mua ròng, 🔴 đỏ = bán ròng.

> [!NOTE]
> Khối ngoại bán ròng khoảng **71% số phiên** từ 01/2024 trên rổ VN30, nên số âm (đỏ) chiếm đa số là xu hướng
> thị trường, không phải lỗi. Dashboard ghi rõ bối cảnh này ngay dưới câu tóm tắt.

## 🏗️ Kiến trúc

```mermaid
flowchart LR
    subgraph SSI["☁️ SSI FastConnect Data"]
        REST["REST API<br/>securitiesSummary · indexSummary"]
        WS["WebSocket<br/>room.VN30 · indexsummary · market.flag"]
    end
    subgraph DC["🐳 Docker Compose (VPS 24/7)"]
        DAILY["daily<br/>15:45 + chạy bù"]
        REC["recorder<br/>ghi nguyên văn"]
        RAW[("data/raw/*.jsonl")]
        PROC["processor<br/>mỗi 5 giây"]
        DB[("PostgreSQL 16")]
        API["FastAPI<br/>:8001"]
        UI["Streamlit<br/>:8502"]
    end
    REST --> DAILY --> DB
    WS --> REC --> RAW --> PROC --> DB
    DB --> API --> UI
    RAW -. "/health/stream" .-> API
    USER(("👤 Người dùng")) --> UI
```

- **Hai luồng tách biệt:** số cuối ngày (REST, tải lại được bất kỳ lúc nào) và số trong phiên (WebSocket, không ghi là mất).
  Bộ ghi chỉ ghi file, không phụ thuộc CSDL, nên Postgres có sự cố cũng không mất bản tin.
- **Repository pattern, phụ thuộc một chiều:** `router → service → repository → DB`. Service nhận repository qua
  constructor nên test bằng repository giả trong bộ nhớ.
- **Dashboard chỉ gọi API qua HTTP**, không đụng CSDL; khoá SSI chỉ nằm trên máy chủ.

| Dịch vụ | Vai trò |
|---|---|
| `db` | PostgreSQL 16 (cổng 5434) |
| `recorder` | Giữ kết nối WebSocket SSI, ghi nguyên văn bản tin ra `data/raw/<ngày>/` (tự làm mới token, tự nối lại) |
| `processor` | Mỗi 5 giây đưa phần mới của file thô vào `intraday_room`, `index_intraday` |
| `daily` | 15:45 thứ 2–6: cập nhật số cuối ngày, cảnh báo, cờ học máy, đối chiếu chất lượng; thiếu thì chạy bù, SSI trễ thì thử lại mỗi giờ tới 23:00 |
| `api` | FastAPI, tài liệu tự sinh tại `/docs` |
| `dashboard` | Streamlit 6 trang |

## 🚀 Bắt đầu nhanh

> [!IMPORTANT]
> Cần **Docker Desktop** (hoặc Docker Engine + Compose ≥ 2.24) và khoá **SSI FastConnect Data**
> (chỉ đọc dữ liệu thị trường, không cần khoá đặt lệnh).

```bash
cp .env.example .env                 # điền SSI_API_KEY, SSI_API_SECRET
docker compose up -d --build         # bật toàn bộ hệ thống

# Nạp lịch sử lần đầu (~8 phút) rồi huấn luyện mô hình, chạy trong container:
docker compose run --rm daily python -m scripts.backfill --start 2024-01-01
docker compose run --rm daily python -m scripts.train_anomaly
```

Mở **http://localhost:8502** (dashboard) và **http://localhost:8001/docs** (API).

<details>
<summary><b>Chạy ngoài Docker để phát triển, chạy test</b></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-app.txt
pytest                                   # 165 test
python -m scripts.check_ssi --ws 20      # thử token và WebSocket SSI
```
</details>

<details>
<summary><b>⚙️ Biến môi trường (.env)</b></summary>

| Biến | Bắt buộc | Mặc định | Ý nghĩa |
|---|:---:|---|---|
| `SSI_API_KEY`, `SSI_API_SECRET` | ✅ | – | Khoá SSI FastConnect Data (chỉ đọc) |
| `DATABASE_URL` | | Postgres trong compose | Chuỗi kết nối SQLAlchemy |
| `API_URL` | | `http://localhost:8001` | Dashboard gọi backend |
| `SSI_API_URL`, `SSI_STREAM_URL` | | máy chủ SSI v3 | REST và `wss://stream.ssi.com.vn/ws/v3` |
| `SSI_USER_AGENT` | | kiểu trình duyệt | SSI cắt kết nối nếu thiếu User-Agent hợp lệ |
| `RECORDER_TOPICS` | | `room.VN30@*`, chỉ số, cờ phiên | Topic WebSocket cần ghi |
| `DATA_DIR`, `MODEL_DIR`, `LOG_LEVEL` | | `data/`, `models/`, `INFO` | Thư mục dữ liệu, mô hình, mức log |
| `NGROK_AUTHTOKEN` | | – | Chỉ khi chia sẻ dashboard qua `docker-compose.ngrok.yml` |
</details>

## ☁️ Triển khai trên VPS (24/7)

Bộ ghi WebSocket chỉ ghi được khi máy chạy trong giờ giao dịch, nên bản chính chạy trên một VPS Linux.
Luôn kèm `docker-compose.vps.yml` (API và Postgres chỉ mở trên `127.0.0.1`).

```bash
git clone <repo> ~/ffr && cd ~/ffr && cp .env.example .env     # điền khoá SSI
alias dc='docker compose -f docker-compose.yml -f docker-compose.vps.yml'
dc build recorder                                               # image chung cho mọi dịch vụ
dc run --rm --no-deps daily python -m scripts.check_ssi --ws 20 # thử trước: SSI có chặn IP của VPS không
dc up -d
dc run --rm daily python -m scripts.backfill --start 2024-01-01
dc run --rm daily python -m scripts.train_anomaly
```

Cập nhật code về sau, **an toàn cả trong giờ giao dịch** (không khởi động lại bộ ghi):

```bash
git pull && dc build recorder && dc up -d --no-deps api dashboard processor daily
```

> [!TIP]
> Xem dashboard từ máy cá nhân mà không mở cổng: `ssh -L 8502:localhost:8502 <user>@<vps>` rồi mở
> http://localhost:8502. Muốn chia sẻ link công khai: dùng `docker-compose.ngrok.yml` (chỉ mở dashboard).

## 🔌 API

26 endpoint, trả JSON, thời gian theo giờ Việt Nam, tiền tính bằng **đồng**. Danh sách bọc trong `{as_of, data}`;
lỗi có dạng `{"error": {"code", "message"}}`. Đầy đủ tại `/docs`.

| Nhóm | Endpoint tiêu biểu | Chức năng |
|---|---|---|
| `health` | `GET /health` · `/health/stream` · `/health/data-quality` | Trạng thái hệ thống, luồng WebSocket, chất lượng bản tin |
| `flow` | `GET /flow/summary` · `/ranking` · `/symbol/{mã}` · `/sector-heatmap` · `/net-history` | Chỉ báo khối ngoại, xếp hạng, ngành, bối cảnh dài hạn |
| `flow` (trong phiên) | `GET /flow/intraday` · `/intraday/{mã}` · `/intraday-alerts` · `/intraday-days` | Luỹ kế từng phút, cảnh báo trong phiên |
| `market` | `GET /market/index` · `/market/live` | VNINDEX, VN30, độ rộng thị trường |
| `alerts` | `GET /alerts` · `POST /alerts/run` · `GET /alerts/config` | Truy vấn và sinh lại cảnh báo |
| `anomaly` | `POST /anomaly/train` · `GET /anomaly/scores` · `/anomaly/evaluation` | Huấn luyện, điểm bất thường, đánh giá mô hình |
| `report` | `GET /report/daily.pdf` | Báo cáo PDF một phiên |
| `ingest` | `POST /ingest/securities` · `/daily` · `/index` | Nạp dữ liệu từ SSI (nội bộ) |

## 📐 Phương pháp

<details open>
<summary><b>Chỉ báo</b> (chỉ dùng dữ liệu đến hết phiên <i>t</i>)</summary>

| Chỉ báo | Cách tính |
|---|---|
| Ròng | Giá trị mua − giá trị bán của khối ngoại (gồm cả thoả thuận) |
| Cường độ | Ròng / (giá trị khớp lệnh + thoả thuận) × 100 |
| Luỹ kế 5 / 20 | Tổng ròng 5 / 20 phiên gần nhất; thiếu phiên thì để trống |
| Chuỗi | Số phiên liên tiếp mua ròng (+) / bán ròng (−) |
| Room đã dùng | (tổng room − room còn lại) / tổng room × 100 |
</details>

<details>
<summary><b>Cảnh báo</b></summary>

| Nguồn | Điều kiện | Mức |
|---|---|---|
| Thống kê | z của ròng so với **20 phiên trước** *t* | \|z\| ≥ 2: Trung bình · ≥ 3: Cao |
| Luật chuỗi | Mua/bán ròng liên tiếp chạm mốc 5, 10, 15… phiên | 5: Thấp · từ 10: Trung bình |
| Luật room | Room đã dùng ≥ 95% **và còn tăng** | Thấp · tăng ≥ 1 điểm %: Trung bình |
| Học máy | Isolation Forest gắn cờ ngoài mẫu | Cao |
| Trong phiên | Ròng từ đầu phiên so với trung bình \|ròng\| một ngày của 20 phiên trước | ≥ 2 lần: Chú ý · ≥ 3 lần: Mạnh |
</details>

### 🤖 Học máy: Isolation Forest

10 đặc trưng tỷ lệ/chuẩn hoá (cường độ, z, luỹ kế, chuỗi, thanh khoản, tốc độ room, tỷ trọng thoả thuận, lợi suất,
lợi suất vượt VN30). Dữ liệu chia **theo thời gian** (train → valid chọn ngưỡng → test chỉ để đánh giá).
Không có nhãn nên đánh giá gián tiếp: cờ có đi trước biến động giá lớn trong 5 phiên tới không, và có tốt hơn
baseline z-score ở **cùng số cờ** không.

| Trên tập test (25/05 → 18/11/2026) | Isolation Forest | Baseline z-score |
|---|:---:|:---:|
| P(sự kiện \| cờ) so với chung 10,4% | **24,0%** | 16,0% |
| Lift | **2,31** | 1,54 |
| Chênh biên độ giá 5 phiên sau cờ | **+1,88%** (p = 0,013) | không có ý nghĩa |
| Ổn định 5 seed (Jaccard) | 0,88 | – |

Chi tiết: [docs/danh-gia-mo-hinh.md](docs/danh-gia-mo-hinh.md).

## ✅ Kiểm thử và kiểm chứng

- **165 test** (pytest), độ phủ mã **92%**; repository giả trong bộ nhớ nên chạy không cần SSI hay Postgres.
- **Kiểm chứng trên dữ liệu thật** (01/12/2026, 20/20 hạng mục đạt), mọi con số API được tự tính lại độc lập:
  - Tổng ròng 30 mã **khớp tuyệt đối** số khối ngoại của chỉ số VN30 do SSI công bố (60/60 phiên).
  - Cảnh báo z-score 180 ngày: thiếu 0, sai điểm 0, thừa 0; không bỏ sót mốc chuỗi nào.
  - Tổng trong phiên lúc đóng cửa khớp số tổng kết SSI (lệch 0,0%).
- **Đối chiếu CafeF:** cùng dấu 100%; chênh lệch ở một số phiên do SSI tính cả giao dịch thoả thuận
  ([docs/doi-chieu-cafef.md](docs/doi-chieu-cafef.md)).

## 🛠️ Vận hành

| Khi nào | Việc |
|---|---|
| Bình thường | Không cần làm gì: số cuối ngày tự cập nhật, thiếu thì tự chạy bù |
| Kiểm tra nhanh | `GET /health`, `GET /health/stream`, trang *Trong phiên* |
| Chạy cập nhật ngay | `dc run --rm daily python -m scripts.daily_job --now` |
| Xử lý lại một ngày | `dc run --rm daily python -m scripts.process_raw --date YYYY-MM-DD` |
| Huấn luyện lại (hằng tháng) | `dc run -d --name ffr-train daily python -m scripts.train_anomaly` |
| Sinh lại cảnh báo | `curl -X POST localhost:8001/alerts/run -H 'Content-Type: application/json' -d '{"start":"2024-01-01","end":"YYYY-MM-DD"}'` |

> [!WARNING]
> Không khởi động lại `recorder` trong giờ giao dịch (9:00–15:00 thứ 2–6): dữ liệu trong phiên đã lỡ thì SSI không cho tải lại.

<details>
<summary><b>Chạy trên laptop Windows (tuỳ chọn)</b></summary>

- `scripts/start.ps1`: mở Docker Desktop nếu đang tắt rồi bật các dịch vụ (không khởi động lại bộ ghi đang chạy).
- `scripts/register_schedule.ps1`: tự bật khi đăng nhập Windows (`-WakeAt0830` để máy tự thức lúc 08:30 khi cắm sạc).
- `scripts/start.ps1 -KeepAwake`: giữ máy và màn hình thức tới 15:10 để ghi trọn phiên.

Số liệu cuối ngày không cần máy bật thường xuyên (bật lúc nào hệ thống tự chạy bù); chỉ dữ liệu trong phiên cần máy chạy
trong giờ giao dịch.
</details>

## 📁 Cấu trúc thư mục

```
src/
  core/          cấu hình, định dạng số Việt Nam, lời giải thích con số (explain.py), lỗi chung
  ssi/           client REST (token, giới hạn tần suất, thử lại) và WebSocket (heartbeat, nối lại)
  domain/        dataclass nghiệp vụ
  repositories/  interface (base.py), SQLAlchemy (sql/), repo giả cho test (memory/)
  modules/       ingest · recorder · flow · market · alert · anomaly · health · report · securities
  api/           FastAPI app
  app/           Streamlit (chỉ gọi HTTP), theme.css
scripts/         backfill, daily_job, run_recorder, process_raw, train_anomaly, check_ssi, import_sqlite…
docs/            đối chiếu CafeF, đánh giá mô hình
tests/           165 test pytest
```

## ⚠️ Giới hạn đã biết

- Số khối ngoại của SSI **gồm cả giao dịch thoả thuận**; SSI không tách phần thoả thuận của khối ngoại.
- Thành phần VN30 hiện tại được áp cho cả lịch sử (thiên lệch sống sót).
- "Sự kiện" để đánh giá mô hình là biến động giá lớn (SSI không có dữ liệu tin tức).
- Dữ liệu trong phiên có từ 11/2026; cần khoảng 60–120 phiên để xây mô hình học máy theo phút.
- `indexSummary` chỉ trả một phiên mỗi lần gọi; % thay đổi và độ rộng sai thang đo trước 05/2025 (đã xử lý).

## 📚 Tài liệu

- [Kế hoạch triển khai](Kế%20hoạch%20triển%20khai%20Foreign%20Flow%20Radar.md): giai đoạn, danh sách API, quyết định thiết kế
- [Đối chiếu dữ liệu với CafeF](docs/doi-chieu-cafef.md)
- [Đánh giá mô hình Isolation Forest](docs/danh-gia-mo-hinh.md)

<div align="center">
<sub>Dữ liệu: SSI FastConnect Data · Cảnh báo là tín hiệu để xem xét thêm, <b>không phải khuyến nghị đầu tư</b>.</sub>
</div>
