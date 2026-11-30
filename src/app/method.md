### Nguồn dữ liệu

- **SSI Developer API v3** (chỉ đọc dữ liệu thị trường): `securitiesSummary` cho dữ liệu từng phiên của từng mã,
  `indexSummary` cho chỉ số, `securitiesByBoard?index=VN30` cho thành phần rổ và mã ngành ICB.
- Dữ liệu cập nhật sau mỗi phiên bằng `python -m scripts.backfill --days 10`.
- Đơn vị: tiền tính bằng **đồng** (hiển thị đủ số, đúng như SSI trả về), khối lượng tính bằng **cổ phiếu**, thời gian theo giờ Việt Nam.

### Chỉ báo

| Chỉ báo | Cách tính |
|---|---|
| Ròng | Giá trị mua − giá trị bán của khối ngoại trong phiên |
| Cường độ ròng | Ròng / (giá trị khớp lệnh + giá trị thoả thuận) × 100 |
| Luỹ kế 5 / 20 phiên | Tổng ròng 5 / 20 phiên gần nhất, gồm phiên đang xem; chưa đủ phiên thì để trống |
| Chuỗi | Số phiên liên tiếp mua ròng (+) hoặc bán ròng (−) tính đến phiên đang xem |
| Room đã dùng | (Tổng room − room còn lại) / tổng room × 100 |
| Tốc độ room 5 phiên | Thay đổi của "room đã dùng" sau 5 phiên, đơn vị điểm phần trăm |
| Ngành | ICB supersector suy ra từ mã ICB cấp 4 của SSI (`config/sectors_vn30.csv`) |

Mọi chỉ báo ở phiên *t* chỉ dùng dữ liệu đến hết phiên *t*, không dùng dữ liệu tương lai.

### Cảnh báo

| Nguồn | Điều kiện | Mức |
|---|---|---|
| Thống kê | z = (ròng phiên *t* − trung bình) / độ lệch chuẩn, tính trên **20 phiên trước *t*** | \|z\| ≥ 2: Trung bình · ≥ 3: Cao |
| Luật chuỗi | Mua/bán ròng liên tiếp chạm mốc 5 phiên, rồi 10, 15, 20… | 5: Thấp · từ 10: Trung bình |
| Luật room | Room đã dùng ≥ 95% **và còn tăng** sau 5 phiên | Thấp · tăng ≥ 1 điểm %: Trung bình |
| Học máy | Isolation Forest gắn cờ mẫu dòng tiền bất thường (xem bên dưới) | Cao |

Mỗi mã mỗi phiên có tối đa một cảnh báo thống kê/luật gộp mọi lý do; từ 2 lý do trở lên ở mức Trung bình thì nâng lên
Cao. Cảnh báo học máy là một dòng riêng (nguồn "Học máy").
Luật chuỗi và room báo theo **sự kiện** (chạm mốc, room đang lấp) chứ không báo lặp lại mỗi ngày cho một trạng thái
kéo dài. Ngưỡng xem ở `GET /alerts/config`.

### Học máy: Isolation Forest

- **Đặc trưng** (mã × phiên, chỉ dùng dữ liệu đến phiên *t*, không phụ thuộc quy mô mã): cường độ ròng, z của ròng so
  với 20 phiên trước, ròng 5/20 phiên chia giá trị giao dịch, chuỗi, giá trị giao dịch so với trung bình 20 phiên,
  tốc độ room, tỷ trọng thoả thuận, lợi suất phiên và lợi suất vượt VN30.
- **Chia theo thời gian**: train → valid (chọn ngưỡng điểm để tỷ lệ gắn cờ = `contamination`, mặc định 2%) → test
  (chỉ để đánh giá). Mặc định valid và test mỗi phần 6 tháng cuối.
- **Sự kiện** để đối chiếu: |lợi suất vượt VN30 trong 5 phiên tới| vượt phân vị 90% của tập train (SSI không có dữ
  liệu tin tức nên dùng biến động giá lớn làm đại diện).
- **Baseline**: z-score, gắn cờ đúng bằng số cờ của Isolation Forest trên test để so cùng tỷ lệ.
- **Giải thích**: mỗi cờ kèm 3 đặc trưng lệch xa trung vị train nhất (đơn vị độ lệch chuẩn hoá MAD).
- Cờ chỉ được ghi vào bảng cảnh báo cho giai đoạn **ngoài mẫu** (sau valid).

### Giới hạn đã biết

- **Số khối ngoại của SSI gồm cả giao dịch thoả thuận.** CafeF chỉ tính khớp lệnh, nên hai nguồn có thể lệch ở các
  phiên khối ngoại thoả thuận với nhà đầu tư trong nước (đối chiếu 3 mã × 3 phiên: 8/9 khớp, xem
  `docs/doi-chieu-cafef.md`). SSI không tách phần thoả thuận của khối ngoại.
- **Thành phần VN30 là danh sách hiện tại**, áp cho cả lịch sử một năm. Mã từng thuộc rổ nhưng đã bị loại không có
  trong thống kê (thiên lệch sống sót).
- **Độ rộng thị trường** (số mã tăng/giảm) chỉ có từ 05/2025 và không có cho VN30; trước đó SSI trả số sai thang đo.
- Room còn lại lệch 0,1–0,3% so với CafeF do thời điểm chốt khác nhau.

### Màu sắc

Xanh lam đậm = mua ròng, đỏ = bán ròng, xám = cân bằng; màu chàm dùng cho các nút và điều khiển giao diện. Bảng màu
được thiết kế tối ưu độ tương phản trên nền sáng. Mỗi biểu đồ có bảng số liệu tương ứng trong mục "Bảng số liệu".
