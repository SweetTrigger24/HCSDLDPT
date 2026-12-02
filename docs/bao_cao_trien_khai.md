# Xây dựng hệ cơ sở dữ liệu lưu trữ và tìm kiếm tiếng nhạc cụ bộ dây

Bản mô tả triển khai cho bài tập lớn Hệ cơ sở dữ liệu đa phương tiện. Hệ thống lưu metadata và đặc trưng âm thanh trong MySQL, nhận một file truy vấn và trả về năm file gần nhất theo nội dung. Các bảng kết quả dưới đây được sinh từ chỉ mục và thực nghiệm đã chạy, không sao chép số liệu từ báo cáo tham khảo.

Phiên bản chỉ mục: `d26f1d16069844af9374fa8a45782085`. Cấu hình trích xuất: `cbar-55-v1`, librosa 1.0.1. Xem `outputs/environment.json` để kiểm tra môi trường và `outputs/eval/metrics.json` để lấy số chưa làm tròn.

## 1 Bộ dữ liệu âm thanh

Bộ dữ liệu gồm 1280 WAV thuộc 8 nhạc cụ; số file mỗi lớp: 160. Tập nguồn có 408 mã bản thu. Mỗi WAV là PCM 16 bit, mono, 22.050 Hz; thời lượng thực tế khoảng 7.50–9.50 giây. Pipeline kiểm định chấp nhận 7–10 giây theo yêu cầu cập nhật. Tổng dung lượng WAV là 479,908,408 byte, tương đương 457.68 MiB.

Nguồn thực tế theo metadata là YouTube và Internet Archive. Những nguồn RWC/Philharmonia/Freesound/URMP trong báo cáo sơ bộ là kế hoạch, không được coi là nguồn đã sử dụng trong bộ dữ liệu này. Thông tin bản thu, nghệ sĩ, kỹ thuật, thể loại và mốc cắt lưu trong metadata.csv và CSDL.


Corpus gộp v1 và v2, mỗi bộ 640 file. WAV của hai bộ nằm chung trong 8 thư mục nhạc cụ thuộc data/audio; file và mã clip được đánh số liên tục 001–160 cho từng nhạc cụ. Bộ đầu dùng 001–080, bộ bổ sung dùng 081–160, ví dụ violin/violin_081.wav. Nguồn gốc vẫn lưu trong dataset_origin và original_clip_id. Riêng harp_153 được cắt lại từ bản thu gốc tại 42.00–51.00s để thay đoạn gần trùng harp_152. File bị thay nằm trong data/excluded, ngoài chỉ mục. Metadata gốc, đặc trưng tham khảo và script v2 ở data/provenance/v2; đặc trưng/scaler hoạt động được tính lại từ toàn bộ WAV gộp. Chi tiết ở outputs/merge_v2/merge_manifest.json và outputs/sequential_names/migration.json.

| Nhạc cụ | File | Bản thu | Kỹ thuật ghi nhận |
|---|---|---|---|
| cello | 160 | 48 | arco |
| classical_guitar | 160 | 50 | plucked_nylon |
| double_bass | 160 | 59 | arco, pizzicato |
| harp | 160 | 48 | plucked_latin_harp, plucked_lever_harp, plucked_pedal_harp |
| mandolin | 160 | 52 | plucked_mandolin |
| steel_string_acoustic_guitar | 160 | 50 | fingerstyle_steel, flatpicking_steel |
| viola | 160 | 51 | arco |
| violin | 160 | 50 | arco |

Các âm thanh đều xuất phát từ dao động dây, thường có tần số cơ bản và họa âm. Khác biệt về vật liệu dây, hộp cộng hưởng, âm vực và cách kích thích tạo ra khác biệt ở hình dạng phổ và đường bao biên độ. Kéo vĩ thường duy trì năng lượng; gảy dây thường có attack rồi decay. Double Bass cần xét kỹ thuật arco/pizzicato thay vì gán cùng một cơ chế cho mọi clip.

Bảng sau là trung bình các đặc trưng thực đo theo lớp; mô tả xu hướng của tập hiện tại, không phải hằng số vật lý của từng nhạc cụ.

| Nhạc cụ | Centroid Hz | Bandwidth Hz | Rolloff Hz | ZCR | RMS |
|---|---|---|---|---|---|
| cello | 1169.1 | 1426.4 | 2138.9 | 0.0536 | 0.0755 |
| classical_guitar | 793.2 | 1113.9 | 1304.6 | 0.0405 | 0.0889 |
| double_bass | 829.5 | 1324.1 | 1393.1 | 0.0314 | 0.0987 |
| harp | 737.2 | 1052.7 | 1100.1 | 0.0401 | 0.0845 |
| mandolin | 1578.7 | 1756.3 | 2938.4 | 0.0799 | 0.0694 |
| steel_string_acoustic_guitar | 1171.6 | 1685.2 | 2299.0 | 0.0459 | 0.1195 |
| viola | 1515.9 | 1538.6 | 2728.6 | 0.0780 | 0.0682 |
| violin | 1989.2 | 1816.4 | 3639.7 | 0.1110 | 0.0712 |

Kiểm định tự động kiểm tra header, độ dài, năng lượng, hữu hạn, trùng byte, hash tín hiệu và khớp metadata. Kiểm tra này không chứng minh toàn bộ file chỉ có một nhạc cụ: cần nghe đối chiếu và kiểm tra nguồn. Các cảnh báo chồng thời gian theo metadata: Đoạn chồng lấn 3.41s: cello_005 và cello_006; Đoạn chồng lấn 5.32s: cello_008 và cello_009. Các đoạn cello này được giữ nguyên; đánh giá theo nguồn kiểm soát ảnh hưởng của các clip liên quan.

## 2 Các bộ thuộc tính và giá trị thông tin

Cửa sổ Hann, n_fft=2048, hop_length=512; mỗi khung dài khoảng 92,9 ms, bước nhảy 23,2 ms. STFT dùng center=True và zero padding. Tính một STFT cho mọi đặc trưng miền tần số; RMS/ZCR tính trực tiếp từ waveform. Vector đầu ra là float32 hữu hạn, kích thước cố định.

| Nhóm | Thành phần theo thứ tự | Chiều | Thông tin chính |
|---|---|---|---|
| timbre | MFCC c0–c12 mean, rồi std | 26 | Bao phổ và mức biến thiên âm sắc |
| pitch | Chroma C..B mean | 12 | Lớp cao độ và cấu trúc hòa âm |
| spectral | Centroid/Bandwidth/Rolloff mean+std, rồi Contrast mean 7 dải | 13 | Độ sáng, độ trải rộng và cấu trúc đỉnh/thung lũng |
| energy | ZCR mean/std, RMS mean/std | 4 | Đổi dấu, mức tín hiệu và biến thiên năng lượng |

MFCC: phổ công suất → 128 Mel filters → log power → DCT lấy c0..c12 → mean/std theo thời gian. MFCC mô tả âm sắc nhưng còn ảnh hưởng bởi điều kiện ghi; không phải biểu diễn chỉ phụ thuộc nhạc cụ. Chroma dùng phổ công suất, 12 lớp cao độ và tuning ước lượng từ mỗi clip; trọng số thấp vì hai nhạc cụ có thể chơi cùng giai điệu.

Centroid = ΣfS/ΣS. Bandwidth = [Σp(f−centroid)²]^(1/2), với p=S/ΣS. Rolloff là tần số đầu tiên nơi tổng tích lũy S đạt 85% tổng S; S là phổ biên độ. Spectral Contrast chia 7 dải, lấy chênh lệch log peak/valley với quantile=0,02. Đặc trưng này bổ trợ phân biệt các phổ có hình dạng bao gần nhau.

ZCR là tỷ lệ đổi dấu trên mỗi khung. RMS = sqrt(mean(x²)). Mean/std dùng độ lệch chuẩn tổng thể ddof=0. RMS mean còn nhạy với mức ghi âm; ZCR/rolloff/contrast có thể nhạy nhiễu. Bốn nhóm giúp tìm cả nét giống nhau và khác nhau giữa các âm thanh, nhưng giá trị nhận diện thực tế phải kiểm tra bằng ablation.

Mỗi chiều được chuẩn hóa z=(x−μ)/σ; μ/σ chỉ fit từ tập tham chiếu. Query dùng lại chính tham số đã lưu; không fit lại trên từng file mới. Chiều hằng σ≤1e−12 được ánh xạ về 0. Không clip z về [0,1]. Khi đánh giá source folds, μ/σ được fit lại chỉ trên train của từng fold.

## 3 Trích xuất và quản trị trong CSDL

Cấu trúc module và sơ đồ ERD đầy đủ nằm trong [architecture.md](architecture.md). MySQL database riêng là cbar_strings_csdldpt, dùng InnoDB/utf8mb4. Có 7 bảng nghiệp vụ và một bảng vận hành index_state.

| Bảng | Vai trò | Số hàng hiện tại |
|---|---|---|
| audio_clips | Danh mục, nhãn, nguồn, hash và metadata | 1280 |
| features | 4 vector thô mỗi clip | 5120 |
| features_norm | 4 vector Z-score mỗi clip | 5120 |
| acoustic_summary | Mô tả âm học hỗ trợ thống kê | 1280 |
| norm_stats | Mean/std theo nhóm và chiều | 55 |
| feature_meta | Tên/thứ tự 55 chiều | 55 |
| index_state | Phiên bản, cấu hình, hash dữ liệu | 1 |
| query_log | Cấu hình và kết quả truy vấn | 74 |

BLOB dùng float32 little-endian; schema kiểm tra độ dài bằng dim×4. Khóa ngoại bảo đảm features_norm tham chiếu đúng vector thô. Âm thanh WAV lưu trong data/audio; CSDL lưu filename tương đối để có thể chuyển toàn project sang máy khác. meta_json giữ nguồn, nghệ sĩ, phong cách và mốc cắt; source_key là nền tảng::source_id để loại cùng bản thu.

Offline: kiểm định WAV/metadata → giải mã mono 22.050 Hz và khử DC → trích 4 vector → fit Z-score → ghi toàn chỉ mục trong một giao dịch. Một lỗi ghi làm rollback chỉ mục thay thế. Snapshot online được đọc ở REPEATABLE READ, mang version và fingerprint để tránh ghép vector khác phiên bản.

## 4 Hệ thống tìm kiếm tương đồng

### 4.1 Quy trình và sơ đồ khối

![Sơ đồ khối](../outputs/diagrams/architecture.png)

Đầu vào là file âm thanh mới, không cần có nhãn. Bộ giải mã kiểm tra kích thước/thời lượng, chuẩn hóa cùng pipeline offline, trích 55 số và Z-score bằng scaler của chỉ mục. NumPy tính khoảng cách với toàn bộ ứng viên trong RAM. Có thể loại tín hiệu tự khớp bằng SHA-256 hoặc loại toàn bộ clip cùng source_key nếu nguồn query đã biết.

Mặc định Manhattan: D_g_raw=Σ|z_q−z_i|; D_g=D_g_raw/n_g. Trọng số lần lượt timbre=0,50, pitch=0,05, spectral=0,35, energy=0,10. D_total=Σw_gD_g và similarity=1/(1+D_total). Sắp D_total tăng dần, ổn định theo thứ tự ID khi đồng điểm; trả Top 5 và lưu thêm Top 10 để kiểm tra. L2 là tùy chọn, chia √n_g. Với cosine, khoảng cách là 1−cos và divisor theo chiều bằng 1.

PreparedQuery cache vector và các khoảng cách nhóm; thay trọng số chỉ cộng lại và xếp hạng. QueryTrace giữ khoảng cách cả corpus cùng cờ eligible; các mục B1–B5, CLI và export dùng chung số liệu này. Similarity là điểm xếp hạng, không phải xác suất xác định đúng nhạc cụ.

### 4.2 Minh họa số liệu trung gian

Query violin_001.wav là một clip trong bộ dữ liệu; phép demo loại toàn bộ clip cùng bản thu nguồn khỏi tập ứng viên. Đây không phải tuyên bố đã thu một file độc lập ngoài toàn bộ dữ liệu. Trace thực tế ở `outputs/queries/20261130_080220_579e404d/12_trace.json`.

| Nhóm | Chiều | x query | μ CSDL | σ CSDL | z query |
|---|---|---|---|---|---|
| timbre | 0 | -341.614990 | -279.838324 | 75.147679 | -0.822070 |
| pitch | 0 | 0.165816 | 0.228544 | 0.127660 | -0.491375 |
| spectral | 0 | 1949.700439 | 1223.041254 | 523.970931 | 1.386831 |
| energy | 0 | 0.119881 | 0.060031 | 0.031677 | 1.889402 |

Bảng chi tiết khoảng cách với ứng viên đứng đầu:

| Nhóm | D raw | Divisor | D scaled | Weight | Contribution |
|---|---|---|---|---|---|
| timbre | 16.229111 | 26.00 | 0.624197 | 0.50 | 0.312098 |
| pitch | 6.625769 | 12.00 | 0.552147 | 0.05 | 0.027607 |
| spectral | 3.922289 | 13.00 | 0.301715 | 0.35 | 0.105600 |
| energy | 2.978782 | 4.00 | 0.744696 | 0.10 | 0.074470 |

Tổng đóng góp D_total=0.519775; similarity=1/(1+0.519775)=0.657992. Các giá trị trong bảng được làm tròn; JSON lưu số dùng tính toán.

| Hạng | Clip | Nhạc cụ | D total | Similarity |
|---|---|---|---|---|
| 1 | violin_009 | violin | 0.519775 | 0.657992 |
| 2 | violin_014 | violin | 0.617929 | 0.618074 |
| 3 | violin_021 | violin | 0.619503 | 0.617473 |
| 4 | violin_022 | violin | 0.629756 | 0.613589 |
| 5 | violin_011 | violin | 0.649116 | 0.606386 |

Ba query OOD nằm ngoài chỉ mục: Banjo, Erhu và Ukulele. Tập ứng viên chỉ chứa 8 loại đã biết, nên kết quả là hàng xóm âm học chứ không phải nhãn nhận diện lớp mới.

| Query ngoài CSDL | Top 5 thực tế |
|---|---|
| ood_banjo.wav | classical_guitar_117, classical_guitar_037, classical_guitar_008, classical_guitar_038, classical_guitar_022 |
| ood_erhu.wav | viola_024, violin_091, mandolin_104, mandolin_103, mandolin_105 |
| ood_ukulele.wav | steel_string_acoustic_guitar_104, steel_string_acoustic_guitar_103, viola_103, viola_102, steel_string_acoustic_guitar_105 |

### 4.3 Đánh giá kết quả

Kết quả được tính là đúng nếu cùng nhãn nhạc cụ với truy vấn. Top 1 đo lớp của kết quả đầu. Precision@5 chia số kết quả đúng cho 5. Recall@5 chia cùng số đó cho tổng số ứng viên đúng và hợp lệ. Với 5 fold tách nguồn, mẫu số Recall chỉ đếm các file trong tập tra cứu của fold tương ứng. AP@5=Σ precision@r×relevance(r)/min(5,R), với R là số ứng viên đúng và hợp lệ. MRR@10 là nghịch đảo hạng của kết quả đúng đầu tiên trong 10 kết quả, bằng 0 nếu không tìm thấy.

| Giao thức | Top 1 | P@5 | Recall@5 | mAP@5 | MRR@10 |
|---|---|---|---|---|---|
| loo | 91.25% | 77.05% | 2.42% | 73.15% | 94.37% |
| exclude_same_recording | 72.89% | 67.44% | 2.15% | 60.95% | 81.21% |
| strict_source_folds | 73.44% | 66.89% | 2.61% | 60.56% | 81.38% |

LOO loại một clip nhưng vẫn cho phép các đoạn khác cùng bản thu; scaler toàn CSDL có chứa thống kê của clip query nên đây là chẩn đoán truy hồi mang tính transductive. exclude_same_recording loại ứng viên cùng nguồn nhưng scaler vẫn toàn corpus, dùng để đối chiếu số liệu báo cáo cũ. Strict source folds tách 5 fold theo bản thu, fit scaler chỉ trên train, query trên test và tìm trong train. Mỗi file xuất hiện đúng một lần ở vai trò test. Trọng số được lấy từ báo cáo đã khảo sát cùng dữ liệu, nên vẫn chưa phải một benchmark ngoài hoàn toàn độc lập.

| Nhạc cụ | Strict Top 1 | Strict P@5 | Strict Recall@5 |
|---|---|---|---|
| cello | 82.50% | 73.00% | 2.85% |
| classical_guitar | 75.62% | 67.88% | 2.65% |
| double_bass | 78.12% | 73.25% | 2.86% |
| harp | 65.62% | 56.25% | 2.20% |
| mandolin | 57.50% | 55.00% | 2.15% |
| steel_string_acoustic_guitar | 76.25% | 71.88% | 2.81% |
| viola | 72.50% | 66.88% | 2.61% |
| violin | 79.38% | 71.00% | 2.77% |

Mỗi điểm dưới đây là trung bình Precision và Recall trên các truy vấn của 5 fold tách nguồn. K là số kết quả đầu được tính trong phép đánh giá.

| K | Precision@K | Recall@K |
|---|---|---|
| 1 | 73.44% | 0.57% |
| 5 | 66.89% | 2.61% |
| 10 | 63.64% | 4.97% |
| 20 | 58.95% | 9.21% |
| 50 | 50.84% | 19.86% |
| 100 | 42.90% | 33.52% |
| 160 | 36.56% | 45.71% |

![Precision–Recall theo K](../outputs/eval/precision_recall_curve.png)

Nghiên cứu ablation dùng cùng hai giao thức corpus, chuẩn hóa trọng số còn lại về tổng 1 khi bỏ nhóm. Bảng đầy đủ ở outputs/eval/ablation.csv. MFCC là nhóm đơn lẻ mạnh; Chroma hoặc năng lượng dùng riêng yếu hơn. Bỏ energy có thể tăng kết quả trong dữ liệu này, cho thấy RMS/ZCR cũng mang nhiễu do điều kiện thu. Đây là gợi ý nghiên cứu, chưa đủ để đổi trọng số theo chính tập đánh giá.

![Ablation](../outputs/eval/ablation.png)

![Nhầm lẫn theo nguồn](../outputs/eval/confusion_strict_sources.png)

Chọn ngẫu nhiên 10 clip mỗi nhạc cụ với seed=42; mỗi clip sinh gain ±3dB, crop giữa 90% và nhiễu trắng SNR 25dB, tổng 320 query. Giữ file gốc trong chỉ mục để đo khả năng tìm lại.

| Biến đổi | Source Top 1 | Source Top 5 | Class P@5 |
|---|---|---|---|
| crop_middle_90pct | 100.00% | 100.00% | 81.75% |
| gain_minus_3db | 100.00% | 100.00% | 81.00% |
| gain_plus_3db | 100.00% | 100.00% | 83.00% |
| white_noise_25db | 21.25% | 30.00% | 36.75% |

Gain và crop giữ nhiều thông tin của file gốc; nhiễu trắng làm giảm mạnh khả năng tìm lại. Không trình bày kết quả perturbation như độ chính xác nhận diện bản thu chưa thấy.

| Công đoạn | Mean ms | P50 ms | P95 ms |
|---|---|---|---|
| extract | 41.980 | 41.001 | 52.253 |
| rank_numpy | 0.352 | 0.339 | 0.489 |

Các số trên đo trích đặc trưng và lõi NumPy trên 320 biến thể sau khi khởi động; không bao gồm upload, giải mã, tải DB, Pandas QueryTrace, render hình hoặc ghi ZIP. Bước build ban đầu có chi phí JIT/cache cao hơn. Payload 2 bảng vector chỉ 563200 byte; kích thước toàn CSDL còn có metadata, chỉ mục và log.

## 5 Demo và giới hạn

Chạy start.ps1, chọn file có sẵn hoặc upload file mới, nghe query và Top 5, mở B1–B5 rồi tải ZIP. CLI có scripts.query_cli và scripts.demo_query. Xem [demo.md](demo.md) cho kịch bản chi tiết và [README](../README.md) cho lệnh cài đặt, dựng lại, đánh giá và kiểm thử.

Giới hạn: đặc trưng thống kê toàn đoạn làm mất thứ tự diễn tiến; phụ thuộc âm vực, giai điệu, nghệ sĩ và điều kiện thu; nhạy nhiễu; chưa có bộ phân loại OOD; số nguồn còn hạn chế theo từng lớp; tính đơn nhạc cụ và giấy phép bản thu cần kiểm tra riêng. Các đoạn cùng nguồn và chồng lấn phải được khai báo trong đánh giá.

Hướng phát triển có thể thử onset strength, contrast std, đại lượng năng lượng bất biến gain, khử nhiễu, embedding âm thanh và chỉ mục ANN. Cần thiết kế validation theo bản thu và một tập test ngoài trước khi chọn cấu hình. Không gán kết quả nghiên cứu 66 chiều hoặc mô hình khác cho baseline 55 chiều hiện tại.

## Tài liệu kỹ thuật

- Báo cáo sơ bộ và báo cáo hoàn chỉnh do người học cung cấp: docs/references. Thiết kế tham khảo CBIR ảnh: xem reference_review.md.
- [librosa spectral bandwidth](https://librosa.org/doc/0.11.0/generated/librosa.feature.spectral_bandwidth.html): định nghĩa phổ chuẩn hóa và norm=True. API thực thi được đối chiếu thêm bằng kiểm thử trực tiếp với phiên bản đã cài.
- [librosa chroma STFT](https://librosa.org/doc/0.11.0/generated/librosa.feature.chroma_stft.html): đầu vào phổ công suất và 12 lớp cao độ.
- [MySQL Connector transaction](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlconnection-start-transaction.html): giao dịch và consistent snapshot.
- [Streamlit caching](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data): cache kết quả và nạp lại theo tham số.
