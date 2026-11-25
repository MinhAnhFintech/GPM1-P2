# Đánh giá Isolation Forest (ngoài mẫu)

Run 2, huấn luyện ngày 08/11/2026 bằng `python -m scripts.train_anomaly` (mặc định: contamination 0,02, seed 42,
1.000 cây). Dữ liệu: 30 mã VN30 hiện tại, SSI `securitiesSummary` + chỉ số VN30.

| Tập | Khoảng | Số dòng (mã × phiên) |
|---|---|---:|
| Train | 30/01/2024 → 11/11/2025 | 11.624 |
| Valid (chọn ngưỡng) | → 10/05/2026 | 3.479 |
| Test (đánh giá) | 11/05/2026 → 06/11/2026 | 3.770 (3.625 đã biết lợi suất 5 phiên tới) |

**Sự kiện** = |lợi suất vượt VN30 trong 5 phiên tới| ≥ 5,44% (phân vị 90% của train).
**Baseline** = z-score của ròng so với 20 phiên trước, gắn cờ đúng bằng số cờ của Isolation Forest.

| Chỉ số (test) | Isolation Forest | Baseline z-score |
|---|---:|---:|
| Số cờ / số dòng | 24 / 3.625 | 24 / 3.625 |
| Tỷ lệ gắn cờ | 0,66% | 0,66% |
| P(sự kiện) chung | 11,12% | 11,12% |
| P(sự kiện \| cờ) | **25,00%** | 16,67% |
| Lift | **2,25** | 1,50 |
| Chênh lợi suất theo chiều dòng tiền, 5 phiên | −0,12% (p = 0,93) | **−1,91% (p = 0,026)** |
| Chênh \|lợi suất\| 5 phiên | **+1,80% (p = 0,021)** | +0,51% (p = 0,26) |
| Ổn định theo 5 seed (Jaccard) | TB 0,82, thấp nhất 0,76 | – |

## Cách đọc

1. **Isolation Forest bắt được những phiên mà sau đó giá biến động mạnh hơn bình thường** (+1,8 điểm % biên độ 5
   phiên, p = 0,02), và tỷ lệ trúng "sự kiện" cao gấp 2,25 lần ngẫu nhiên. Nó **không** cho biết chiều giá.
2. **Baseline z-score cho thấy hiện tượng đảo chiều**: sau phiên khối ngoại mua/bán ròng cực mạnh, giá 5 phiên sau
   có xu hướng đi **ngược** chiều dòng tiền 1,9 điểm % (p = 0,026).
3. **Cỡ mẫu nhỏ**: mỗi bên chỉ 24 cờ; chênh lệch lift là 6 so với 4 lần trúng. Kết quả mang tính gợi ý, cần thêm dữ
   liệu (hoặc contamination cao hơn) để khẳng định.
4. **Tỷ lệ gắn cờ trên test (0,66%) thấp hơn mục tiêu 2%**: ngưỡng chọn trên valid (11/2025–05/2026), giai đoạn biến
   động mạnh hơn test — dấu hiệu phân phối thay đổi theo thời gian; nên huấn luyện lại định kỳ.
5. **Độ ổn định**: với 300 cây, Jaccard giữa các seed chỉ 0,57; tăng lên 1.000 cây (giảm phương sai, không chỉnh theo
   kết quả test) đưa lên 0,82. Đây là lần chỉnh tham số duy nhất sau khi xem test.

## Giới hạn

- "Sự kiện" là biến động giá lớn, đại diện cho tin tức/sự kiện doanh nghiệp (SSI không cung cấp dữ liệu tin tức).
- Thành phần VN30 hiện tại áp cho cả lịch sử (thiên lệch sống sót).
- Số khối ngoại của SSI gồm cả thoả thuận (xem [doi-chieu-cafef.md](doi-chieu-cafef.md)).
