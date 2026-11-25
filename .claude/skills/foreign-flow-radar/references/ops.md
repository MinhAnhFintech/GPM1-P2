# Vận hành — Docker, lịch tự chạy, kiểm tra, xử lý sự cố

**Từ 18/11/2026 hệ thống chạy chính trên VPS Linux** (`~/ffr`, `docker-compose.vps.yml`: cổng chỉ nghe 127.0.0.1,
xem dashboard qua `ssh -L 8502:localhost:8502`). Người dùng tự chạy lệnh trên VPS — đưa lệnh, không tự SSH vào.
Lệnh chạy lâu: `dc run -d --name <tên> daily python -m …` rồi `docker logs -f <tên>` (chạy foreground thì rớt SSH là
mất tiến trình). Laptop: đã gỡ lịch tự chạy, bỏ tự chạy khi mở VS Code, `docker compose stop` (dữ liệu vẫn giữ);
KHÔNG bật lại bộ ghi laptop khi VPS đang ghi (hai kết nối WebSocket cùng key SSI).

Trước đó máy chạy là **laptop Windows 11** (Docker Desktop + WSL2), thường chạy pin, dùng **Modern Standby**. Người
dùng hay bật máy muộn — phiên sáng khi đó mất phần trong phiên (số cuối ngày vẫn backfill được).

## Chế độ vận hành (từ 17/11/2026)

Máy **không cần bật** trong giờ giao dịch. Task Scheduler chỉ chạy `start.ps1` **khi đăng nhập** (không WakeToRun).
`daily` khởi động là chạy bù; SSI chưa công bố `securitiesSummary` (17/11: 16:07 vẫn chưa có) → thử lại mỗi giờ tới 23:00.
`/health.status` chỉ xét DB + token SSI; bộ ghi tắt = bình thường. Muốn ghi trọn phiên một ngày: `start.ps1 -KeepAwake`;
muốn tự thức 08:30: `register_schedule.ps1 -WakeAt0830` (cần cắm sạc). Không đặt lịch trực trong phiên cho Claude nữa.

## Lịch một ngày giao dịch (giờ VN) — khi máy có bật

| Giờ | Việc |
|---|---|
| 08:30 thứ 2–6 | Chỉ khi đăng ký `-WakeAt0830`: Task Scheduler đánh thức máy (nếu cắm sạc) và chạy `start.ps1 -KeepAwake` |
| 09:00 / 09:15 | ATO / LO trên HOSE; bản tin `room` đầu tiên khoảng **09:16**, sau đó mỗi phút một bản tin / mã |
| 11:30–13:00 | Nghỉ trưa — không có bản tin là bình thường |
| 15:00 | Đóng cửa; `keep_awake.ps1` thả máy lúc 15:10 |
| 15:45 thứ 2–6 | Service `daily`: backfill 10 ngày gần nhất (lùi tới phiên mới nhất trong DB nếu lâu hơn) → cảnh báo → IF → `_quality.json` (lỗi thì thử lại 3 lần, cách 30 phút). **Khi container khởi động** mà phiên gần nhất đã qua 15:45 chưa có số cuối ngày → chạy bù ngay |

## Khởi động

- `scripts/start.ps1`: mở Docker Desktop nếu tắt (chờ ≤ 3 phút) → kiểm `.env` → `docker compose up -d --no-recreate`
  (**không** khởi động lại bộ ghi đang chạy) → ngày thường trước 15:10 bật `keep_awake.ps1` nếu chưa có → in `/health`.
- Tự chạy khi mở thư mục trong VS Code: `.vscode/tasks.json` (`runOn: folderOpen`).
- Tự chạy theo giờ: `scripts/register_schedule.ps1` (đã đăng ký) — trigger 08:30 thứ 2–6 + khi đăng nhập; WakeToRun,
  StartWhenAvailable, chạy cả khi dùng pin; log `data\start.log`; gỡ bằng `-Remove`.
  Wake timer máy này: **cắm sạc thì bật, chạy pin thì tắt** (để nguyên, không tự đổi). Máy tắt hẳn → không tự bật;
  task chạy ngay khi đăng nhập.
- `scripts/keep_awake.ps1 [-Until 15:30]`: `SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED)`
  mỗi 60 s. Phải giữ **cả màn hình** vì Modern Standby: màn hình tắt là cả máy vào standby, Docker bị treo
  (13/11/2026 mất 11:41–12:51 và 14:32–14:42 khi chỉ có ES_SYSTEM_REQUIRED). Không chặn được gập máy/hết pin/tắt máy.
  Log: `data/raw/keep_awake.log`.

## "Có đang ghi không?" — quy trình kiểm tra

1. `docker compose ps` — 6 dịch vụ Up.
2. `Invoke-RestMethod http://localhost:8001/health`:
   - `ws_connected: true` = `_status.json` có `connected` và được làm tươi trong 180 s (chỉ nói kết nối còn mở).
   - `room_stale: true` = trong giờ khớp lệnh mà > 3 phút không có bản tin room → **dữ liệu không chảy** dù vẫn kết nối.
   - `last_room_ts` = lúc nhận bản tin room cuối (trong giờ giao dịch phải cách hiện tại ≤ ~1–2 phút).
   - `last_daily_date` = phiên mới nhất trong `daily_foreign`.
   - `status: degraded` ngoài giờ có thể chỉ vì `ssi_token_ok`/`ws` — xem từng trường.
3. File thô hôm nay: `Get-ChildItem data\raw\<YYYY-MM-DD>`; đếm dòng `room.jsonl`
   (30 mã × ~1 bản tin/phút trong giờ khớp lệnh).
4. Sự kiện kết nối: `Get-Content data\raw\<ngày>\_events.jsonl -Tail 20` (connected / disconnected / token_renew
   khoảng 15 phút một lần là bình thường).
5. `Invoke-RestMethod "http://localhost:8001/health/data-quality?date=<ngày>"` — số mã nhận được, thiếu mã, mất kết nối.
6. Log: `docker compose logs --since 30m recorder processor`.
7. Nghi máy ngủ: `Get-WinEvent -FilterHashtable @{LogName='System'; Id=42,107,506,507} -MaxEvents 20`
   (506 vào / 507 ra Modern Standby, 42 sleep, 107 resume).

## Sau giờ giao dịch / bù dữ liệu

- Đối chiếu cuối ngày: `docker compose logs daily | Select-String "Đối chiếu"` — kỳ vọng 30/30 mã lệch ≤ 1%.
- Bù số cuối ngày (khi máy tắt lúc 15:45 hoặc job lỗi):
  `docker compose run --rm daily python -m scripts.backfill --start <từ> --end <đến>` (chạy lại không trùng), hoặc
  `docker compose run --rm daily python -m scripts.daily_job --now` cho hôm nay (gồm cả `_quality.json`).
- Xử lý lại file thô một ngày vào DB: `docker compose run --rm daily python -m scripts.process_raw --date <ngày>`.
- **SSI không cho tải lại dữ liệu room trong phiên đã lỡ.** Ngoại lệ duy nhất: người dùng có file SQLite của bộ ghi
  khác (`data/data/<ngày>.sqlite`, bảng `quote` có `f_buy_val`…) → `python -m scripts.import_sqlite <file…> [--dry-run]`
  (chạy trên máy host). Chỉ bù phút ngoài khoảng bộ ghi SSI đã ghi, luỹ kế lấy cummax theo phút, `source="sqlite_ngoai"`,
  trang Trong phiên hiện ghi chú. Nguồn đó không gồm thoả thuận, cuối phiên lệch 0,1–2,5% so với SSI; file chỉ có
  sổ lệnh (src `ssi_*`, cột f_* trống) bị bỏ qua. 18/11/2026 đã nhập 04, 06, 11/11 cả phiên + ATO 10/11.
- Nạp lịch sử lần đầu: `backfill --start 2024-01-01` (~8 phút) rồi `train_anomaly`.

## Sửa code và triển khai

| Thời điểm | Lệnh |
|---|---|
| Ngoài 9:00–15:00 | `docker compose up -d --build` |
| Trong giờ giao dịch | `docker compose build recorder` (chỉ build image chung) → `docker compose up -d --no-deps api dashboard processor daily` |
| Chỉ đổi dashboard/API | như dòng trên nhưng chỉ liệt kê service cần |

Image `foreign-flow-radar-app:latest` do service `recorder` build (`pull_policy: never` ở các service khác).
Code nằm trong image (không mount) → sửa code phải rebuild. `data/` và `models/` là volume mount.

## Sự cố đã gặp — chẩn đoán và cách xử lý

| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| `_events.jsonl` liên tục `disconnected handshake HTTP 403`; REST trả "Blocked - SSI" | **Cloudflare WAF của SSI chặn IP công cộng** (10/11/2026) — không do code/credential/tần suất | Đổi mạng (bật lại wifi chưa chắc đổi IP) hoặc người dùng liên hệ SSI gỡ chặn (báo IP, thời điểm, mô tả: client chỉ đọc dữ liệu, ~8 lần xin token/giờ). Bộ ghi tự nối lại. Kiểm tra bằng `check_ssi`, không bằng curl |
| Container chạy tốt nhưng host không vào được `localhost:8001/8502` (empty reply) sau khi đổi mạng | Tiến trình `wslrelay` cũ chiếm cổng 127.0.0.1 + port forwarding Docker hỏng | `Stop-Process -Name wslrelay -Force` rồi `docker compose up -d --force-recreate --no-deps api dashboard` (**không** recreate recorder) |
| Khoảng trống giữa phiên, `_events` không có disconnect | Máy vào Modern Standby (màn hình tắt) | Kiểm sự kiện 506/507; đảm bảo `keep_awake.ps1` đang chạy (có ES_DISPLAY_REQUIRED), cắm sạc |
| Job ngày lỗi `no_securities` | SSI trả rổ VN30 sai (chỉ dòng "VN30") | Đã có chốt chặn `_basket_members`; chạy lại `daily_job --now` |
| Thiếu GVR trong phiên (29/30) / ô "–" ngành Hoá chất | GVR hết room, SSI không phát hoặc để null | Bình thường; không điền 0 |
| 12:52 lỗi DNS rồi tự nối lại | Mạng chập chờn giờ nghỉ trưa | Không mất dữ liệu; không cần làm gì |
| Không có `data/raw/<hôm nay>` | Máy tắt/ngủ suốt phiên | Không lấy lại được phần trong phiên; backfill số cuối ngày |
| Dashboard chưa thấy số mới sau backfill | Cache `fetch` 5 phút | Đợi hoặc tải lại trang / nút Thử lại |

## Bảo mật và giới hạn khi vận hành

- `.env` chứa key SSI — không đọc ra màn hình, không sao chép, không commit. `.env.example` là mẫu.
- Không đổi power plan / wake timer / cài đặt Windows nếu người dùng chưa đồng ý.
- Không khởi động lại `recorder` trong giờ giao dịch, kể cả bằng `docker compose up -d` có thay đổi cấu hình recorder.
- Không đụng tới dự án `Downloads\Manh_CKGOI1` (Postgres 5433, API 8000, Streamlit 8501).
