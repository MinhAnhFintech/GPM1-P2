# Học máy — Isolation Forest phát hiện phiên khối ngoại bất thường

Code: `src/modules/anomaly/` (`features.py`, `model.py`, `service.py`, `router.py`), script `scripts/train_anomaly.py`,
báo cáo `docs/danh-gia-mo-hinh.md`. Mô hình lưu ở `models/iforest_<YYYYmmdd_HHMMSS>.joblib` (gitignore), metadata ở
bảng `model_runs`.

## Bài toán

Một mô hình chung cho cả 30 mã VN30, mỗi dòng = (mã, phiên). Không có nhãn → học không giám sát. Đánh giá gián tiếp:
cờ bất thường có đi trước biến động giá lớn không, và có tốt hơn baseline z-score ở **cùng số cờ** không.

## Đặc trưng (features.py) — chỉ dùng dữ liệu đến hết phiên t

| Tên | Ý nghĩa |
|---|---|
| `intensity` | net / tổng giá trị giao dịch (khớp + thoả thuận) |
| `z_net` | (net − mean) / std của 20 phiên **trước** t |
| `cum5_ratio`, `cum20_ratio` | tổng net 5/20 phiên / tổng giá trị giao dịch 5/20 phiên |
| `streak` | chuỗi mua/bán ròng (dùng chung `next_streak` với flow) |
| `log_turnover` | log(giá trị giao dịch / TB 20 phiên trước) |
| `room_speed_5` | thay đổi % room đã dùng sau 5 phiên (thiếu room → 0) |
| `deal_share` | tỷ trọng thoả thuận |
| `ret_1` | lợi suất phiên (từ `pct_change`, thiếu thì từ `close_adj`) |
| `abn_ret_1` | lợi suất vượt chỉ số VN30 |

Mọi đặc trưng là tỷ lệ/chuẩn hoá nên không phụ thuộc quy mô mã. `ready()` bỏ dòng thiếu đặc trưng (≈ 20 phiên đầu
mỗi mã). Nhãn đánh giá — **không đưa vào mô hình**: `fwd_abn_5` = lợi suất 5 phiên tới của mã − của VN30;
`net_sign` = dấu net phiên t.

## Huấn luyện (model.py, service.py)

- Chia **theo thời gian**, không xáo trộn. Mặc định: `valid_end = phiên cuối − 6 tháng`, `train_end = valid_end − 6 tháng`.
  Tối thiểu train 500, valid 100, test 100 dòng (không đủ → `not_enough_data` 422).
- Chuẩn hoá robust: trung vị và MAD (`scale="normal"`) của **train**; MAD = 0 → 1.
- `IsolationForest(n_estimators=1000, contamination="auto", random_state=seed, n_jobs=-1)`.
  Điểm bất thường = `−score_samples` (càng lớn càng bất thường).
- Ngưỡng: phân vị `1 − contamination` của điểm trên **valid** (mặc định contamination 0,02 → 2% valid bị gắn cờ).
- "Sự kiện" = |fwd_abn_5| ≥ phân vị 90% của train.
- Giải thích từng cờ: 3 đặc trưng lệch xa trung vị train nhất (theo z robust) → `top_features`, nhãn tiếng Việt
  trong `FEATURE_LABELS`.
- Đo ổn định: huấn luyện thêm 4 seed (seed+1..seed+4), Jaccard tập cờ trên test so với seed gốc.

## Chỉ số đánh giá trên test (chỉ dòng đã biết lợi suất 5 phiên tới)

`flag_rate`, `event_base_rate` = P(sự kiện), `event_hit_rate` = P(sự kiện | cờ), `lift`,
`fwd_ret_diff` (TB fwd_abn_5 × dấu net, cờ − không cờ; p Welch), `fwd_abs_diff` (TB |fwd_abn_5|; p Mann-Whitney một
phía), `seed_stability` (jaccard_mean/min). Baseline: k dòng có |z_net| lớn nhất, k = số cờ của IF.

## Kết quả hiện tại — run 2 (08/11/2026, contamination 0,02, seed 42)

Train 30/01/2024 → 11/11/2025 (11.624 dòng) · valid → 10/05/2026 (3.479) · test 11/05 → 06/11/2026 (3.625 có nhãn).
Sự kiện ≥ 5,44%.

| | Isolation Forest | Baseline z-score |
|---|---:|---:|
| Cờ / dòng | 24 / 3.625 (0,66%) | 24 / 3.625 |
| P(sự kiện \| cờ) vs chung 11,12% | **25,00%**, lift **2,25** | 16,67%, lift 1,50 |
| Chênh lợi suất theo chiều dòng tiền | −0,12% (p 0,93) | **−1,91% (p 0,026)** — đảo chiều |
| Chênh \|lợi suất\| 5 phiên | **+1,80% (p 0,021)** | +0,51% (p 0,26) |
| Jaccard 5 seed | TB 0,82, min 0,76 | – |

Cách đọc: IF bắt phiên mà sau đó giá **biến động mạnh hơn** (không cho biết chiều); z-score cực đoan có xu hướng
**đảo chiều**. Cỡ mẫu nhỏ (24 cờ) → mang tính gợi ý. Tỷ lệ cờ trên test thấp hơn 2% → phân phối trôi theo thời gian,
nên huấn luyện lại định kỳ. Tăng 300 → 1.000 cây là lần chỉnh duy nhất sau khi xem test (để giảm phương sai).

**VPS (18/11/2026, dữ liệu tới 18/11):** train 30/01/2024 → 23/11/2025 (11.844) · valid → 22/05/2026 (3.559) · test
25/05 → 18/11/2026 (3.557 có nhãn). IF 25 cờ, P(sự kiện|cờ) 24,0% vs chung 10,4% → lift 2,31 (baseline 1,54);
chênh |lợi suất| +1,88% (p 0,013); baseline z-score vẫn đảo chiều −1,76% (p 0,035); Jaccard TB 0,88, min 0,85 →
nhất quán với run 2. Lần train đầu trên VPS chạy khi CHƯA có chỉ số VN30 (backfill dừng giữa chừng) → lệch; nay
`train()` báo `missing_index` nếu thiếu VN30.

Giới hạn: "sự kiện" là biến động giá lớn (không có dữ liệu tin tức); thành phần VN30 hiện tại áp cho cả lịch sử
(thiên lệch sống sót); số khối ngoại SSI gồm thoả thuận.

## Dùng mô hình trong vận hành

- `AnomalyService.publish_alerts(start, end, run_id)` chấm điểm và ghi cờ thành cảnh báo **mức Cao, `source="iforest"`**
  qua `replace_range(..., ["iforest"], ...)`. **Chỉ phần ngoài mẫu** (sau `valid_end`) — không gắn cờ trên dữ liệu
  đã dùng để chọn ngưỡng.
- `scripts/backfill.run` (và vì vậy `daily_job` 15:45) tự gọi `publish_alerts` cho khoảng vừa cập nhật nếu đã có mô
  hình; chưa có thì bỏ qua với thông báo `no_model`. Nhiều ngày liền 0 cờ là bình thường (tỷ lệ cờ < 1%).
- `_load()` dùng run mới nhất; `model_runs.path` chỉ lưu tên file — run cũ có đường dẫn Windows tuyệt đối vẫn tìm được
  theo tên trong `MODEL_DIR` (container: `/app/models`, mount `./models`).

## Lệnh

```powershell
docker compose run --rm daily python -m scripts.train_anomaly                         # mặc định
docker compose run --rm daily python -m scripts.train_anomaly --contamination 0.03 --seed 7
docker compose run --rm daily python -m scripts.train_anomaly --train-end 2025-06-30 --valid-end 2025-12-31
Invoke-RestMethod http://localhost:8001/anomaly/evaluation
Invoke-RestMethod "http://localhost:8001/anomaly/scores?only_anomalies=true"
```

Script in bảng IF vs baseline, ghi cờ ngoài mẫu, lưu run mới (run mới nhất tự thành mô hình đang dùng).
Sau khi huấn luyện lại: cập nhật `docs/danh-gia-mo-hinh.md` và mục "Kết quả hiện tại" ở file này.

## Nguyên tắc khi sửa phần ML

- Không để rò rỉ tương lai: đặc trưng chỉ dùng `shift`/rolling trên quá khứ; nhãn `fwd_*` chỉ dùng để đánh giá.
- Không chỉnh tham số theo kết quả test; nếu buộc phải chỉnh, ghi rõ trong docs như lần tăng số cây.
- Thêm đặc trưng: thêm vào `FEATURES` + `FEATURE_LABELS`, cập nhật `tests/test_anomaly.py`, huấn luyện lại (mô hình
  cũ không dùng được với bộ đặc trưng mới).
