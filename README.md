# Dự báo rủi ro hủy niêm yết của doanh nghiệp phi tài chính tại Việt Nam

Dự án thu thập báo cáo tài chính của các doanh nghiệp niêm yết trên HOSE, HNX và UPCoM, tính các chỉ số tài chính rồi xây dựng mô hình **Logit** và **học máy** (Random Forest, XGBoost) để dự báo khả năng doanh nghiệp bị hủy niêm yết do suy kiệt tài chính hoặc vi phạm.

## Kết quả chính

| Mô hình | AUC train | AUC test | Gini test | KS test | CV AUC (5-fold) |
|---|---|---|---|---|---|
| Logistic Regression | 0.828 | 0.733 | 0.466 | 0.469 | 0.807 ± 0.034 |
| **Random Forest** | 0.969 | **0.778** | **0.556** | **0.484** | 0.825 ± 0.038 |
| XGBoost | 0.986 | 0.754 | 0.507 | 0.446 | 0.781 ± 0.039 |

- Tập test gồm **80 doanh nghiệp không xuất hiện trong tập train** (chia theo doanh nghiệp, các năm của cùng một công ty chỉ nằm ở train hoặc test).
- Tại ngưỡng KS tối ưu, Random Forest nhận diện đúng **71,6%** doanh nghiệp rủi ro (recall), với độ chính xác tổng thể 75,2%.
- **Logit** (sai số chuẩn cụm theo doanh nghiệp, Pseudo R² = 0,21): **ROA** (OR = 0,29, p < 0,01) và **vòng quay khoản phải thu** (OR = 0,23, p < 0,05) là hai yếu tố có ý nghĩa nhất. Cả hai đều làm giảm xác suất rủi ro. Tăng ROA thêm 1 độ lệch chuẩn làm xác suất rủi ro giảm trung bình khoảng 15 điểm phần trăm.
- Kiểm định Mann–Whitney: nhóm hủy niêm yết có thanh khoản, khả năng sinh lời, dòng tiền và vòng quay thấp hơn rõ rệt (p < 0,01).

![ROC](reports/figures/roc_curves.png)

## Dữ liệu

| | |
|---|---|
| Phạm vi | 266 doanh nghiệp phi tài chính (220 đang hoạt động, 46 đã hủy niêm yết / hủy ĐKGD), 2016–2025 |
| Quan sát | 2.304 doanh nghiệp-năm (bộ đầy đủ trước khi lọc: 2.508 quan sát, 293 mã) |
| Nguồn BCTC | API FireAnt. Phương án dự phòng là web scraping CafeF |
| Nguồn thị trường | `vnstock` (giá và khối lượng ngày, tổng hợp theo năm) |
| Nhãn | `Nhan_Y = 1` nếu doanh nghiệp thuộc nhóm hủy niêm yết do thua lỗ / âm vốn chủ sở hữu, vấn đề kiểm toán hoặc nguyên nhân khác |

**13 biến giải thích:** 11 chỉ số tài chính thuộc 5 nhóm và 2 biến thị trường. Công thức chi tiết nằm trong [`src/features.py`](src/features.py).

| Nhóm | Biến |
|---|---|
| Thanh khoản | Khả năng thanh toán hiện hành, thanh toán nhanh |
| Đòn bẩy | Nợ / VCSH, Nợ / Tổng tài sản |
| Hiệu quả hoạt động | Vòng quay hàng tồn kho, vòng quay khoản phải thu |
| Sinh lời | Biên lợi nhuận gộp, ROA, ROE |
| Dòng tiền | CFO / Nợ phải trả, CFO / Doanh thu |
| Thị trường | Khối lượng giao dịch bình quân (log), độ biến động giá |

## Cấu trúc

```
├── src/
│   ├── fireant_api.py      # tải BCTC qua API FireAnt (token đọc từ .env)
│   ├── cafef_scraper.py    # cào BCTC từ CafeF (dự phòng)
│   ├── market_data.py      # tải giá/khối lượng bằng vnstock, tổng hợp theo năm
│   └── features.py         # tính 11 chỉ số tài chính từ file BCTC
├── notebooks/
│   ├── 01_data_collection.ipynb
│   ├── 02_data_processing.ipynb
│   └── 03_modeling.ipynb   # kiểm định, Logit, RF, XGBoost, đánh giá
├── data/
│   ├── sample_raw/         # 3 file BCTC mẫu (HPG, VNM, FPT)
│   ├── reference/          # danh sách DN hủy niêm yết và lý do
│   └── processed/          # bộ dữ liệu cuối cùng
└── reports/                # bảng kết quả, biểu đồ
```

## Chạy lại

```bash
pip install -r requirements.txt
cp .env.example .env          # điền FIREANT_TOKEN nếu muốn tải lại dữ liệu
jupyter notebook notebooks/03_modeling.ipynb   # chạy được ngay với dữ liệu có sẵn
```

## Phương pháp

1. **Tiền xử lý:** winsorize ở phân vị 1% và 99%, điền thiếu bằng trung vị, lấy log khối lượng giao dịch. Các ngưỡng chỉ được tính trên tập train.
2. **Đa cộng tuyến:** VIF của thanh toán hiện hành và thanh toán nhanh lớn hơn 20, nên loại thanh toán nhanh khỏi mô hình Logit. Các biến còn lại có VIF < 2,5.
3. **Logit:** hệ số chuẩn hóa, odds ratio, tác động biên trung bình (AME), sai số chuẩn cụm theo doanh nghiệp.
4. **Học máy:** xử lý mất cân bằng lớp bằng `class_weight` / `scale_pos_weight`. Kiểm định chéo GroupKFold 5-fold, sau đó đánh giá trên tập test độc lập bằng AUC, Gini, KS và ma trận nhầm lẫn.
5. Biến `kiem_toan` (ý kiến kiểm toán) là một tiêu chí trong định nghĩa nhóm hủy niêm yết nên không dùng làm biến giải thích.

## Hạn chế và hướng phát triển

- Nhãn gán ở cấp doanh nghiệp: mọi năm của doanh nghiệp bị hủy đều mang nhãn 1. Hướng cải thiện là chỉ gán nhãn 1–2 năm trước khi hủy, hoặc dùng survival analysis.
- Hệ số ROE dương là do các doanh nghiệp vừa lỗ vừa âm vốn chủ sở hữu (lỗ chia cho vốn âm ra ROE dương). Nên thay bằng biến giả "VCSH âm".
- Mẫu nhỏ, nên AUC dao động khoảng ±0,04 tùy cách chia.
