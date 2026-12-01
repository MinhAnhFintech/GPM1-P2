<div align="center">

<img src="docs/assets/banner.svg" width="100%" alt="Foreign Flow Radar – Ra-đa dòng tiền khối ngoại rổ VN30">

<img src="https://readme-typing-svg.demolab.com?font=Be+Vietnam+Pro&weight=600&size=20&pause=1400&color=1D4ED8&center=true&vCenter=true&width=620&lines=Thu%20th%E1%BA%ADp%20t%E1%BB%B1%20%C4%91%E1%BB%99ng%20t%E1%BB%AB%2001/2024;WebSocket%20tr%E1%BB%B1c%20ti%E1%BA%BFp%20trong%20phi%C3%AAn;C%E1%BA%A3nh%20b%C3%A1o%20d%C3%B2ng%20ti%E1%BB%81n%20b%E1%BA%A5t%20th%C6%B0%E1%BB%9Dng;Isolation%20Forest%20%C4%91%C3%A1nh%20gi%C3%A1%20ngo%C3%A0i%20m%E1%BA%ABu" alt="Thu thập tự động · WebSocket trực tiếp · Cảnh báo bất thường · Isolation Forest">

**Theo dõi nhà đầu tư nước ngoài mua – bán 30 cổ phiếu lớn nhất sàn HOSE**<br>
số liệu cuối ngày từ 2024 · luồng WebSocket trực tiếp trong phiên · chỉ báo · cảnh báo thống kê · học máy

<br>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)

![Tests](https://img.shields.io/badge/tests-165%20passed-2EA44F?style=flat-square&logo=pytest&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-92%25-2EA44F?style=flat-square)
![Verified](https://img.shields.io/badge/ki%E1%BB%83m%20ch%E1%BB%A9ng-20%2F20-2EA44F?style=flat-square)
![Realtime](https://img.shields.io/badge/WebSocket-realtime-059669?style=flat-square)
![Source](https://img.shields.io/badge/d%E1%BB%AF%20li%E1%BB%87u-SSI%20FastConnect-6F42C1?style=flat-square)

<br>

<table>
  <tr>
    <td align="center" width="300"><h3>📅 723 phiên</h3><sub>dữ liệu cuối ngày từ 01/2024</sub></td>
    <td align="center" width="300"><h3>🏦 30 mã</h3><sub>rổ VN30 sàn HOSE</sub></td>
    <td align="center" width="300"><h3>⚡ 3 giây</h3><sub>làm mới luồng bản tin trực tiếp</sub></td>
  </tr>
  <tr>
    <td align="center" width="300"><h3>🔌 26 API</h3><sub>FastAPI, tài liệu tự sinh</sub></td>
    <td align="center" width="300"><h3>🧪 165 test</h3><sub>độ phủ mã 92%</sub></td>
    <td align="center" width="300"><h3>🎯 Lift 2,31×</h3><sub>mô hình so với ngẫu nhiên</sub></td>
  </tr>
</table>

[✨ Tính năng](#-tính-năng) •
[🖥️ Dashboard](#️-dashboard) •
[🏗️ Kiến trúc](#️-kiến-trúc) •
[🚀 Bắt đầu nhanh](#-bắt-đầu-nhanh) •
[🔌 API](#-api) •
[📐 Phương pháp](#-phương-pháp) •
[✅ Kiểm chứng](#-kiểm-thử-và-kiểm-chứng) •
[🛠️ Vận hành](#️-vận-hành) •
[❓ Hỏi đáp](#-hỏi-đáp)

</div>

<br>

## ✨ Tính năng

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>📥 Thu thập tự động</h3>
      Số liệu khối ngoại cuối ngày của 30 mã VN30 và chỉ số VNINDEX/VN30 từ 01/2024.
      Tự chạy lúc <b>15:45</b>, tự <b>chạy bù</b> khi máy tắt, tự <b>thử lại</b> khi SSI công bố trễ.
    </td>
    <td width="50%" valign="top">
      <h3>⚡ Trực tiếp qua WebSocket</h3>
      Ghi nguyên văn bản tin <code>room.VN30</code> mỗi phút. Trang <i>Trong phiên</i> có thanh
      <b>“Đang nhận trực tiếp”</b> và luồng bản tin làm mới mỗi 3 giây, bản tin mới chớp sáng.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>📊 Chỉ báo dòng tiền</h3>
      Giá trị ròng, cường độ, luỹ kế 5/20 phiên, chuỗi mua/bán, room đã dùng, tốc độ room,
      heatmap theo ngành ICB. Chỉ dùng dữ liệu đến phiên đang xét.
    </td>
    <td valign="top">
      <h3>🚨 Cảnh báo có lý do</h3>
      z-score so với <b>20 phiên trước</b>, luật chuỗi và luật room theo sự kiện, 3 mức ưu tiên,
      cảnh báo trong phiên so với mức thường ngày của từng mã.
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🤖 Học máy</h3>
      Isolation Forest tìm phiên có “hình dạng” dòng tiền bất thường, đánh giá <b>ngoài mẫu</b>
      và so với baseline z-score ở cùng số cờ.
    </td>
    <td valign="top">
      <h3>🧾 Báo cáo &amp; dễ đọc</h3>
      Báo cáo PDF một phiên bằng một nút bấm. Số ghi đủ đồng (<code>−990.170.838.450 đ</code>),
      câu tóm tắt tự sinh, dòng <i>Bối cảnh</i> dài hạn, mục <i>Cách đọc các con số</i>.
    </td>
  </tr>
</table>

## 🖥️ Dashboard

| Trang | Nội dung |
|---|---|
| 🏠 **Tổng quan** | Câu tóm tắt phiên, dòng *Bối cảnh* dài hạn, thẻ số liệu, mã mua/bán ròng nhiều nhất, heatmap ngành, nút tạo PDF |
| ⚡ **Trong phiên** | Thanh trạng thái WebSocket, luồng bản tin 3 giây, ròng từ đầu phiên 30 mã, cảnh báo trong phiên, lịch ngày đã ghi |
| 🚨 **Cảnh báo** | Lọc theo mức, khoảng thời gian, mã; mỗi dòng có chiều, lý do và nguồn (thống kê / luật / học máy) |
| 📈 **Theo mã** | Ròng từng phiên, luỹ kế 20 phiên, giá điều chỉnh, room đã dùng, cảnh báo 30 ngày của mã |
| 🌐 **Thị trường** | VNINDEX / VN30, khối ngoại ròng toàn sàn, tự doanh, độ rộng thị trường |
| 📖 **Phương pháp** | Thuật ngữ, công thức chỉ báo, quy tắc cảnh báo, bảng đánh giá mô hình |

> [!NOTE]
> 🔵 Xanh lam = **mua ròng** · 🔴 Đỏ = **bán ròng**. Từ 01/2024 khối ngoại bán ròng khoảng **71% số phiên** trên
> rổ VN30, nên màu đỏ chiếm đa số là xu hướng thị trường, không phải lỗi. Dashboard ghi rõ bối cảnh này.

## 🏗️ Kiến trúc

```mermaid
flowchart LR
    subgraph SSI["☁️ SSI FastConnect Data"]
        REST["REST API<br/>securitiesSummary · indexSummary"]
        WS["WebSocket<br/>room.VN30 · indexsummary · market.flag"]
    end
    subgraph DC["🐳 Docker Compose · VPS 24/7"]
        DAILY["⏰ daily<br/>15:45 + chạy bù"]
        REC["🎙️ recorder<br/>ghi nguyên văn"]
        RAW[("📄 data/raw<br/>*.jsonl")]
        PROC["⚙️ processor<br/>mỗi 5 giây"]
        DB[("🐘 PostgreSQL 16")]
        API["⚡ FastAPI<br/>:8001"]
        UI["📊 Streamlit<br/>:8502"]
    end
    REST --> DAILY --> DB
    WS --> REC --> RAW --> PROC --> DB
    DB --> API --> UI
    RAW -. "/health/stream" .-> API
    USER(("👤 Người dùng")) --> UI

    classDef src fill:#EEF2FF,stroke:#4F46E5,color:#1E1B4B
    classDef svc fill:#FFFFFF,stroke:#334155,color:#0F172A
    classDef store fill:#ECFDF5,stroke:#059669,color:#064E3B
    classDef ui fill:#FFF7ED,stroke:#EA580C,color:#7C2D12
    class REST,WS,USER src
    class DAILY,REC,PROC,API svc
    class RAW,DB store
    class UI ui
```

<details>
<summary><b>⏱️ Một bản tin đi từ SSI tới màn hình như thế nào</b></summary>

```mermaid
sequenceDiagram
    autonumber
    participant SSI as SSI WebSocket
    participant R as recorder
    participant F as data/raw (.jsonl)
    participant P as processor
    participant DB as PostgreSQL
    participant UI as Dashboard
    SSI->>R: room.FPT (mỗi phút, số luỹ kế)
    R->>F: ghi nguyên văn + thời điểm nhận
    loop mỗi 5 giây
        P->>F: đọc phần mới
        P->>DB: upsert intraday_room (bỏ trùng, kiểm tra luỹ kế)
    end
    loop mỗi 3 giây
        UI->>F: API /health/stream đọc đuôi file thô
    end
    loop mỗi 10 giây
        UI->>DB: API /flow/intraday (ròng từ đầu phiên)
    end
```
</details>

- **Hai luồng tách biệt:** số cuối ngày (REST, tải lại được bất kỳ lúc nào) và số trong phiên (WebSocket, không ghi
  là mất). Bộ ghi chỉ ghi file, không phụ thuộc CSDL, nên Postgres có sự cố cũng không mất bản tin.
- **Repository pattern, phụ thuộc một chiều:** `router → service → repository → DB`; service nhận repository qua
  constructor nên test được bằng repository giả trong bộ nhớ.
- **Dashboard chỉ gọi API qua HTTP**; khoá SSI chỉ nằm trên máy chủ.

| Dịch vụ | Vai trò |
|---|---|
| 🐘 `db` | PostgreSQL 16 (cổng 5434) |
| 🎙️ `recorder` | Giữ kết nối WebSocket SSI, ghi nguyên văn bản tin ra `data/raw/<ngày>/`; tự làm mới token, tự nối lại |
| ⚙️ `processor` | Mỗi 5 giây đưa phần mới của file thô vào `intraday_room`, `index_intraday` |
| ⏰ `daily` | 15:45 thứ 2–6: số cuối ngày, cảnh báo, cờ học máy, đối chiếu chất lượng; thiếu thì chạy bù, SSI trễ thì thử lại mỗi giờ tới 23:00 |
| ⚡ `api` | FastAPI, tài liệu tự sinh tại `/docs` |
| 📊 `dashboard` | Streamlit 6 trang |

## 🚀 Bắt đầu nhanh

### Cần chuẩn bị

| | Yêu cầu | Ghi chú |
|:-:|---|---|
| 🐳 | **Docker Desktop** (hoặc Docker Engine + Compose ≥ 2.24) | Không cần cài Python nếu chỉ chạy |
| 🔑 | **Khoá SSI FastConnect Data** | Đăng ký dịch vụ API trên iBoard SSI, chỉ cần quyền **đọc dữ liệu thị trường** (không cần khoá đặt lệnh). Tài liệu: [guide.ssi.com.vn](https://guide.ssi.com.vn) |
| 🔌 | Cổng **5434**, **8001**, **8502** còn trống | Postgres, API, dashboard |
| 👥 | Quyền truy cập repo | Repo đang để riêng tư: nhờ chủ repo mời vào trước khi clone |

### Bốn bước chạy

```bash
# 1. Lấy mã nguồn
git clone https://github.com/MinhAnhFintech/GPM1-P2.git && cd GPM1-P2

# 2. Khai báo khoá SSI
cp .env.example .env            # mở .env, điền SSI_API_KEY và SSI_API_SECRET

# 3. Bật toàn bộ hệ thống
docker compose up -d --build

# 4. Nạp lịch sử lần đầu (~8 phút) rồi huấn luyện mô hình
docker compose run --rm daily python -m scripts.backfill --start 2024-01-01
docker compose run --rm daily python -m scripts.train_anomaly
```

> [!TIP]
> Mở **http://localhost:8502** (dashboard) và **http://localhost:8001/docs** (API). Thử kết nối SSI trước khi nạp
> dữ liệu: `docker compose run --rm --no-deps daily python -m scripts.check_ssi --ws 20`.

<details>
<summary><b>🧪 Chạy ngoài Docker để phát triển, chạy test</b></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-app.txt
pytest                                # 165 test, không cần SSI hay Postgres
python -m scripts.check_ssi --ws 20   # thử token và WebSocket SSI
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

<details>
<summary><b>🩺 Lỗi thường gặp</b></summary>

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `check_ssi` báo 403 / “Blocked” | Tường lửa của SSI chặn địa chỉ IP (mạng nhà, VPN) | Đổi mạng hoặc liên hệ SSI; bộ ghi tự nối lại khi được mở |
| Kết nối SSI bị cắt ngay | Thiếu User-Agent kiểu trình duyệt | Giữ mặc định `SSI_USER_AGENT`, không để trống |
| `port is already allocated` | Cổng 5434 / 8001 / 8502 đang bị dùng | Tắt chương trình đang dùng cổng hoặc đổi cổng trong `docker-compose.yml` |
| Dashboard báo chưa có dữ liệu | Chưa nạp lịch sử | Chạy bước 4 (`scripts.backfill`) |
| Trang *Trong phiên* trống | Ngoài giờ giao dịch hoặc bộ ghi không chạy hôm đó | Bình thường: mở lịch *Ngày đã ghi được* để xem ngày khác |
| Chưa có số cuối ngày hôm nay | SSI công bố trễ hơn 15:45 | Tác vụ `daily` tự thử lại mỗi giờ tới 23:00 |
</details>

## ☁️ Triển khai trên VPS (24/7)

Bộ ghi WebSocket chỉ ghi được khi máy chạy trong giờ giao dịch, nên bản chính chạy trên một VPS Linux.
Luôn kèm `docker-compose.vps.yml` (API và Postgres chỉ mở trên `127.0.0.1`).

```bash
git clone https://github.com/MinhAnhFintech/GPM1-P2.git ~/ffr && cd ~/ffr && cp .env.example .env
alias dc='docker compose -f docker-compose.yml -f docker-compose.vps.yml'
dc build recorder                                                # image chung cho mọi dịch vụ
dc run --rm --no-deps daily python -m scripts.check_ssi --ws 20  # thử trước: SSI có chặn IP của VPS không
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

<details>
<summary><b>🌍 Mở dashboard công khai bằng IP của VPS</b> (cách bản chạy thật đang dùng)</summary>

Mặc định `docker-compose.vps.yml` chỉ mở dashboard trong nội bộ máy chủ (`127.0.0.1:8502`). Để ai cũng xem được qua
`http://<ip-vps>:8502`, sửa dòng cổng của dịch vụ `dashboard` trong `docker-compose.vps.yml`:

```yaml
  dashboard:
    ports: !override
      - "8502:8502"          # mặc định: "127.0.0.1:8502:8502"
```

rồi chạy `dc up -d --no-deps dashboard`. Chỉ mở dashboard (chỉ đọc dữ liệu thị trường); **giữ nguyên** API (8001) và
Postgres (5434) ở `127.0.0.1`. Nếu VPS bật tường lửa: `ufw allow 8502/tcp`.
</details>

## 🔌 API

**26 endpoint**, trả JSON, giờ Việt Nam, tiền tính bằng **đồng**. Danh sách bọc trong `{as_of, data}`; lỗi có dạng
`{"error": {"code", "message"}}`. Đầy đủ tại `/docs`.

| Nhóm | Endpoint tiêu biểu | Chức năng |
|---|---|---|
| 🩺 `health` | `GET /health` · `/health/stream` · `/health/data-quality` | Trạng thái hệ thống, luồng WebSocket, chất lượng bản tin |
| 💸 `flow` | `GET /flow/summary` · `/ranking` · `/symbol/{mã}` · `/sector-heatmap` · `/net-history` | Chỉ báo, xếp hạng, ngành, bối cảnh dài hạn |
| ⚡ `flow` (trong phiên) | `GET /flow/intraday` · `/intraday/{mã}` · `/intraday-alerts` · `/intraday-days` | Luỹ kế từng phút, cảnh báo trong phiên |
| 🌐 `market` | `GET /market/index` · `/market/live` | VNINDEX, VN30, độ rộng thị trường |
| 🚨 `alerts` | `GET /alerts` · `POST /alerts/run` · `GET /alerts/config` | Truy vấn và sinh lại cảnh báo |
| 🤖 `anomaly` | `POST /anomaly/train` · `GET /anomaly/scores` · `/anomaly/evaluation` | Huấn luyện, điểm bất thường, đánh giá mô hình |
| 🧾 `report` | `GET /report/daily.pdf` | Báo cáo PDF một phiên |
| 📥 `ingest` | `POST /ingest/securities` · `/daily` · `/index` | Nạp dữ liệu từ SSI (nội bộ) |

## 📐 Phương pháp

<details open>
<summary><b>📊 Chỉ báo</b> (chỉ dùng dữ liệu đến hết phiên <i>t</i>)</summary>

| Chỉ báo | Cách tính |
|---|---|
| Ròng | Giá trị mua − giá trị bán của khối ngoại (gồm cả thoả thuận) |
| Cường độ | Ròng / (giá trị khớp lệnh + thoả thuận) × 100 |
| Luỹ kế 5 / 20 | Tổng ròng 5 / 20 phiên gần nhất; thiếu phiên thì để trống |
| Chuỗi | Số phiên liên tiếp mua ròng (+) / bán ròng (−) |
| Room đã dùng | (tổng room − room còn lại) / tổng room × 100 |
</details>

<details>
<summary><b>🚨 Cảnh báo</b></summary>

| Nguồn | Điều kiện | Mức |
|---|---|---|
| Thống kê | z của ròng so với **20 phiên trước** *t* | \|z\| ≥ 2: Trung bình · ≥ 3: Cao |
| Luật chuỗi | Mua/bán ròng liên tiếp chạm mốc 5, 10, 15… phiên | 5: Thấp · từ 10: Trung bình |
| Luật room | Room đã dùng ≥ 95% **và còn tăng** | Thấp · tăng ≥ 1 điểm %: Trung bình |
| Học máy | Isolation Forest gắn cờ ngoài mẫu | Cao |
| Trong phiên | Ròng từ đầu phiên so với trung bình \|ròng\| một ngày của 20 phiên trước | ≥ 2 lần: Chú ý · ≥ 3 lần: Mạnh |

Từ 01/2024 đến 30/11/2026 hệ thống sinh 3.665 cảnh báo cuối ngày. Hai luật nghiệp vụ và thống kê z-score chiếm gần
như toàn bộ; học máy chỉ gắn cờ những phiên khác thường nhất ở giai đoạn ngoài mẫu.

| Nguồn cảnh báo | Số lượng | Tỷ lệ |
|---|--:|--:|
| Luật chuỗi / room | 1.875 | 51,2% |
| Thống kê z-score | 1.764 | 48,1% |
| Học máy (Isolation Forest) | 26 | 0,7% |
| **Tổng** | **3.665** | **100%** |
</details>

### 🤖 Học máy: Isolation Forest

10 đặc trưng tỷ lệ/chuẩn hoá (cường độ, z, luỹ kế, chuỗi, thanh khoản, tốc độ room, tỷ trọng thoả thuận, lợi suất,
lợi suất vượt VN30). Dữ liệu chia **theo thời gian**: train → valid (chọn ngưỡng) → test (chỉ để đánh giá).
Không có nhãn nên đánh giá gián tiếp: cờ có đi trước biến động giá lớn trong 5 phiên tới không, và có tốt hơn
baseline z-score ở **cùng số cờ** không.

| Trên tập test (25/05 → 18/11/2026) | 🌲 Isolation Forest | 📏 Baseline z-score |
|---|:---:|:---:|
| P(sự kiện \| cờ), so với chung 10,4% | **24,0%** | 16,0% |
| Lift | **2,31** | 1,54 |
| Chênh biên độ giá 5 phiên sau cờ | **+1,88%** (p = 0,013) | không có ý nghĩa |
| Ổn định 5 seed (Jaccard) | 0,88 | – |

Chi tiết: [docs/danh-gia-mo-hinh.md](docs/danh-gia-mo-hinh.md).

## ✅ Kiểm thử và kiểm chứng

| | Kết quả |
|:-:|---|
| 🧪 | **165 test** (pytest), độ phủ mã **92%**; repository giả trong bộ nhớ nên chạy không cần SSI hay Postgres |
| 🎯 | Tổng ròng 30 mã **khớp tuyệt đối** số khối ngoại của chỉ số VN30 do SSI công bố (60/60 phiên) |
| 🚨 | Cảnh báo z-score 180 ngày tự tính lại: **thiếu 0, sai điểm 0, thừa 0**; không bỏ sót mốc chuỗi nào |
| ⚡ | Tổng trong phiên lúc đóng cửa khớp số tổng kết SSI (lệch 0,0%) |
| 🔎 | Đối chiếu CafeF: cùng dấu 100%; chênh lệch ở một số phiên do SSI tính cả giao dịch thoả thuận ([chi tiết](docs/doi-chieu-cafef.md)) |

## 🛠️ Vận hành

| Khi nào | Việc |
|---|---|
| 😴 Bình thường | Không cần làm gì: số cuối ngày tự cập nhật, thiếu thì tự chạy bù |
| 🩺 Kiểm tra nhanh | `GET /health`, `GET /health/stream`, trang *Trong phiên* |
| ▶️ Chạy cập nhật ngay | `dc run --rm daily python -m scripts.daily_job --now` |
| 🔁 Xử lý lại một ngày | `dc run --rm daily python -m scripts.process_raw --date YYYY-MM-DD` |
| 🤖 Huấn luyện lại (hằng tháng) | `dc run -d --name ffr-train daily python -m scripts.train_anomaly` |
| 🚨 Sinh lại cảnh báo | `curl -X POST localhost:8001/alerts/run -H 'Content-Type: application/json' -d '{"start":"2024-01-01","end":"YYYY-MM-DD"}'` |

> [!WARNING]
> Không khởi động lại `recorder` trong giờ giao dịch (9:00–15:00 thứ 2–6): dữ liệu trong phiên đã lỡ thì SSI không
> cho tải lại.

<details>
<summary><b>💻 Chạy trên laptop Windows (tuỳ chọn)</b></summary>

- `scripts/start.ps1`: mở Docker Desktop nếu đang tắt rồi bật các dịch vụ (không khởi động lại bộ ghi đang chạy).
- `scripts/register_schedule.ps1`: tự bật khi đăng nhập Windows (`-WakeAt0830` để máy tự thức lúc 08:30 khi cắm sạc).
- `scripts/start.ps1 -KeepAwake`: giữ máy và màn hình thức tới 15:10 để ghi trọn phiên.

Số liệu cuối ngày không cần máy bật thường xuyên (bật lúc nào hệ thống tự chạy bù); chỉ dữ liệu trong phiên cần máy
chạy trong giờ giao dịch.
</details>

## ❓ Hỏi đáp

<details>
<summary><b>Vì sao số âm (màu đỏ) nhiều vậy, có phải lỗi?</b></summary>

Không. Từ 02/01/2024 khối ngoại bán ròng 512/722 phiên (71%) trên rổ VN30, tổng ròng khoảng −272.506 tỷ đồng. Số
liệu được kiểm chứng khớp với chỉ số VN30 của SSI và với CafeF.
</details>

<details>
<summary><b>WebSocket có chạy ngoài giờ giao dịch không?</b></summary>

Kết nối vẫn mở 24/7, nhưng SSI chỉ đẩy bản tin trong giờ khớp lệnh (khoảng 9:15–14:45, nghỉ trưa 11:30–13:00,
thứ 2–6). Ngoài giờ, thanh trạng thái chuyển xám và ghi rõ thời điểm bản tin cuối.
</details>

<details>
<summary><b>Vì sao số của hệ thống khác CafeF ở vài phiên?</b></summary>

SSI tính cả giao dịch **thoả thuận**, CafeF chỉ tính khớp lệnh. Ở các phiên có thoả thuận lớn, giá trị ròng hai nguồn
khác nhau; dấu (mua hay bán ròng) vẫn trùng nhau.
</details>

<details>
<summary><b>Cảnh báo có phải khuyến nghị mua bán?</b></summary>

Không. Cảnh báo là tín hiệu thống kê để xem xét thêm. Học máy chỉ cho biết phiên nào có dòng tiền khác thường, không
dự báo chiều giá.
</details>

## 📁 Cấu trúc thư mục

```
📦 GPM1-P2
├── 🧠 src/
│   ├── core/          cấu hình, định dạng số Việt Nam, lời giải thích con số, lỗi chung
│   ├── ssi/           client REST (token, giới hạn tần suất, thử lại) và WebSocket (heartbeat, nối lại)
│   ├── domain/        dataclass nghiệp vụ
│   ├── repositories/  interface, SQLAlchemy (sql/), repo giả cho test (memory/)
│   ├── modules/       ingest · recorder · flow · market · alert · anomaly · health · report · securities
│   ├── api/           FastAPI app
│   └── app/           Streamlit (chỉ gọi HTTP), theme.css
├── 🧰 scripts/        backfill, daily_job, run_recorder, process_raw, train_anomaly, check_ssi, import_sqlite…
├── 📚 docs/           đối chiếu CafeF, đánh giá mô hình
├── 🗂️ config/         sectors_vn30.csv (ngành ICB, sửa tay được)
└── 🧪 tests/          165 test pytest
```

## ⚠️ Giới hạn đã biết

- Số khối ngoại của SSI **gồm cả giao dịch thoả thuận**; SSI không tách phần thoả thuận của khối ngoại.
- Thành phần VN30 hiện tại được áp cho cả lịch sử (thiên lệch sống sót).
- “Sự kiện” để đánh giá mô hình là biến động giá lớn (SSI không có dữ liệu tin tức).
- Dữ liệu trong phiên có từ 11/2026; cần khoảng 60–120 phiên để xây mô hình học máy theo phút.

## 📚 Tài liệu

| | |
|:-:|---|
| 🗺️ | [Kế hoạch triển khai](Kế%20hoạch%20triển%20khai%20Foreign%20Flow%20Radar.md): giai đoạn, danh sách API, quyết định thiết kế |
| 🔎 | [Đối chiếu dữ liệu với CafeF](docs/doi-chieu-cafef.md) |
| 🤖 | [Đánh giá mô hình Isolation Forest](docs/danh-gia-mo-hinh.md) |

<div align="center">

<br>

## 🧑‍💻 Người thực hiện

<table>
  <tr>
    <td align="center" width="320">
      <h3>Hoàng Minh Anh</h3>
      <sub>Phân tích · thiết kế · phát triển · triển khai</sub>
    </td>
  </tr>
</table>

<br>

<sub>📡 Dữ liệu: <b>SSI FastConnect Data</b> · Cảnh báo là tín hiệu để xem xét thêm, <b>không phải khuyến nghị đầu tư</b></sub>

<img src="docs/assets/footer.svg" width="100%" alt="">

</div>
