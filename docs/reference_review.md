# Đối chiếu tài liệu với bản triển khai

Ba nguồn được dùng: báo cáo sơ bộ Word, báo cáo hoàn chỉnh Markdown và project `D:\Download\cbir_faces\cbir_faces`. Nội dung trong các tài liệu tham khảo là dữ liệu thiết kế để đánh giá; các hướng dẫn cho agent của project ảnh không điều khiển việc triển khai project âm thanh này.

## Báo cáo sơ bộ

Báo cáo Word xác định đúng 8 nhạc cụ, mục tiêu 640 file, WAV mono 22.050 Hz 16 bit, MFCC/Chroma/phổ/ZCR/RMS/Contrast và tổng 55 chiều. Các đặc trưng và lập luận về âm sắc được giữ.

Phần nguồn dữ liệu trong Word là kế hoạch RWC, Philharmonia, Freesound và URMP. Metadata của bộ được cung cấp lại ghi YouTube và Internet Archive; vì vậy bản triển khai không tuyên bố đã thu thập từ bốn nguồn kế hoạch đó. Thời lượng 5–7 giây trong Word được thay bằng giới hạn **7–10 giây** theo yêu cầu mới; các WAV đang có dài xấp xỉ 7,5–9,5 giây.

## Project ảnh của bạn cùng lớp

Đã xem cấu trúc, README, schema, các module database/normalizer/similarity/explain, giao diện và tài liệu kiến trúc, pipeline, đánh giá. Các thiết kế có thể chuyển sang bài toán âm thanh:

| Thiết kế từ CBIR | Cách áp dụng trong project này |
|---|---|
| Tách offline và online | Offline dựng vector MySQL; online chỉ trích query và so với snapshot RAM |
| Một pipeline tiền xử lý và trích xuất | Cả query và database cùng gọi load_audio/extract_all |
| Bốn nhóm đặc trưng và trọng số | Thay bằng timbre/pitch/spectral/energy, có cân thang theo số chiều |
| BLOB float32, chuẩn hóa lưu CSDL | BLOB little-endian, kiểm tra chiều và độ dài; Z-score lưu 55 μ/σ |
| QueryTrace và bảng B4 | Một trace chứa khoảng cách mọi ứng viên, phép cộng và Top 5/10 |
| Cache PreparedQuery | Đổi trọng số không cần giải mã hoặc trích lại đặc trưng |
| Giao diện 5 bước và export ZIP | Hiển thị waveform, MFCC, chroma, phổ, RMS/ZCR, Z-score, xếp hạng |
| Biến đổi truy vấn và ablation | Gain, crop, nhiễu; từng nhóm, bỏ từng nhóm, L1/L2 và trọng số đều |

Không chuyển MediaPipe, landmark, histogram màu, LBP, HOG hoặc Gabor sang âm thanh. Không dùng Min-Max có clip như bài ảnh: đặc trưng âm thanh dùng Z-score và giữ giá trị ngoài dải corpus để không che mất khác biệt của query mới. Mã nguồn mới được tổ chức theo vấn đề âm thanh, không copy nguyên phần xử lý ảnh.

## Báo cáo hoàn chỉnh

Áp dụng bộ 55 chiều, trọng số **0,50 / 0,05 / 0,35 / 0,10**, Manhattan chia số chiều, Euclid chia căn số chiều, similarity `1/(1+D)`, nguồn bản thu và kỹ thuật chơi, 5 bước B1–B5 và thử nghiệm OOD.

Những điểm được sửa hoặc ghi rõ:

1. Tái trích xuất toàn bộ từ WAV; không nhập `features_55d.csv` làm chỉ mục chính. CSV cũ giữ ở `docs/references` để đối chiếu.
2. Hai cặp `cello_005/cello_006` và `cello_008/cello_009` có mốc cắt chồng lấn lần lượt 3,41 và 5,32 giây. Không giữ tuyên bố toàn bộ clip không chồng lấn.
3. Cosine của vector không chứng minh không trùng âm thanh hoặc nội dung độc tấu. Kiểm tra trùng byte và hash tín hiệu được thực hiện riêng; nghe kiểm tra nguồn vẫn cần thiết.
4. LOO và loại cùng nguồn với scaler toàn corpus là chẩn đoán truy hồi. Bổ sung 5 fold tách bản thu, fit scaler chỉ trên train. Không trình bày đánh giá toàn corpus như một tập test hoàn toàn độc lập.
5. Có **7 bảng nghiệp vụ và 1 bảng vận hành index_state**. Bảng thêm lưu phiên bản, fingerprint cấu hình và hash dữ liệu để cache được nạp lại đúng lúc. Không tuyên bố schema chỉ có 7 bảng.
6. Metadata đầy đủ của clip được giữ trong `meta_json`; nhãn, source_key, kỹ thuật, thời lượng và hash có cột riêng để lọc và kiểm chứng. feature_meta lưu một dòng trên mỗi chiều, tổng 55 dòng.
7. MFCC thực tế là c0–c12 theo librosa, không bỏ c0. Cách đánh số mfcc_1..13 trong CSV cũ chỉ là tên cột.
8. Chroma dùng phổ công suất. Bandwidth dùng phổ đã chuẩn hóa tổng bằng 1. Rolloff 85% ở đây tích lũy phổ biên độ, không gọi nhầm là 85% năng lượng bình phương.
9. 240.240.856 byte âm thanh tương đương khoảng 229,11 **MiB**, không phải 229,11 MB thập phân. Payload vector raw + normalized là 281.600 byte; đó không phải kích thước toàn database.
10. Tất cả số trong `outputs/eval` được chạy mới; không ép source code tạo đúng các số cũ. DC removal, phiên bản thư viện, phép chia nhóm và cách lấy mẫu biến đổi có thể thay đổi kết quả.

Database triển khai là `cbar_strings_csdldpt` để tách khỏi một schema `cbar_strings` khác quan sát thấy trên máy. Không sửa project ảnh hoặc database của project ảnh.

## Những cải tiến để lại cho nghiên cứu tiếp

Onset strength, độ lệch chuẩn contrast, chuẩn hóa RMS/LUFS và khử nhiễu là hướng cải tiến hợp lý, nhưng làm thay đổi biểu diễn 55 chiều hoặc tính bất biến của tín hiệu. Bản này giữ 55 chiều để bảo đảm khớp phạm vi báo cáo; không gán các kết quả thử nghiệm đặc trưng mở rộng cho hệ thống hiện tại. Trọng số cũng được giữ để đối chiếu dù cấu hình bỏ energy có thể tốt hơn trong một số phép đo; muốn đổi cấu hình cần tuning với tập validation theo nguồn tách riêng.
