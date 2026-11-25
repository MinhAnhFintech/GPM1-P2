# Đối chiếu dữ liệu khối ngoại: SSI (dự án) và CafeF

Kiểm tra GD 2 trong kế hoạch: 3 mã × 3 phiên. Thực hiện ngày 08/11/2026.

- **Dự án**: bảng `daily_foreign`, nạp từ SSI `securitiesSummary` (`totalForeignBuyValue`, `totalForeignSellValue`).
- **CafeF**: `cafef.vn/du-lieu/ajax/pagenew/datahistory/gdkhoingoai.ashx?Symbol=<mã>` (`GtMua`, `GtBan`, `GTDGRong`).

Đơn vị: tỷ đồng.

| Mã | Phiên | Mua SSI | Mua CafeF | Bán SSI | Bán CafeF | Ròng SSI | Ròng CafeF | Lệch ròng |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| FPT | 04/11 | 220,644 | 220,638 | 37,447 | 37,444 | 183,197 | 183,195 | 0,00% |
| FPT | 05/11 | 97,919 | 77,700 | 144,465 | 123,913 | −46,546 | −46,213 | 0,72% |
| FPT | 06/11 | 77,447 | 53,024 | 228,828 | 204,411 | −151,381 | −151,387 | 0,00% |
| ACB | 04/11 | 45,554 | 11,063 | 138,852 | 138,841 | **−93,298** | **−127,778** | **27%** |
| ACB | 05/11 | 34,563 | 17,086 | 44,982 | 27,505 | −10,419 | −10,419 | 0,00% |
| ACB | 06/11 | 54,070 | 18,432 | 78,695 | 43,053 | −24,625 | −24,621 | 0,02% |
| HPG | 04/11 | 103,459 | 103,458 | 49,518 | 49,511 | 53,940 | 53,947 | 0,01% |
| HPG | 05/11 | 82,625 | 82,623 | 67,644 | 67,640 | 14,982 | 14,982 | 0,00% |
| HPG | 06/11 | 41,239 | 41,237 | 68,317 | 68,315 | −27,078 | −27,078 | 0,00% |

## Kết luận

1. **Số khối ngoại của SSI gồm cả giao dịch thoả thuận; CafeF chỉ tính khớp lệnh.** Ở các phiên có thoả thuận giữa hai
   nhà đầu tư nước ngoài (FPT 06/11: +24,4 tỷ ở cả hai chiều), mua và bán của SSI cùng cao hơn CafeF một khoản như nhau
   nên giá trị ròng vẫn trùng.
2. **8/9 cặp khớp giá trị ròng (lệch ≤ 0,72%).** Riêng ACB 04/11 lệch 34,5 tỷ: khối ngoại mua ~34,5 tỷ ACB qua thoả
   thuận từ nhà đầu tư trong nước (chỉ chiều mua chênh). Đây là khác biệt định nghĩa, không phải lỗi dữ liệu.
3. **Hệ quả cho dự án**:
   - Cường độ ròng chia cho (giá trị khớp + giá trị thoả thuận) để mẫu số cùng phạm vi với tử số.
   - Cờ `pt_dominated` trên cảnh báo: SSI không tách thoả thuận của khối ngoại, nên dùng tỷ trọng thoả thuận trong
     tổng giá trị giao dịch của mã làm xấp xỉ (xem module `alert`).
4. **Room còn lại** lệch 0,1–0,3% giữa hai nguồn (ví dụ HPG 06/11: SSI 2.288,0 triệu cổ, CafeF 2.290,5 triệu cổ), có
   thể do thời điểm chốt khác nhau. Dự án dùng số SSI cho nhất quán.

Kiểm tra chéo thêm: tổng ròng của 30 mã VN30 ngày 06/11 do dự án tính (−215,31 tỷ) trùng với
`netPurchasesForeignValue` của chỉ số VN30 trong SSI `indexSummary` (−215,31 tỷ).
