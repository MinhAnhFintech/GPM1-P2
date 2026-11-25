# Frontend — Dashboard Streamlit

Chạy trong container `dashboard` (http://localhost:8502), `API_URL=http://api:8001`. Ngoài Docker:
`streamlit run src/app/streamlit_app.py --server.port 8502` (cần API ở `localhost:8001`).

**Nguyên tắc số 1: dashboard CHỈ gọi backend qua HTTP** (`src/app/api_client.py`). Không import `src.repositories`,
`src.ssi`, hay service. Mọi tính toán nằm ở backend; dashboard chỉ định dạng và vẽ.

## Cấu trúc

```
src/app/
  streamlit_app.py   set_page_config, khai báo PAGES (st.Page), sidebar (chọn phiên + trạng thái hệ thống), st.navigation(top)
  common.py          fetch/fetch_live, kpi(), show_error(), HELP/GLOSSARY, LEVEL_* , go_symbol(), table_key()/picked()
  api_client.py      ApiClient (httpx): get() → JSON, get_bytes() → file; lỗi → ApiError(message tiếng Việt, status, code)
  formatting.py      export lại src/core/formatting.py (vn_number, ty, pct, streak, date_label…) — dùng chung với PDF
  narrative.py       câu tóm tắt bằng lời (hàm thuần, có test)
  charts.py          Plotly: ranking_bars, sector_heatmap, symbol_panels, intraday_bars, intraday_line, market_panels
  method.md          nội dung trang Phương pháp
  views/             overview.py, live.py, alerts.py, symbol.py, market.py, method.py
.streamlit/config.toml   theme sáng/tối, toolbarMode="viewer"
```

## Các trang

| Trang | URL | Nội dung | API dùng |
|---|---|---|---|
| Tổng quan (mặc định) | `/` | Nút **Tạo báo cáo PDF → Tải báo cáo PDF** (`pdf_report`, chỉ gọi `/report/daily.pdf` khi bấm, giữ bytes trong `session_state["pdf-<ngày>"]`) → câu tóm tắt → 4 KPI → top mua/bán ròng (1/5/20 phiên, 5/10/15 mã) → bảng bấm được → heatmap ngành 20/60/120 ngày + bảng số + **khung ghi chú ô "–"** (`missing_note`) | `/flow/summary`, `/alerts?level=high`, `/flow/ranking`, `/flow/sector-heatmap`, `/securities` |
| Trong phiên (tuỳ chọn) | `/trong-phien?ngay=YYYY-MM-DD` | Hàng pills **"Ngày đã ghi được"** (`/flow/intraday-days`, callback đổi `lv_day`); ngày trống → giải thích máy tắt, không ảnh hưởng trang khác. KPI luỹ kế, VNINDEX live, khung **Cảnh báo trong phiên** (`/flow/intraday-alerts`, badge `:blue-badge[]`/`:red-badge[]`), ghi chú `st.info` khi dữ liệu nhập ngoài (`source`), thanh ròng từng mã, đường ròng cộng dồn một mã, bảng, chất lượng dữ liệu. `@st.fragment(run_every="30s")` chỉ khi 9:00–15:00 thứ 2–6 | `/flow/intraday`, `/flow/intraday/{mã}`, `/market/live`, `/health/data-quality` |
| Cảnh báo | `/canh-bao` | Lọc mức (pills), khoảng 1/7/30 ngày, mã; bảng tô nền cột "Mức"; bấm dòng → Theo mã | `/alerts`, `/securities` |
| Theo mã | `/theo-ma?ma=FPT` | Badge ngành, câu tóm tắt, 4 KPI, biểu đồ 4 ô chung trục thời gian, cảnh báo 30 ngày, bảng từng phiên | `/flow/symbol/{mã}`, `/alerts?symbol=` |
| Thị trường | `/thi-truong` | VNINDEX/VN30, 3/6/12 tháng; khối ngoại & tự doanh toàn sàn, độ rộng | `/market/index` |
| Phương pháp | `/phuong-phap` | Thuật ngữ, `method.md`, bảng đánh giá IF vs baseline | `/anomaly/evaluation` |

Sidebar: chọn **phiên** (lấy danh sách ngày từ `/market/index` 200 ngày) lưu ở `st.session_state["day"]` — mọi trang
(trừ Trong phiên) dùng `common.selected_day()`. Badge trạng thái từ `/health` (cache 30 s).

## Helper và mẫu bắt buộc

- `common.fetch(path, **params)` — `st.cache_data(ttl=300)`; dữ liệu đổi trong phiên dùng `common.fetch_live` (không cache).
  Sau khi backfill, dashboard có thể chậm tối đa 5 phút mới thấy số mới (hoặc tải lại trang / nút "Thử lại" xoá cache).
- Mọi lời gọi API bọc `try/except ApiError as err: common.show_error(err, "Không tải được …")`. 404 hiện `st.info`
  (thiếu dữ liệu là bình thường), lỗi khác hiện `st.error` + nút Thử lại.
- KPI: `common.kpi(col, label, value, note, help=, text=)` — **không dùng delta của `st.metric`** (mũi tên sai chiều với
  dấu −). `text=True` cho giá trị chữ dài (tên ngành).
- Bảng bấm để chuyển trang: `st.dataframe(..., on_select="rerun", selection_mode="single-row",
  key=common.table_key(name))` rồi `if s := common.picked(event, frame, "Mã", name): common.go_symbol(s)`.
- Độ rộng: `width="stretch"` (không dùng `use_container_width`). Plotly: `config={"displayModeBar": False}`.
- Giải thích thuật ngữ qua `help=common.HELP[...]`; thêm thuật ngữ mới vào `HELP`/`GLOSSARY`.

## Quy ước hiển thị

- **Xanh lam = mua ròng, đỏ = bán ròng, xám = cân bằng.** Màu chủ đạo UI là xám slate (`primaryColor #475569` /
  dark `#94a3b8`) — **không dùng đỏ/xanh cho nút, tab, lựa chọn** (dễ đọc nhầm thành mua/bán).
- `charts.PALETTE` (đã kiểm độ tương phản cả sáng/tối): light buy `#2a78d6`, sell `#e34948`; dark buy `#3987e5`,
  sell `#e66767`. Lấy chế độ bằng `common.theme_mode()` và truyền `mode` vào hàm vẽ.
- Không dùng hai trục y trên một biểu đồ: đại lượng khác thang đo → các ô xếp chồng chung trục thời gian
  (`make_subplots`). Thanh xếp hạng vẽ **độ lớn** (luôn mọc sang phải), nhãn giữ dấu.
- Số kiểu Việt Nam: `vn_number(1234567.89, 2)` → `1.234.567,89`; dấu âm là `−` (U+2212); `ty(v)` → `−215,3 tỷ`;
  `pct(18.14)` → `+18,14%`; `None` → `–`. Ngày: `date_label` → `Thứ Sáu, 06/11/2026`, `date_short` → `06/11/2026`.
- Ô thiếu trong bảng pandas: `.style.format(precision=1, na_rep="–")`. Mức cảnh báo luôn có **chữ** kèm màu
  (`LEVEL_LABEL`, `LEVEL_TINT`), không chỉ dựa vào màu.
- Ngôn ngữ cho người không chuyên: câu tóm tắt trước, số liệu sau; tránh thuật ngữ trần.

## Thêm một trang

1. Tạo `src/app/views/<ten>.py`: lấy `day = common.selected_day()` (nếu cần), `mode = common.theme_mode()`,
   `st.header(...)`, gọi API qua `common.fetch`.
2. Đăng ký trong `PAGES` ở `streamlit_app.py` với `url_path` tiếng Việt không dấu và icon `:material/...:`.
3. Hàm vẽ mới đặt trong `charts.py`, dùng `_layout()` và `PALETTE[mode]`; thêm test trong `tests/test_app.py`
   (chạy cho cả `light` và `dark`).

## Kiểm tra sau khi sửa

- `pytest tests/test_app.py` — định dạng, narrative, ApiClient, chart ở cả hai chế độ.
- Render thật một trang bằng AppTest (viết script tạm trong scratchpad, không thêm vào repo), với API đang chạy:

  ```python
  from streamlit.testing.v1 import AppTest
  at = AppTest.from_file("src/app/streamlit_app.py", default_timeout=60).run()
  assert not at.exception
  ```
  Dùng `at.switch_page("views/alerts.py").run()` để thử trang khác; đọc `at.markdown`, `at.dataframe`, `at.error`.
- Đưa code mới vào container: image chung do service `recorder` build (dashboard không có `build:`), nên luôn
  `docker compose build recorder` rồi `docker compose up -d --no-deps dashboard` — an toàn cả trong giờ giao dịch
  vì không đụng tới container bộ ghi.
