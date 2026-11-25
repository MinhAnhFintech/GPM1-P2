---
name: foreign-flow-radar
description: Kiến thức toàn bộ dự án Foreign Flow Radar (ra-đa khối ngoại VN30, dữ liệu SSI Developer API v3) — backend FastAPI theo repository pattern, bộ ghi WebSocket, Postgres, dashboard Streamlit, cảnh báo z-score/luật, Isolation Forest, vận hành Docker và Task Scheduler trên Windows. Dùng khi sửa code, thêm API/trang/chỉ báo, huấn luyện lại mô hình, kiểm tra bộ ghi có đang ghi không, chạy backfill, hoặc xử lý sự cố SSI (chặn IP, thiếu mã, ô trống) trong repo CKGPM1-P2.
---

# Foreign Flow Radar

Theo dõi dòng tiền khối ngoại trên 30 mã VN30 bằng dữ liệu **chỉ đọc** của SSI: chỉ báo theo phiên, cảnh báo
thống kê + luật, phát hiện bất thường bằng Isolation Forest, theo dõi trong phiên qua WebSocket.

```
                 SSI REST ──► ingest ──┐
                                       ├─► Postgres ◄── flow / market / alert / anomaly ◄── FastAPI ◄── Streamlit
SSI WebSocket ──► recorder ──► data/raw/*.jsonl ──► processor ──┘
```

| Dịch vụ Docker | Lệnh | Cổng / dữ liệu |
|---|---|---|
| `db` | Postgres 16 | host `5434` |
| `recorder` | `scripts.run_recorder` — ghi nguyên văn bản tin WS, **không cần DB** | `data/raw/<ngày>/` |
| `processor` | `scripts.process_raw --watch 30` | raw → `intraday_room`, `index_intraday` |
| `daily` | `scripts.daily_job` — 15:45 thứ 2–6 | backfill 10 ngày + cảnh báo + IF + `_quality.json` |
| `api` | uvicorn `src.api.main:app` | http://localhost:8001/docs |
| `dashboard` | Streamlit `src/app/streamlit_app.py` | http://localhost:8502 |

Mọi dịch vụ ứng dụng dùng chung image `foreign-flow-radar-app:latest` (build bởi service `recorder`), `TZ=Asia/Ho_Chi_Minh`.

## Luật bắt buộc (đọc trước khi làm bất cứ gì)

1. **Không bao giờ khởi động lại `recorder` trong 9:00–15:00 ngày thường** — mất bản tin không lấy lại được.
   Sửa code giữa phiên: `docker compose build recorder` (chỉ build image) rồi
   `docker compose up -d --no-deps api dashboard processor daily`. Ngoài giờ mới `docker compose up -d --build`.
2. **Bí mật chỉ nằm trong `.env`** (đã gitignore): `SSI_API_KEY`, `SSI_API_SECRET`. Không in, không ghi ra file khác,
   không commit. Dự án **chỉ đọc dữ liệu thị trường — KHÔNG lưu/dùng private key** (private key chỉ để đặt lệnh).
3. **Không commit** khi người dùng chưa bảo; họ muốn commit một lần khi xong hết.
4. Dự án **tách biệt hoàn toàn** với `Downloads\Manh_CKGOI1` (cổng 5433/8000/8501). Không sửa repo đó.
5. **Dữ liệu trong phiên là TUỲ CHỌN** (quyết định 17/11/2026: máy người dùng không phải lúc nào cũng bật). Room từng
   phút chỉ có khi bộ ghi chạy lúc đó, SSI không cho tải lại. Mọi chỉ báo / cảnh báo / ML / PDF dùng số cuối ngày, tải
   lại được bất cứ lúc nào và `daily` tự chạy bù. Đừng thêm tính năng bắt buộc máy phải bật trong giờ giao dịch.
6. Không đổi cài đặt nguồn/wake timer của Windows khi chưa hỏi.
7. Kiểm tra SSI bằng client thật (`python -m scripts.check_ssi`), **không** bằng `curl` ẩn danh (WAF luôn trả 403).

## Bản đồ code

```
src/core/          config (.env → Settings), errors (AppError → {"error":{code,message}}), schemas (ListOut {as_of,data})
src/ssi/           client.py (REST: token, ≤5 rps, retry) · stream.py (WS: PING/PONG, reconnect, renew token)
src/domain/        dataclass nghiệp vụ — tiền = đồng (int), KL = cổ phiếu, % = phần trăm (1.5 = 1,5%)
src/repositories/  base.py (Protocol) · sql/ (SQLAlchemy Core, upsert ON CONFLICT) · memory/ (repo giả cho test)
src/modules/<m>/   router.py (HTTP) → service.py (nghiệp vụ) → schemas.py (Pydantic); hàm thuần tách riêng
                   ingest · recorder · flow · market · alert · anomaly · health · securities · report (PDF)
src/container.py   composition root duy nhất — router lấy service qua Depends(container.x_service)
src/api/main.py    FastAPI app, gắn 7 router + error handlers
src/app/           Streamlit, CHỈ gọi backend qua HTTP (api_client.py), không import SQL/SSI
scripts/           backfill, daily_job, run_recorder, process_raw, train_anomaly, check_ssi, build_sectors, init_db,
                   start.ps1, keep_awake.ps1, register_schedule.ps1
config/sectors_vn30.csv   ngành ICB của 30 mã, sửa tay được (ghi đè ngành tự suy)
assets/fonts/      DejaVu Sans (+ LICENSE) cho báo cáo PDF tiếng Việt — COPY vào image
docs/              doi-chieu-cafef.md, danh-gia-mo-hinh.md
tests/             pytest (~127 test), SQLite in-memory + repo memory/ + MockTransport + AppTest
```

## Tài liệu chi tiết — đọc file phù hợp với việc đang làm

| Việc | Đọc |
|---|---|
| API, DB schema, repository, chỉ báo, luật cảnh báo, thêm endpoint | [references/backend.md](references/backend.md) |
| SSI REST/WebSocket, định dạng bản tin, lỗi dữ liệu SSI đã gặp | [references/ssi.md](references/ssi.md) |
| Dashboard Streamlit: trang, helper, màu, định dạng số, thêm trang | [references/frontend.md](references/frontend.md) |
| Isolation Forest: đặc trưng, chia tập, đánh giá, huấn luyện lại | [references/ml.md](references/ml.md) |
| Docker, lịch tự chạy, kiểm tra bộ ghi, backfill, xử lý sự cố | [references/ops.md](references/ops.md) |

## Việc hay gặp — lệnh nhanh

```powershell
docker compose ps                                                     # 6 dịch vụ phải Up
Invoke-RestMethod http://localhost:8001/health                        # status, ws_connected, last_room_ts, last_daily_date
Invoke-RestMethod "http://localhost:8001/health/data-quality?date=2026-11-12"
docker compose logs --since 30m recorder processor                    # bộ ghi + bộ xử lý
docker compose logs daily | Select-String "Đối chiếu"                 # đối chiếu cuối ngày
docker compose run --rm daily python -m scripts.backfill --start 2026-11-01 --end 2026-11-16
docker compose run --rm daily python -m scripts.daily_job --now
docker compose run --rm daily python -m scripts.process_raw --date 2026-11-12
docker compose run --rm daily python -m scripts.train_anomaly
.\.venv\Scripts\python.exe -m pytest -q                               # test ngoài Docker (venv của dự án)
```

## Quy ước khi sửa code

- Thêm tính năng theo lớp: domain → repository Protocol (base.py) → sql/ + memory/ → service → schemas → router →
  `container.py` → test. Router không import SQL/SSI; service không biết HTTP.
- Công thức là **hàm thuần, không nhìn trước**: giá trị ở phiên t chỉ dùng dữ liệu ≤ t (z-score dùng 20 phiên TRƯỚC t).
- Ghi DB luôn **idempotent**: upsert theo khoá chính; cảnh báo dùng `replace_range(start, end, sources, items)`.
- Thiếu dữ liệu là `None` (UI hiện "–"), **không tự điền 0**. SSI để trống ≠ 0.
- Lỗi nghiệp vụ: `raise AppError(code, "thông điệp tiếng Việt", status)`.
- Comment, docstring, thông điệp, nhãn UI viết **tiếng Việt**; ghi rõ lý do + ngày kiểm chứng khi xử lý một quirk của SSI.
- Chưa có Alembic: đổi schema bảng → `python -m scripts.init_db --recreate <bảng>` (xoá dữ liệu bảng đó — hỏi trước).
- Sau khi sửa: chạy `pytest`; sửa dashboard thì kiểm thêm bằng `streamlit.testing.v1.AppTest` (xem frontend.md).
