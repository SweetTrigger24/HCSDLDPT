# Kiến trúc hệ thống tìm kiếm tiếng nhạc cụ bộ dây

## Sơ đồ khối

```mermaid
flowchart LR
  A[1280 WAV và metadata] --> B[Kiểm định 7 đến 10 giây]
  B --> C[Mono 22050 Hz và khử DC]
  C --> D[STFT chung và 4 nhóm 55 chiều]
  D --> E[Fit Z score trên CSDL]
  E --> F[(MySQL và phiên bản chỉ mục)]
  Q[File truy vấn mới] --> P[Cùng tiền xử lý và trích đặc trưng]
  P --> N[Biến đổi bằng Z score đã lưu]
  F --> N
  F --> S[Snapshot vector trong RAM]
  N --> R[Khoảng cách nhóm và tổng trọng số]
  S --> R
  R --> T[Top 5 giảm dần similarity]
  R --> X[QueryTrace B1 đến B5]
  X --> U[Giao diện CSV PNG JSON ZIP]
  T --> U
```

Offline kiểm định rồi tính đủ vector trong RAM trước khi thay chỉ mục. Ghi metadata, raw, normalized, scaler, mô tả chiều và version trong **một giao dịch DML**. Nếu lỗi, rollback giữ chỉ mục cũ. Tạo schema là bước riêng trước giao dịch thay dữ liệu.

Online nạp snapshot ở isolation REPEATABLE READ, bảo đảm các bảng thuộc cùng một lần đọc. Fingerprint kiểm soát cấu hình trích xuất và phiên bản librosa. Khi index version thay đổi, cache snapshot/query chuẩn bị được tạo lại. QueryTrace là nguồn duy nhất cho bảng xếp hạng, phép tính B4 và file xuất.

## Các module và dữ liệu vào ra

| Module | Chức năng | Đầu vào | Đầu ra |
|---|---|---|---|
| config | Đọc YAML, env, đường dẫn và kiểm tra hợp đồng | config.yaml, .env | dict cấu hình, fingerprint |
| preprocess | Giải mã, mono, resample, DC, kiểm tra năng lượng/độ dài | Path hoặc bytes âm thanh | AudioData float32, SHA-256, thông số |
| features/timbre | MFCC thống kê thời gian | Phổ công suất | 26 số và ma trận 13×T |
| features/pitch | Chroma trung bình | Phổ công suất | 12 số và ma trận 12×T |
| features/spectral | Centroid, bandwidth, rolloff, contrast | Phổ biên độ | 13 số và đường cong/ma trận |
| features/energy | ZCR, RMS | Waveform | 4 số và hai đường cong |
| extract_all | Tính STFT chung, điều phối 4 nhóm | AudioData, cấu hình | Extraction, 55 số và dữ liệu hình |
| normalizer | Fit/transform Z-score | Ma trận corpus hoặc vector query | μ/σ và vector chuẩn hóa |
| database | Ghi giao dịch, đọc snapshot, log truy vấn | Metadata, vector, scaler, trace | CSDL 8 bảng, Snapshot |
| similarity | Khoảng cách, lọc self/source, cân thang, xếp hạng | Extraction, Snapshot, trọng số | PreparedQuery, QueryTrace |
| explain | Định nghĩa trace và nhận xét theo nhóm | Khoảng cách được dùng thực tế | Bảng chi tiết và câu nhận xét |
| viz/intermediate | Vẽ và xuất kết quả | Trace, Snapshot | PNG, CSV, JSON, WAV, ZIP |
| evaluation | Tính chỉ số và chia fold theo bản thu | Vector thô, nhãn, source_key | Metrics, kết quả từng query |
| app.py | Upload, nghe và giải thích | Bytes file, lựa chọn của người dùng | Top 5, 5 tab, nút tải |

## ERD

```mermaid
erDiagram
  AUDIO_CLIPS ||--|{ FEATURES : has
  FEATURES ||--|| FEATURES_NORM : standardizes
  AUDIO_CLIPS ||--|| ACOUSTIC_SUMMARY : describes
  INDEX_STATE ||..o{ QUERY_LOG : records_version
  AUDIO_CLIPS {
    bigint id PK
    varchar clip_id UK
    varchar filename UK
    varchar instrument
    varchar source_key
    char sha256 UK
    json meta_json
  }
  FEATURES {
    bigint clip_pk PK,FK
    varchar group_name PK
    smallint dim
    blob vector
  }
  FEATURES_NORM {
    bigint clip_pk PK,FK
    varchar group_name PK,FK
    smallint dim
    blob vector
  }
  ACOUSTIC_SUMMARY {
    bigint clip_pk PK,FK
    double centroid_mean
    double bandwidth_mean
    double rolloff_mean
    double zcr_mean
    double rms_mean
    double flatness_med
  }
  NORM_STATS {
    varchar group_name PK
    smallint dim_index PK
    double mean_val
    double std_val
  }
  FEATURE_META {
    varchar group_name PK
    smallint dim_index PK
    varchar feature_name
  }
  INDEX_STATE {
    tinyint id PK
    varchar version
    char fingerprint
    json info_json
  }
  QUERY_LOG {
    bigint id PK
    varchar index_version
    char query_sha256
    json settings_json
    json top5_json
    json d_total_json
  }
```

Liên hệ `index_state`–`query_log` trong sơ đồ là liên hệ logic theo version, không có FK: log cũ được giữ sau khi rebuild. norm_stats và feature_meta dùng khóa nhóm/chỉ số, không có FK trực tiếp đến từng clip. Âm thanh nằm trong filesystem, filename tương đối tính từ `data/audio`; BLOB chỉ chứa vector IEEE-754 little-endian float32. Các thông tin nghệ sĩ, nền tảng, source_id, mốc cắt và phong cách nằm trong meta_json.

Số hàng sau khi dựng 1.280 file: audio_clips 1.280; features 5.120; features_norm 5.120; acoustic_summary 1.280; norm_stats 55; feature_meta 55; index_state 1. query_log tăng theo truy vấn được thực hiện hoặc demo; đổi trang không ghi lại cùng truy vấn nếu cấu hình không đổi.
