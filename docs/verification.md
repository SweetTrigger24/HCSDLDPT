# Kiểm chứng bản bàn giao

Phần Recall và biểu đồ Precision–Recall đã được chạy trên cả MySQL và SQLite. CSV theo từng truy vấn khớp phép chia `hits5 / relevant_candidates`, các chỉ số xếp hạng khớp lần chạy trước và 46 kiểm thử đạt, gồm kiểm tra trang Đánh giá. Xem `outputs/recall_tests.xml` và `outputs/eval/precision_recall_at_k.csv`.

Cập nhật 30/11/2026: WAV trong mỗi thư mục nhạc cụ được đánh số liên tục 001–160. Bộ đầu giữ 001–080, bộ bổ sung nối từ 081–160, ví dụ `data/audio/violin/violin_081.wav`. Cả tên file và mã clip đã đổi tương ứng. Metadata, MySQL, SQLite và các CSV đánh giá đã đồng bộ; hash WAV, vector và thứ tự ứng viên khớp trước/sau. Kiểm định đường dẫn, 46 kiểm thử và trình duyệt được chạy lại. Bảng B5 và Top 10 CSV ẩn `comment`, `source_key`, `group_type`; dòng khoảng cách/kỹ thuật dưới kết quả đã được bỏ. Chi tiết: `outputs/sequential_names/migration.json`.


Corpus đang hoạt động được gộp v1 và v2 ngày 28/11/2026: 1.280 WAV, 8 nhạc cụ × 160 file, 408 mã nguồn bản thu. Môi trường thực thi nằm trong `outputs/environment.json`. Các kết quả dưới đây dùng chỉ mục `d26f1d16069844af9374fa8a45782085`.

| Hạng mục | Kết quả và bằng chứng |
|---|---|
| Copy dữ liệu | 640 WAV v1 và 639 WAV v2 khớp hash gốc; một WAV được cắt lại; bản harp bị thay và ba WAV OOD được đối chiếu riêng trong `outputs/copy_verification.json` |
| Thay đoạn gần trùng | `harp_153` dùng đoạn 42–51s của bản thu `fV3SiOEiHRQ`; file cũ ở `data/excluded`, ngoài chỉ mục |
| Truy nguyên | Metadata thêm `dataset_origin`, `original_clip_id`, `replacement_reason`; bản metadata và manifest gốc ở `data/provenance` |
| Kiểm định WAV | `outputs/dataset_audit.json`: WAV PCM16 mono 22.050 Hz, 7,5–9,5 giây, đủ 160 file mỗi lớp |
| MySQL | 1.280 clip, 5.120 vector thô, 5.120 vector chuẩn hóa, 55 tham số Z-score và 55 tên chiều |
| SQLite | Dựng lại từ 1.280 WAV; metadata, raw/normalized khớp hoàn toàn MySQL theo `outputs/backend_parity.json` |
| Kiểm thử tự động | `outputs/review_tests.xml`: 46 ca đạt; có query/export từ cả v1 và v2, WAV float biên độ lớn, giao dịch SQLite và Streamlit AppTest |
| Đối chiếu WAV và CSDL | `outputs/deep_review.json`: trích lại 1.280 WAV, sai lệch vector tối đa bằng 0; kiểm tra schema, metadata, scaler, acoustic_summary và query log đạt |
| Kiểm tra gần trùng | `outputs/merge_v2/final_duplicate_check.json`: không trùng hash tín hiệu, không có cặp cosine vector vượt 0,995; cặp harp đã thay được kiểm tra lại dạng sóng |
| Query đoạn thay | `outputs/merge_v2/replacement_query.json`: đủ Top 5 sau khi loại toàn bộ ứng viên cùng nguồn |
| Trình duyệt | `outputs/review_ui/browser_review.json`: upload WAV v2 và FLAC/OGG/MP3; sáu player/query hoạt động; ZIP đủ 26 file và CRC hợp lệ; query OOD và phục hồi trọng số không hợp lệ đạt |
| SQL backup | `outputs/backup_verification.json`: nạp INSERT vào bảng tạm MySQL, đối chiếu 10.240 BLOB và JSON metadata; không ghi đè bảng thường trực |
| Thực nghiệm | `outputs/eval`: 1.280 query/giao thức, 5 fold tách nguồn, 12 cấu hình ablation, 320 biến thể; SQLite có đánh giá corpus/source folds riêng |
| Demo và báo cáo | Tạo lại bốn demo, báo cáo triển khai và sơ đồ với corpus mới |

Strict source folds đạt Top 1 73.44% và P@5 66.89%. Mỗi fold chỉ fit scaler trên train. Trọng số mặc định giữ ở 0,50 / 0,05 / 0,35 / 0,10. MySQL và SQLite dùng phiên bản chỉ mục riêng, mỗi bộ kết quả đánh giá gắn đúng phiên bản tương ứng.

Manifest gộp tại `outputs/merge_v2/merge_manifest.json` ghi nguồn tải, hash, mốc cắt, xử lý biên và kiểm tra đoạn thay. Bản sao cấu hình, metadata, SQL và kết quả trước gộp ở `outputs/history/v1_before_merge_v2`; thư mục lịch sử và thư mục tạm không đóng vào ZIP bàn giao. Đặc trưng/scaler v2 gốc trong `data/provenance/v2` chỉ dùng đối chiếu; chỉ mục hoạt động được trích lại từ WAV.

Hai cặp cello v1 vẫn có mốc cắt chồng lấn 3,41s và 5,32s, được ghi trong audit. Đánh giá theo `source_key` giữ chung các đoạn liên quan trong một fold. Hash và cosine không chứng minh mọi clip là độc tấu hoặc mọi mã video là một bản biểu diễn độc lập; kiểm tra nội dung vẫn cần nghe và đối chiếu nguồn.

Kết quả trong `outputs/dataset_comparison` và các bảng số trong `docs/doi_chieu_slide_giang_vien.md` ghi lại lần phân tích các corpus gốc trước khi gộp/thay harp. Số liệu demo hiện hành nằm trong `outputs/eval`, `outputs/sqlite/eval` và `docs/bao_cao_trien_khai.md`. SQL backup là ảnh chụp tại thời điểm xuất; query log có thể tăng khi sử dụng giao diện.
