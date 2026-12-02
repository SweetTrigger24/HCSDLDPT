# Bản đồ toàn bộ dự án String Atlas

Tài liệu này ánh xạ yêu cầu bài tập lớn với dữ liệu, source code, CSDL, giao diện, kết quả và kiểm thử. Dùng tài liệu để đọc dự án từ đầu, tìm đúng chỗ cần sửa và giải thích cách hệ thống hoạt động khi bảo vệ.

Thư mục gốc hiện tại: `D:\csdldpt\chatgpt`. Các đường dẫn bên dưới tính tương đối từ thư mục này. Database MySQL của dự án là `cbar_strings_csdldpt`.

## 1 Điểm bắt đầu

| Muốn làm gì | Mở file hoặc thư mục nào |
|---|---|
| Cài đặt và chạy | [README.md](README.md), [setup.ps1](setup.ps1), [start.ps1](start.ps1) |
| Đọc giao diện | [app.py](app.py) |
| Hiểu một truy vấn từ đầu đến cuối | [preprocess.py](src/preprocess.py) → [extract_all.py](src/extract_all.py) → [normalizer.py](src/normalizer.py) → [similarity.py](src/similarity.py) |
| Hiểu cách dựng CSDL | [build_index.py](scripts/build_index.py), [database.py](src/database.py), [schema.sql](db/schema.sql) |
| Hiểu phép tính khoảng cách | [similarity.py](src/similarity.py), [explain.py](src/explain.py) |
| Xem công thức và báo cáo | [Báo cáo triển khai](docs/bao_cao_trien_khai.md) |
| Xem đánh giá thực nghiệm | [evaluation.py](src/evaluation.py), [run_eval.py](scripts/run_eval.py), [kết quả đánh giá](outputs/eval/evaluation.md) |
| Chuẩn bị bảo vệ | [demo.md](docs/demo.md), [architecture.md](docs/architecture.md) |
| Xem dự án đã kiểm tra những gì | [verification.md](docs/verification.md), [final_review.json](outputs/final_review.json) |

Thứ tự đọc đề xuất: **README → file mapping này → preprocess → features → extract_all → normalizer → database → similarity → app → evaluation → tests**.

## 2 Ánh xạ với từng yêu cầu của thầy

| Yêu cầu | Phần triển khai | Bằng chứng hoặc kết quả |
|---|---|---|
| 1 Thu thập ít nhất 500 file nhạc cụ bộ dây | `data/audio/`, `data/metadata.csv`, `scripts/check_dataset.py` | 1.280 WAV, 8 loại × 160; [audit dữ liệu](outputs/dataset_audit.json) |
| 1 Mỗi file đủ dài và có một nhạc cụ | Bộ WAV được cung cấp, nguồn và kỹ thuật trong metadata; kiểm tra thời lượng bằng `inspect_dataset()` | Giới hạn 7–10s, thực tế khoảng 7,5–9,5s; tính độc tấu cần đối chiếu nguồn và nghe kiểm tra |
| 1 Mô tả nét giống và khác nhau | `docs/bao_cao_trien_khai.md`, nhóm đặc trưng phổ và năng lượng | Bảng thống kê theo lớp trong báo cáo |
| 2 Thiết kế các bộ thuộc tính | `src/features/`, `src/extract_all.py` | 4 nhóm, tổng 55 chiều; `feature_names()` mô tả thứ tự |
| 2 Giải thích giá trị thông tin | `docs/bao_cao_trien_khai.md`, `outputs/eval/ablation.csv` | Vai trò âm sắc/cao độ/phổ/năng lượng và phép bỏ từng nhóm |
| 3 Trích rút và lưu trong CSDL | `scripts/build_index.py`, `src/database.py`, `db/schema.sql` | 5.120 vector thô + 5.120 vector chuẩn hóa; [kiểm chứng chỉ mục](outputs/index_verification.json) |
| 4 Nhận file mới và trả 5 file tương đồng | `src/similarity.py`, `scripts/query_cli.py`, `app.py` | Top 5 giảm dần similarity, nghe audio và tải kết quả |
| 4 Truy vấn nhạc cụ chưa có trong dữ liệu | Upload WAV trong `data/eval_external/`, `scripts/demo_query.py` | Banjo, Erhu, Ukulele được giữ ngoài chỉ mục |
| 4a Sơ đồ khối, module, đầu vào đầu ra | `docs/architecture.md`, tài liệu mapping này | [Sơ đồ khối](outputs/diagrams/architecture.png), [ERD](outputs/diagrams/erd.png) |
| 4b Minh họa các kết quả trung gian | `QueryTrace`, `src/viz/intermediate.py`, 5 tab B1–B5 | PNG, CSV, JSON, phép phân rã khoảng cách trong `outputs/queries/` |
| 4c Đánh giá | `src/evaluation.py`, `scripts/run_eval.py` | LOO, loại cùng nguồn, 5 fold theo bản thu, ablation, 320 biến thể, OOD |
| 5 Demo | `app.py`, `start.ps1`, `scripts/demo_query.py` | Giao diện tại `http://127.0.0.1:8501`, [kịch bản demo](docs/demo.md) |

Tìm hàng xóm cho nhạc cụ chưa có trong dữ liệu là chức năng truy hồi. Hệ thống chưa có bộ phát hiện OOD được hiệu chỉnh để kết luận một nhạc cụ là lớp lạ, và similarity không phải xác suất nhận diện.

## 3 Bản đồ thư mục

```text
chatgpt/
├── PROJECT_MAPPING.md          Bản đồ dự án đang đọc
├── README.md                   Hướng dẫn cài đặt, sử dụng và xử lý lỗi
├── app.py                      Giao diện Streamlit
├── config.yaml                 Cấu hình âm thanh, dữ liệu, tìm kiếm, đánh giá
├── .env                        Kết nối CSDL cục bộ; không đưa vào ZIP
├── .env.example                Mẫu cấu hình kết nối
├── .gitignore                  Những file không đưa vào Git
├── .streamlit/config.toml      Theme, địa chỉ, cổng và giới hạn upload
├── requirements.txt            Thư viện chạy và kiểm thử chính
├── requirements-dev.txt        Thêm Playwright cho kiểm tra trình duyệt
├── pytest.ini                  Cấu hình pytest và marker integration
├── setup.ps1                   Chuẩn bị môi trường và chỉ mục
├── start.ps1                   Chạy hoặc mở lại phiên bản đang chạy
├── run.bat                     Điểm chạy bằng nhấp đúp trên Windows
├── src/                        Thuật toán và logic hệ thống
│   ├── config.py
│   ├── preprocess.py
│   ├── extract_all.py
│   ├── normalizer.py
│   ├── database.py
│   ├── similarity.py
│   ├── explain.py
│   ├── evaluation.py
│   ├── features/               timbre, pitch, spectral, energy
│   └── viz/intermediate.py     Vẽ hình và xuất kết quả truy vấn
├── scripts/                    Các lệnh vận hành và kiểm chứng
├── db/                         Schema MySQL, SQLite và SQL kiểm chứng
├── tests/                      Kiểm thử tự động
├── data/
│   ├── audio/                  1.280 WAV trong 8 thư mục nhạc cụ, 160 file mỗi thư mục
│   ├── metadata.csv            Danh mục clip, nguồn, kỹ thuật và mốc cắt
│   ├── eval_external/          3 WAV OOD cùng metadata JSON
│   └── cbar_strings.sqlite3    CSDL SQLite tùy chọn
├── docs/                       Báo cáo và hướng dẫn
│   └── references/             Tài liệu và kết quả gốc được cung cấp
├── outputs/                    Số liệu, hình, ZIP, SQL và biên bản kiểm tra
└── dist/                       Hai bản ZIP bàn giao và metadata checksum
```

Các file `__init__.py` đánh dấu package Python, giúp chạy lệnh dạng `python -m scripts.query_cli`. `.venv/` là môi trường chạy; `__pycache__/` và `.pytest_cache/` là cache sinh tự động.

## 4 Hai luồng chính

### 4.1 Offline dựng chỉ mục

```mermaid
flowchart TD
    A[metadata.csv và data/audio] --> B[check_dataset.inspect_dataset]
    B --> C[preprocess.load_audio]
    C --> D[extract_all.extract_all]
    D --> E[4 ma trận đặc trưng thô]
    E --> F[ZScore.fit và transform]
    F --> G[FeatureDB.publish]
    G --> H[(MySQL 8 bảng)]
    G --> I[build_index.json và dataset_audit.json]
```

Điểm chạy là `scripts/build_index.py`. Script đọc từng dòng metadata, kiểm tra WAV, trích đủ vector trong RAM, fit scaler, rồi công bố toàn bộ chỉ mục bằng một giao dịch. Nếu ghi dữ liệu lỗi, giao dịch rollback. `--rebuild` thay chỉ mục; WAV đầu vào được giữ nguyên.

Quy tắc dữ liệu: WAV PCM_16 mono 22.050 Hz; không lặp âm thanh hoặc thêm im lặng để kéo một mẫu ngắn thành đủ 7 giây. SHA-256 tín hiệu dùng cho phát hiện trùng sau tiền xử lý; hash file và hash metadata dùng kiểm chứng tính toàn vẹn.

### 4.2 Online truy vấn

```mermaid
flowchart TD
    A[Upload hoặc chọn mẫu] --> B[load_audio]
    B --> C[extract_all]
    C --> D[ZScore.transform bằng scaler đã lưu]
    E[(MySQL)] --> F[FeatureDB.snapshot]
    F --> D
    F --> G[prepare_query]
    D --> G
    G --> H[rank_prepared]
    H --> I[QueryTrace]
    I --> J[Top 5 và 5 tab B1 đến B5]
    I --> K[export_all và query_log]
```

CLI gọi `search()`, hàm này kiểm tra fingerprint, gọi `prepare_query()` rồi `rank_prepared()`. Giao diện dùng cùng các hàm chuẩn bị/xếp hạng nhưng thêm cache để đổi trọng số nhanh. Query mới không được tự thêm vào chỉ mục.

## 5 Mapping từng module trong src

| File | Thành phần chính | Đầu vào | Đầu ra và vai trò |
|---|---|---|---|
| [config.py](src/config.py) | `load_config`, `project_path`, `validate_weights`, `feature_contract`, `fingerprint`, `db_settings` | YAML, env, đường dẫn | Cấu hình đã kiểm tra; đường dẫn theo project; fingerprint; kết nối MySQL/SQLite |
| [preprocess.py](src/preprocess.py) | `AudioData`, `load_audio`, `prepare_samples` | Path, bytes hoặc waveform | Giải mã, mono/resample/khử DC, chặn tín hiệu lỗi, trả samples float32 và SHA-256 |
| [features/timbre.py](src/features/timbre.py) | `extract` | Phổ công suất, sr, cấu hình | MFCC mean/std 26d và ma trận MFCC theo thời gian |
| [features/pitch.py](src/features/pitch.py) | `extract` | Phổ công suất, sr, cấu hình | Chroma mean 12d và chromagram |
| [features/spectral.py](src/features/spectral.py) | `extract` | Phổ biên độ, sr, cấu hình | Centroid/BW/Rolloff mean+std và Contrast mean 7 dải; tổng 13d |
| [features/energy.py](src/features/energy.py) | `extract` | Waveform, cấu hình | ZCR mean/std, RMS mean/std; tổng 4d |
| [extract_all.py](src/extract_all.py) | `Extraction`, `extract_all`, `feature_names` | `AudioData`, cấu hình | Tính STFT chung, điều phối 4 nhóm, kiểm tra số chiều và hữu hạn; giữ dữ liệu trung gian |
| [normalizer.py](src/normalizer.py) | `ZScore.fit`, `ZScore.transform` | Ma trận tham chiếu hoặc vector query | Mean/std từng chiều và vector Z-score; chiều hằng về 0 |
| [database.py](src/database.py) | `FeatureDB`, `Snapshot` | Cấu hình DB, metadata, vector, scaler, trace | Tạo schema, ghi giao dịch, đọc snapshot, kiểm tra version/scaler, ghi log và thống kê |
| [similarity.py](src/similarity.py) | `group_distance`, `dimension_divisor`, `prepare_query`, `rank_prepared`, `search` | Query, snapshot, độ đo, trọng số, bộ lọc | Khoảng cách theo nhóm, tổng trọng số, Top 5/10 và `QueryTrace` |
| [explain.py](src/explain.py) | `QueryTrace`, `similarity_comment` | Giá trị thực đã dùng khi tìm kiếm | Một trace thống nhất và nhận xét nhóm gần/xa nhất |
| [evaluation.py](src/evaluation.py) | `distance_matrix`, `score_rankings`, `corpus_evaluation`, `strict_source_folds` | Vector, nhãn, bản thu nguồn | Chỉ số truy hồi, ma trận nhầm lẫn, kết quả theo query và fold |
| [viz/intermediate.py](src/viz/intermediate.py) | `create_figures`, `vector_table`, `trace_payload`, `export_all`, `figure_png` | Trace, snapshot, cấu hình | Hình, bảng 55 chiều, JSON đủ để tính lại, WAV và ZIP |

`flatness` là mô tả kiểm định/thống kê bổ sung, không thuộc 55 chiều dùng để xếp hạng. Đổi thuật toán vẽ hình trong `viz` không làm thay đổi công thức xếp hạng trong `similarity`.

## 6 Các đối tượng dữ liệu đi qua hệ thống

| Đối tượng | Định nghĩa ở đâu | Nội dung quan trọng | Được sử dụng ở đâu |
|---|---|---|---|
| `AudioData` | `src/preprocess.py` | `samples`, `sample_rate`, `sha256`, `info` | Trích đặc trưng, nghe/vẽ query, export WAV |
| `Extraction` | `src/extract_all.py` | `audio`, `vectors`, `frames`, `elapsed_ms` | Offline lưu vector; online chuẩn hóa và hiển thị |
| `ZScore` | `src/normalizer.py` | Dict `mean`, `std` theo nhóm | Fit corpus, transform corpus/query |
| `Snapshot` | `src/database.py` | `clips`, `raw`, `normalized`, `scaler`, `state` | Tìm kiếm trong RAM và kiểm chứng cấu hình |
| `PreparedQuery` | `src/similarity.py` | Extraction, vector z, khoảng cách thô từng nhóm, metric, version | Cache kết quả chuẩn bị trước khi thay trọng số |
| `QueryTrace` | `src/explain.py` | Query, version, settings, toàn bộ distances, breakdown, Top 5/10, thời gian | Giao diện, CLI, JSON, biểu đồ và query_log |

`vectors` là dict có bốn khóa: `timbre`, `pitch`, `spectral`, `energy`. Trong DB mỗi file có **4 BLOB**, không phải một BLOB 55 chiều. Khi cần vẽ vector tổng hợp, code mới nối các nhóm theo thứ tự trên.

## 7 Mapping 55 đặc trưng

Chỉ số trong từng nhóm bắt đầu từ 0. Cột “vị trí nối” chỉ dùng để hiểu biểu đồ/vector khi nối nhóm.

| Nhóm | Thành phần | Chỉ số trong nhóm | Vị trí nối | Số chiều |
|---|---|---|---|---:|
| timbre | MFCC c0–c12 mean | 0–12 | 0–12 | 13 |
| timbre | MFCC c0–c12 std | 13–25 | 13–25 | 13 |
| pitch | Chroma mean C, C#, D, D#, E, F, F#, G, G#, A, A#, B | 0–11 | 26–37 | 12 |
| spectral | Centroid mean, std | 0–1 | 38–39 | 2 |
| spectral | Bandwidth mean, std | 2–3 | 40–41 | 2 |
| spectral | Rolloff mean, std | 4–5 | 42–43 | 2 |
| spectral | Contrast mean 7 dải | 6–12 | 44–50 | 7 |
| energy | ZCR mean, std | 0–1 | 51–52 | 2 |
| energy | RMS mean, std | 2–3 | 53–54 | 2 |

Tổng: **26 + 12 + 13 + 4 = 55**. `feature_names()` và bảng `feature_meta` là nơi tra tên/thứ tự đang dùng trong code.

CSV đặc trưng gốc trong `docs/references/features_55d.csv` xếp ZCR/RMS trước Contrast. Không dùng nguyên các lát chỉ số của CSV cũ để đọc vector đã nối theo nhóm của source hiện tại.

Các đặc trưng phổ dùng chung STFT Hann 2048, hop 512. MFCC/Chroma dùng phổ công suất; centroid/bandwidth/rolloff/contrast dùng phổ biên độ. RMS và ZCR tính từ waveform. Standard deviation dùng `ddof=0`.

## 8 Mapping CSDL

Schema chính: [db/schema.sql](db/schema.sql). SQLite tương đương cho vận hành gọn: [db/schema_sqlite.sql](db/schema_sqlite.sql). Lệnh SQL kiểm chứng: [db/verify_index.sql](db/verify_index.sql).

| Bảng | Khóa và nội dung chính | Code ghi | Code đọc | Số hàng với 1.280 clip |
|---|---|---|---|---:|
| `audio_clips` | PK id; clip_id/filename/sha256 unique; nhạc cụ, nguồn, kỹ thuật, thời lượng, meta_json | `FeatureDB.publish` | `snapshot`, `counts`, các script review | 1.280 |
| `features` | PK clip_pk + group_name; dim; BLOB thô | `publish` | `snapshot` | 5.120 |
| `features_norm` | Khóa nhóm/clip tham chiếu `features`; BLOB Z-score | `publish` | `snapshot` | 5.120 |
| `acoustic_summary` | PK/FK clip_pk; centroid, BW, rolloff, ZCR, RMS, flatness | `publish` | `verify_index`, review và SQL thống kê | 1.280 |
| `norm_stats` | PK group_name + dim_index; mean_val, std_val | `publish` | `snapshot` dựng `ZScore` | 55 |
| `feature_meta` | PK group_name + dim_index; feature_name | `publish` từ `feature_names()` | `verify_index`, SQL | 55 |
| `query_log` | Query hash, version, cấu hình, Top 5, D_total toàn corpus, timestamp | `log_query` | `review_project`, SQL, backup | Tăng theo sử dụng |
| `index_state` | Một dòng id=1; version, fingerprint, info_json | `publish` | `version`, `snapshot`, cache, kiểm chứng | 1 |

CSDL có **7 bảng nghiệp vụ và 1 bảng vận hành `index_state`**. Quan hệ có khóa ngoại: `audio_clips → features`, `features → features_norm`, `audio_clips → acoustic_summary`. `query_log.index_version` là liên hệ logic với phiên bản chỉ mục, không có FK; log cũ được giữ sau rebuild.

WAV nằm trên filesystem trong `data/audio/`. `audio_clips.filename` là đường dẫn tương đối từ thư mục đó. `meta_json` giữ nguyên thông tin CSV như nghệ sĩ, tên bản thu, nền tảng, source_id, phong cách và mốc cắt. `source_key` có dạng `nền_tảng::source_id`.

BLOB dùng IEEE-754 float32 little-endian, kiểm tra số byte bằng `dim × 4`. `norm_stats` lưu tham số để query dùng cùng hệ quy chiếu với database. `Snapshot.compatible()` so fingerprint để phát hiện chỉ mục không còn phù hợp cấu hình trích xuất.

## 9 Mapping phép tìm kiếm

| Bước | Hàm | Phép xử lý |
|---|---|---|
| 1 Chuẩn hóa query | `ZScore.transform` | `z = (x − μ) / σ`; dùng μ/σ của chỉ mục, chiều hằng về 0 |
| 2 Khoảng cách nhóm | `group_distance` | Manhattan: Σabs(Δz); Euclid: sqrt(ΣΔz²); Cosine: 1−cos |
| 3 Lọc ứng viên | `rank_prepared` | Loại self theo hash tín hiệu; loại source nếu biết nguồn; có bộ lọc nhạc cụ ở API |
| 4 Cân thang | `dimension_divisor`, `rank_prepared` | Dimension: L1/n, L2/√n, cosine/1; hoặc median ứng viên, hoặc không chia |
| 5 Tổng trọng số | `rank_prepared` | D_total = Σ weight_g × D_scaled_g |
| 6 Xếp hạng | `rank_prepared` | D_total tăng dần; thứ tự ổn định theo các hàng ID khi đồng điểm |
| 7 Điểm tương đồng | `rank_prepared` | similarity = 1 / (1 + D_total) |

Trọng số mặc định: timbre **0,50**, pitch **0,05**, spectral **0,35**, energy **0,10**. Tổng phải bằng 1. Các dòng bị loại vẫn có khoảng cách trong trace nhưng `eligible=false`; chúng không được đưa vào Top 5.

Giao diện không lọc ứng viên theo bản thu nguồn. Chức năng này vẫn có trong API/CLI qua `exclude_source` hoặc `--exclude-source`; API/CLI báo lỗi nếu được yêu cầu loại nguồn nhưng không có thông tin nguồn để làm việc đó.

## 10 Mapping giao diện app.py

| Thành phần giao diện | Hàm hoặc code liên quan | Dữ liệu hiển thị |
|---|---|---|
| Nạp cấu hình/chỉ mục và điều hướng | `main`, `cached_snapshot` | Snapshot trong RAM, menu trang và version ở sidebar |
| Tải âm thanh hoặc chọn mẫu trong CSDL | `search_view`, `cached_extract` | Bytes query, tên file, preview audio; file OOD cũng dùng mục Tải âm thanh |
| Trọng số, metric, scale, loại self | `search_view`, `cached_prepared`, `rank_prepared` | Cấu hình và danh sách ứng viên hợp lệ |
| Top 5 | `trace.top5` trong `search_view` | Nhãn nhạc cụ, score, khoảng cách, kỹ thuật, nghệ sĩ và player |
| B1 Tiền xử lý | `AudioData.info`, `create_figures` | Thông số audio, waveform, STFT |
| B2 Đặc trưng | `Extraction.frames/vectors`, `vector_table` | MFCC, Chroma, phổ, ZCR/RMS và giá trị từng chiều |
| B3 Z-score | `vector_table`, `snapshot.scaler` | x, μ, σ, z và biểu đồ trước/sau |
| B4 Khoảng cách | `trace.breakdown`, `trace.distances` | raw_sum, D_raw, divisor, D_scaled, weight, contribution, D_total |
| B5 Xếp hạng | `trace.top10`, `create_figures` | Top 10 và cột đóng góp của Top 5 |
| Chuẩn bị/tải ZIP | `export_all` | PNG, CSV, trace JSON, query_processed.wav và 5 WAV kết quả |
| Trang Bộ dữ liệu | `dataset_view` | Catalog, biểu đồ số file, bộ lọc, nguồn và cảnh báo audit |
| Trang Đánh giá | `evaluation_view` | Đọc các kết quả đã chạy trong outputs/eval |
| Trang Kiến trúc | `architecture_view` | Sơ đồ khối và công thức mặc định |

Cache extraction phụ thuộc bytes query và fingerprint; cache prepared thêm version/backend/metric. Thay trọng số chỉ xếp hạng lại. Xem trang Đánh giá không tự chạy lại thực nghiệm: cần chạy `scripts.run_eval` trước.

## 11 Mapping các lệnh trong scripts

Các lệnh dưới đây chạy từ thư mục gốc bằng `.\.venv\Scripts\python.exe -m scripts.<tên>`.

| File | Nhiệm vụ | Đầu ra hoặc tác động |
|---|---|---|
| [setup_project.py](scripts/setup_project.py) | Chuẩn bị .env khi thiếu, tạo schema, dựng chỉ mục nếu thiếu, verify | .env cục bộ; CSDL; có `--rebuild`, `--evaluate` |
| [check_dataset.py](scripts/check_dataset.py) | Kiểm tra WAV/metadata, trùng byte, độ dài và mốc cắt | `outputs/dataset_audit.json` |
| [build_index.py](scripts/build_index.py) | Trích toàn bộ dữ liệu và công bố index | Các bảng DB; `build_index.json`; `--rebuild`, `--backend` |
| [verify_index.py](scripts/verify_index.py) | Kiểm tra BLOB, scaler, feature_meta, summary, metadata và hash | `index_verification.json`; có `--skip-files` |
| [query_cli.py](scripts/query_cli.py) | Nhận file query từ terminal | Top 5, log, thư mục query và ZIP; nhận `--audio`, `--exclude-source`, `--include-self`, `--metric`, `--scale`, `--no-export`, `--backend` |
| [demo_query.py](scripts/demo_query.py) | Chạy query violin loại cùng nguồn và 3 OOD | Bốn bộ kết quả trung gian và log |
| [run_eval.py](scripts/run_eval.py) | Corpus retrieval, ablation, strict folds, OOD và robustness | `outputs/eval/`; `--quick` bỏ robustness, `--perturb-per-class` đổi số nguồn/lớp |
| [review_project.py](scripts/review_project.py) | Trích lại mọi WAV, đối chiếu DB, schema/log, định dạng, chỉ số | `outputs/deep_review.json` |
| [export_database.py](scripts/export_database.py) | Xuất schema và dữ liệu MySQL của project | `outputs/database_dump.sql` |
| [check_backup.py](scripts/check_backup.py) | Nạp thử INSERT backup vào bảng tạm trong kết nối MySQL | `outputs/backup_verification.json`; không ghi đè bảng chính |
| [generate_diagrams.py](scripts/generate_diagrams.py) | Vẽ sơ đồ khối và ERD PNG | `outputs/diagrams/architecture.png`, `erd.png` |
| [generate_report.py](scripts/generate_report.py) | Tạo báo cáo từ snapshot, metrics và trace demo đúng version | `docs/bao_cao_trien_khai.md` |
| [browser_smoke.py](scripts/browser_smoke.py) | Kiểm tra trình duyệt cơ bản với Edge headless | `outputs/ui/`; cần server ở 8501 và Playwright |
| [browser_review.py](scripts/browser_review.py) | Upload 4 định dạng, kiểm tra player, ZIP, OOD và trọng số | `outputs/review_ui/`; cần server ở 8501 và Playwright |
| [pack_project.py](scripts/pack_project.py) | Đóng gói source hoặc project đủ WAV, kiểm tra CRC/hash | `dist/`; dùng `--with-data` cho bản đầy đủ |

`build_index`, `verify_index` và `run_eval` tách kết quả SQLite vào `outputs/sqlite/`. Export query dùng chung `outputs/queries/`, có version trong trace để biết truy vấn thuộc chỉ mục nào.

`generate_report` ghi lại báo cáo triển khai; nếu chỉnh thủ công file báo cáo này, cần lưu phần chỉnh trước khi chạy lại script sinh báo cáo.

## 12 Mapping đánh giá

| Phép đo | Triển khai | Ý nghĩa và giới hạn |
|---|---|---|
| LOO | `corpus_evaluation` | Loại chính clip query; các đoạn cùng bản thu vẫn có thể là ứng viên; scaler toàn corpus |
| Loại cùng bản thu | `corpus_evaluation` | Loại mọi source_key giống query; scaler vẫn toàn corpus |
| 5 fold theo nguồn | `strict_source_folds` | Tách bản thu train/test; fit scaler chỉ trên train, query test tìm trong train |
| Ablation | `run_eval.main` | 12 cấu hình: L1/L2 đề xuất, đều, raw L2, chỉ từng nhóm, bỏ từng nhóm |
| Robustness | `run_eval.robustness` | 80 nguồn × gain ±3dB, crop giữa 90%, nhiễu 25dB = 320 query; giữ file gốc trong chỉ mục |
| OOD | `run_eval.main`, `demo_query` | Query Banjo/Erhu/Ukulele không được lập chỉ mục; đánh giá định tính |
| Top 1, P@5, Recall@5, AP@5, MRR@10 | `score_rankings` | Kết quả đúng khi cùng nhãn nhạc cụ. Mẫu số Recall là số ứng viên đúng hợp lệ |
| Precision–Recall theo K | `strict_source_folds`, `scripts/run_eval.py` | Trung bình theo truy vấn ở 5 fold tách bản thu. Xem `outputs/eval/precision_recall_at_k.csv` và trang Đánh giá |

Trọng số được lấy từ báo cáo đã khảo sát bộ dữ liệu này. Strict source folds kiểm soát rò rỉ từ bản thu/scaler tốt hơn các phép corpus, nhưng chưa thay thế một tập test ngoài hoàn toàn độc lập dùng sau khi chọn cấu hình.

## 13 Mapping kiểm thử

| File | Những điều được kiểm chứng |
|---|---|
| [conftest.py](tests/conftest.py) | Cấu hình và một chỉ mục SQLite giả lập trong thư mục tạm |
| [test_audio_features.py](tests/test_audio_features.py) | Đối chiếu 55 đặc trưng với lời gọi librosa độc lập; mono/resample/hash; độ dài; NaN/Inf/im lặng; bytes/path; file hỏng |
| [test_search.py](tests/test_search.py) | Z-score, chiều hằng, trọng số, khoảng cách chuẩn, cosine vector 0, self/source, cân thang, tổng đóng góp, reweight và version cũ |
| [test_database_evaluation.py](tests/test_database_evaluation.py) | Roundtrip và rollback, toàn vẹn BLOB, chỉ số đánh giá, fold nguồn, MySQL/export thật, WAV float biên độ lớn, state/scaler/metadata/summary sai |
| [test_app.py](tests/test_app.py) | Streamlit AppTest: mở app, chọn query, tìm kiếm, đủ 5 tab chính + 4 tab con và điều hướng |

Lần rà soát gần nhất có **46 ca đạt**, bao gồm integration thật với clip v1 và v2. Để chạy đầy đủ:

```powershell
$env:CBAR_INTEGRATION='1'
.\.venv\Scripts\python.exe -m pytest -q
```

Nếu không đặt biến trên, các ca đánh dấu integration được bỏ qua. File XML chỉ là kết quả của một lần chạy; thay code rồi muốn khẳng định lại cần chạy kiểm thử mới.

## 14 Mapping đầu ra

| Đường dẫn | Dùng để đọc điều gì |
|---|---|
| [dataset_audit.json](outputs/dataset_audit.json) | Header WAV, thời lượng, số lớp, manifest và cảnh báo chồng lấn |
| [build_index.json](outputs/build_index.json) | Version, fingerprint, hash dữ liệu, số nguồn, thời gian build |
| [index_verification.json](outputs/index_verification.json) | Toàn vẹn các bảng, scaler, metadata và file |
| [deep_review.json](outputs/deep_review.json) | Đối chiếu sau khi trích lại đủ 1.280 WAV và kiểm tra schema/log |
| [final_review.json](outputs/final_review.json) | Tổng hợp kết quả kiểm tra cuối, health và hash source tại thời điểm rà soát |
| [backend_parity.json](outputs/backend_parity.json) | So sánh raw/normalized giữa MySQL và SQLite |
| [backup_verification.json](outputs/backup_verification.json) | Kết quả phục hồi dữ liệu SQL vào bảng tạm |
| [copy_verification.json](outputs/copy_verification.json) | Đối chiếu 1.279 WAV nguyên bản, 1 WAV cắt lại và 3 WAV ngoài tập |
| [environment.json](outputs/environment.json) | Python, hệ điều hành và phiên bản thư viện |
| [review_tests.xml](outputs/review_tests.xml) | Kết quả 44 kiểm thử sau rà soát; `test_results.xml` là lần kiểm tra trước đó |
| [outputs/eval](outputs/eval) | Metrics JSON, CSV từng query, ablation, confusion, báo cáo đánh giá |
| [outputs/queries](outputs/queries) | Các thư mục query và ZIP kết quả |
| [outputs/diagrams](outputs/diagrams) | Sơ đồ khối và ERD PNG |
| [outputs/ui](outputs/ui) | Ảnh kiểm tra giao diện cơ bản |
| [outputs/review_ui](outputs/review_ui) | Kết quả kiểm tra upload/player/download thật |
| [outputs/sqlite](outputs/sqlite) | Kết quả kiểm chứng của backend SQLite |
| [database_dump.sql](outputs/database_dump.sql) | SQL backup; chỉ nhập vào database dự án còn trống |

`handover_check.json` lưu kiểm tra bàn giao trước đó; `final_review.json` là bản tổng hợp sau rà soát sâu. `streamlit_stdout.log` và `streamlit_stderr.log` phục vụ chẩn đoán tiến trình, được loại khỏi ZIP bàn giao.

### 14.1 Bên trong một gói kết quả query

| File hoặc mẫu tên | Liên hệ với bước xử lý |
|---|---|
| `01_preprocess.png`, `01_audio_info.csv` | B1 waveform, STFT và thông số audio |
| `02_timbre.png`, `02_timbre_values.csv` | MFCC |
| `03_pitch.png`, `03_pitch_values.csv` | Chroma |
| `04_spectral.png`, `04_spectral_values.csv` | Centroid/BW/Rolloff/Contrast |
| `05_energy.png`, `05_energy_values.csv` | ZCR/RMS |
| `06_vectors.png`, `06_vectors.csv` | 55 chiều trước/sau chuẩn hóa và μ/σ |
| `07_distance_breakdown.csv` | 4 nhóm × tối đa 5 ứng viên; phép tính B4 |
| `08_distance_distribution.png`, `08_all_distances.csv` | Phân bố khoảng cách và mọi dòng ứng viên, gồm cờ eligible |
| `09_ranking_top10.csv`, `10_top5.csv` | Bảng xếp hạng |
| `11_contributions.png` | Đóng góp có trọng số của 4 nhóm |
| `12_trace.json` | Query raw/z, candidate raw/z, scaler, settings, khoảng cách, thứ hạng và version |
| `query_processed.wav` | Tín hiệu phân tích lưu float32; giữ nguyên biên độ và tránh lượng tử hóa |
| `top1_*.wav` đến `top5_*.wav` | Bản copy các WAV kết quả để nghe đối chiếu |
| `README.txt` | Cách đọc gói kết quả |

Các WAV trong bộ dữ liệu vẫn là PCM_16. WAV float32 của query là một đầu ra phân tích riêng.

## 15 Mapping tài liệu và nguồn tham khảo

| File/thư mục | Vai trò |
|---|---|
| [README.md](README.md) | Hướng dẫn sử dụng và vận hành |
| [architecture.md](docs/architecture.md) | Luồng offline/online, module, ERD |
| [bao_cao_trien_khai.md](docs/bao_cao_trien_khai.md) | Bản mô tả triển khai gắn với số liệu thực nghiệm |
| [reference_review.md](docs/reference_review.md) | Những gì áp dụng từ Word, Markdown hoàn chỉnh và project ảnh; những điểm được điều chỉnh |
| [demo.md](docs/demo.md) | Kịch bản trình diễn và câu hỏi bảo vệ |
| [verification.md](docs/verification.md) | Phạm vi và kết quả kiểm chứng bản bàn giao |
| [docs/references](docs/references) | Báo cáo Word/Markdown, CSV đặc trưng, kết quả và script gốc được lưu làm căn cứ |
| [outputs/eval/evaluation.md](outputs/eval/evaluation.md) | Báo cáo thực nghiệm sinh từ source hiện tại |

`docs/references/` là tài liệu lưu trữ, không phải pipeline đang được gọi khi chạy app. Các script gốc ở đó có thể chứa đường dẫn của bộ dữ liệu ban đầu; không dùng chúng thay cho các lệnh trong `scripts/` của project.

## 16 Khi muốn sửa một phần thì sửa ở đâu

| Muốn thay đổi | File cần đọc/sửa | Việc cần làm tiếp |
|---|---|---|
| Giao diện, bố cục, nhãn | `app.py`, `.streamlit/config.toml` | Kiểm tra lại app và trình duyệt; không cần rebuild nếu thuật toán không đổi |
| Trọng số mặc định hoặc metric mặc định | `config.yaml`, `src/similarity.py` | Không cần dựng lại vector; chạy lại thực nghiệm nếu muốn công bố số mới |
| Đổi trọng số lúc demo | Sidebar của app | Tổng bằng 1; hệ thống xếp hạng lại query đang mở |
| Cách giải mã/khử DC/resample | `src/preprocess.py`, `config.yaml` | Nếu thay tín hiệu phân tích, cập nhật version khi cần, rebuild và đánh giá lại |
| Nội dung hoặc số chiều đặc trưng | `src/features/`, `extract_all.py`, `GROUP_DIMS` trong config.py | Đồng bộ schema, feature_meta, biểu đồ, tests, báo cáo; rebuild toàn bộ |
| Tham số MFCC/STFT/Chroma | `config.yaml`, các module features | Rebuild chỉ mục, verify và đánh giá lại |
| Tần số lấy mẫu | `config.yaml`, preprocess và schema | Schema hiện khóa 22.050 Hz; không chỉ sửa một giá trị YAML |
| Số kết quả khác 5 | `src/similarity.py`, app, export, tests và tài liệu | Hiện code cắt Top 5/Top 10 trực tiếp; sửa `search.top_k` trong YAML riêng lẻ chưa đổi hành vi |
| Kết nối MySQL | `.env`, `db_settings` | Không đưa mật khẩu vào code hoặc báo cáo; tên DB hiện được giới hạn cho project |
| Cấu trúc CSDL | `db/schema.sql`, `src/database.py`, schema SQLite nếu còn dùng | Cần kế hoạch migration/rebuild; CREATE IF NOT EXISTS không tự sửa cấu trúc bảng đã có |
| Thêm/xóa/sửa dữ liệu | `data/audio/`, `data/metadata.csv`, cấu hình số lượng | Giữ đồng bộ metadata/WAV; rebuild, verify, chạy lại đánh giá |
| Thêm query OOD để demo | `data/eval_external/`, app/demo/eval khi cần | Giữ ngoài chỉ mục; cập nhật nhãn và thông tin nguồn tương ứng |
| Cách tính P@5/AP/MRR hoặc chia fold | `src/evaluation.py` | Chạy kiểm thử chỉ số, rồi chạy lại run_eval và báo cáo |
| Hình/CSV/JSON trong gói query | `src/viz/intermediate.py` | Kiểm tra export và khả năng tính lại thứ hạng |
| Nội dung ZIP bàn giao | `scripts/pack_project.py` | Đóng gói lại; kiểm tra không có .env/.venv và checksum |

Trên giao diện, tùy chọn loại chính file chỉ thay tập ứng viên, không xóa clip trong MySQL. Lọc theo nguồn vẫn có ở API/CLI và đánh giá. Khi rebuild, các bảng vector/scaler được thay cùng version để tránh dùng nhầm hệ quy chiếu.

## 17 Checklist đọc và trình bày một truy vấn

1. Chỉ dữ liệu ở `data/audio/` và metadata của một clip.
2. Mở `preprocess.load_audio()` để giải thích cách chuẩn hóa tín hiệu.
3. Mở `extract_all()` và bốn file features để chỉ ra 55 chiều.
4. Mở `ZScore.transform()` và bảng `norm_stats` để giải thích cùng hệ quy chiếu.
5. Mở `FeatureDB.snapshot()` để giải thích CSDL được đưa vào RAM như thế nào.
6. Mở `prepare_query()` và `rank_prepared()` để chỉ phép tính khoảng cách và Top 5.
7. Trên app, mở B4 và cộng các contribution để ra D_total, rồi tính similarity.
8. Mở `12_trace.json`/CSV để cho thấy số hiển thị đúng với số dùng xếp hạng.
9. Mở trang Đánh giá và phân biệt LOO với thử nghiệm tách bản thu.
10. Chạy một query Erhu/Banjo/Ukulele để minh họa tìm hàng xóm cho lớp chưa có.

## 18 Các điểm cần nhớ khi bảo vệ

- Yêu cầu cập nhật là **7–10 giây**; bộ đang dùng khoảng 7,5–9,5 giây. Khoảng 5–7 giây trong Word là mô tả cũ.
- Nguồn thực tế theo metadata là YouTube/Internet Archive; các nguồn RWC/Philharmonia/Freesound/URMP trong Word là kế hoạch ban đầu.
- Có hai cặp đoạn cello chồng lấn 3,41s và 5,32s theo mốc metadata. Các WAV được giữ nguyên; đánh giá theo nguồn loại chung những đoạn liên quan.
- Hash/header/feature không đủ chứng minh mọi clip chỉ có một nhạc cụ. Cần nghe và đối chiếu nguồn khi xác nhận nội dung.
- Source chỉ mục hiện tại trích lại từ WAV; CSV đặc trưng gốc được lưu để tham khảo.
- MySQL quản lý metadata, vector, scaler, ràng buộc và log; NumPy tính khoảng cách trong RAM cho tập 1.280 file.
- Điểm similarity càng cao nghĩa là gần theo bộ đặc trưng/độ đo đã chọn, không phải xác suất đúng nhạc cụ.
- Thống kê “tìm lại file gốc sau biến đổi” giữ file gốc trong tập ứng viên, khác với khả năng tổng quát hóa trên bản thu chưa thấy.
- Số liệu đáng đọc là `outputs/eval/` của đúng index version. Query log tăng khi sử dụng; số hàng log trong SQL backup là ảnh chụp tại lúc xuất.
- `.env` chỉ dùng cục bộ và được loại khỏi hai ZIP bàn giao. Khi chuyển máy cần tạo môi trường và cấu hình kết nối phù hợp máy mới.

## Cập nhật dữ liệu v2

Corpus hiện tại gộp v1 và v2 thành 1.280 file, 160 file mỗi nhạc cụ. WAV hai bộ nằm chung trong 8 thư mục nhạc cụ, đánh số liên tục 001–160 cho cả tên file và mã clip. Bộ đầu giữ 001–080; bộ bổ sung nối 081–160. Ví dụ `violin_081` có đường dẫn `data/audio/violin/violin_081.wav`. Metadata giữ `dataset_origin`, `original_clip_id`, `replacement_reason` để truy nguyên.

`scripts/merge_dataset_v2.py` kiểm tra dữ liệu nguồn, copy v2, cắt lại đoạn harp gần trùng và cập nhật metadata/config. Script từ chối nhập lại khi corpus v2 đã tồn tại. Hai chỉ mục MySQL/SQLite được dựng lại từ WAV bằng `scripts.build_index --rebuild`; scaler fit trên toàn corpus mới, còn đánh giá 5 fold vẫn chỉ fit train từng lượt.

`scripts/flatten_audio_layout.py` chuyển bố cục nhập v2 ban đầu sang các thư mục nhạc cụ và cập nhật đường dẫn trong CSV/MySQL/SQLite. Nội dung WAV, mã clip, vector và scaler được đối chiếu giữ nguyên; phiên bản chỉ mục được đổi để giao diện nạp snapshot mới. Chi tiết 640 đường dẫn đã chuyển ở `outputs/path_layout/migration.json`.

`scripts/renumber_audio.py` nối số của bộ bổ sung từ 081 đến 160, cập nhật tên WAV, mã clip, metadata và cả hai CSDL. Ví dụ `v2_violin_001` trở thành `violin_081`, `v2_harp_073` trở thành `harp_153`. Khóa số trong SQL và thứ tự ứng viên được giữ nguyên; hash WAV và vector được đối chiếu trước/sau. Ánh xạ 640 tên nằm trong `outputs/sequential_names/migration.json`; các CSV đánh giá được đổi mã tương ứng.

Bảng B5 trên giao diện và nút tải Top 10 CSV ẩn `comment`, `source_key`, `group_type`. Metadata và trace nội bộ vẫn giữ các trường phục vụ truy nguyên và đánh giá. Dòng khoảng cách/kỹ thuật dưới thẻ kết quả đã được bỏ.

`harp_153` (mã nhập ban đầu `v2_harp_073`) được thay bằng đoạn 42–51s từ cùng bản thu `fV3SiOEiHRQ`. File cũ ở `data/excluded/v2_harp_073_original.wav`, không thuộc chỉ mục. Metadata và đặc trưng v2 gốc ở `data/provenance/v2` chỉ dùng đối chiếu; đặc trưng hoạt động nằm trong CSDL đã dựng lại.

Chi tiết nhập dữ liệu và kiểm tra đoạn thay ở `outputs/merge_v2/merge_manifest.json`. Bản sao cấu hình, metadata, SQL và kết quả v1 trước gộp ở `outputs/history/v1_before_merge_v2`; thư mục lịch sử không đóng vào ZIP bàn giao. Kết quả so sánh trước khi thay harp trong `outputs/dataset_comparison` là thí nghiệm trên hai bộ gốc, khác corpus đang hoạt động.
