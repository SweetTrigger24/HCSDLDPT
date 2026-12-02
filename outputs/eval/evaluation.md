# Kết quả thực nghiệm sinh từ mã nguồn

Index `d26f1d16069844af9374fa8a45782085`. 1280 file; số liệu tính lại từ WAV, không nhập từ báo cáo có sẵn.

| Giao thức | Top 1 | P@5 | Recall@5 | mAP@5 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| loo | 91.25% | 77.05% | 2.42% | 73.15% | 94.37% |
| exclude_same_recording | 72.89% | 67.44% | 2.15% | 60.95% | 81.21% |
| strict_source_folds | 73.44% | 66.89% | 2.61% | 60.56% | 81.38% |

LOO và exclude_same_recording dùng scaler toàn CSDL để đối chiếu báo cáo. Strict source folds dùng scaler chỉ fit trên tập train từng fold và phù hợp hơn để mô tả khả năng tổng quát hóa. Trọng số lấy từ báo cáo đã xem dữ liệu, vì vậy strict folds vẫn chưa phải tập kiểm thử ngoài hoàn toàn độc lập.

AP@5 = tổng precision tại hạng relevant / min(5, số mẫu relevant hợp lệ). MRR@10 bằng 0 nếu không có relevant trong 10 kết quả đầu. P@5 đo cùng nhãn nhạc cụ, không phải thước đo cảm nhận âm nhạc tuyệt đối.

Recall@K là số kết quả cùng nhạc cụ trong K hạng đầu chia cho tổng số ứng viên cùng nhạc cụ hợp lệ của truy vấn. Precision@K là tỷ lệ đúng trong số kết quả đã lấy. Mỗi điểm là trung bình trên các truy vấn. Với 5 fold, mẫu số Recall chỉ đếm trong tập tra cứu của fold tương ứng. Truy vấn có 0 ứng viên đúng được quy ước Recall bằng 0.

| K | Precision@K | Recall@K |
|---:|---:|---:|
| 1 | 73.44% | 0.57% |
| 5 | 66.89% | 2.61% |
| 10 | 63.64% | 4.97% |
| 20 | 58.95% | 9.21% |
| 50 | 50.84% | 19.86% |
| 100 | 42.90% | 33.52% |
| 160 | 36.56% | 45.71% |

![Precision–Recall theo K](precision_recall_curve.png)

Các ca nhầm lẫn cần nghe đối chiếu; tương quan MFCC/phổ không đủ chứng minh nguyên nhân vật lý hay nội dung độc tấu của toàn bộ mẫu. OOD chỉ minh họa tìm hàng xóm âm học, không xác định nhãn nhạc cụ chưa học.

Xem metrics.json, precision_recall_at_k.csv và các CSV theo từng query để kiểm chứng. Robustness giữ file gốc trong chỉ mục, đo khả năng tìm lại sau biến đổi. Thời gian tùy CPU, cache và tải hệ thống.

| Biến đổi | Tìm lại gốc Top 1 | Tìm lại gốc Top 5 | Class P@5 |
|---|---:|---:|---:|
| crop_middle_90pct | 100.00% | 100.00% | 81.75% |
| gain_minus_3db | 100.00% | 100.00% | 81.00% |
| gain_plus_3db | 100.00% | 100.00% | 83.00% |
| white_noise_25db | 21.25% | 30.00% | 36.75% |
