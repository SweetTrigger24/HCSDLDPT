# String Atlas

Project bài tập lớn xây dựng hệ CSDL lưu trữ và tìm kiếm tiếng nhạc cụ bộ dây. Hệ thống có giao diện Streamlit, CSDL MySQL, trích 55 đặc trưng từ âm thanh và trả về 5 file giống nhất cùng phép tính trung gian.

Đã gộp v1 và v2 vào `data/audio/`: **1.280 WAV, 8 nhạc cụ, 160 file mỗi loại, 408 mã nguồn bản thu, khoảng 7,5–9,5 giây**. Mỗi thư mục nhạc cụ có tên file và mã clip đánh số liên tục **001–160**: bộ đầu giữ 001–080, bộ bổ sung nối từ 081–160, ví dụ `violin/violin_081.wav`. Riêng `harp_153` đã được cắt lại tại 42–51s từ bản thu gốc để thay đoạn gần trùng. Giới hạn kiểm định là **7–10 giây** theo yêu cầu mới. Ba mẫu Banjo, Erhu và Ukulele ở `data/eval_external/` được giữ ngoài chỉ mục.

## Mở ngay trên máy hiện tại

MySQL80 cần đang chạy. File `.env` cục bộ đã được cấu hình bằng tài khoản bạn cung cấp; mật khẩu không nằm trong source hay tài liệu. Database riêng của project là **`cbar_strings_csdldpt`**.

Chạy từ PowerShell:

```powershell
cd D:\csdldpt\chatgpt
.\start.ps1
```

Hoặc nhấp đúp `run.bat`. Mở **http://127.0.0.1:8501**. Nếu PowerShell chặn script:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

`start.ps1` nhận biết phiên bản project đang chạy trên cổng đã chọn và mở lại giao diện thay vì khởi chạy trùng. Dùng `-NoBrowser` khi chỉ cần kiểm tra server; dùng `-Port 8502` nếu ứng dụng khác chiếm cổng 8501.

Chọn **Mẫu trong CSDL → Violin → violin_001**, rồi bấm tìm kiếm. Để thử Banjo, Erhu hoặc Ukulele, chọn **Tải âm thanh** và tải WAV tương ứng trong `data/eval_external/`. Có thể tải file mới WAV/MP3/FLAC/OGG lên; query chấp nhận 1–60 giây, khuyến nghị 7–10 giây.

## Cài mới hoặc chuyển máy

Repo GitHub chứa mã nguồn, 1.280 WAV trong chỉ mục, các mẫu demo, metadata và kết quả đánh giá. Tạo kết nối CSDL cục bộ bằng `setup.ps1`, dùng `.env.example` làm mẫu. Có thể tái tạo SQL backup và các gói demo bằng các lệnh bên dưới. Bộ tài liệu nguồn tham khảo trong `docs/references/` được lưu cục bộ.

Yêu cầu Windows, Python **3.13 x64**, MySQL **8.0.16+** đang chạy tại `127.0.0.1:3306`. Python Launcher `py` phải có trong PATH. Không cần Docker, GPU hoặc tải mô hình học sâu.

```powershell
cd D:\csdldpt\chatgpt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

Script tạo `.venv`, cài các phiên bản trong `requirements.txt`, hỏi mật khẩu khi chưa có `.env`, tạo các bảng, dựng chỉ mục nếu chưa có, kiểm định và chạy giao diện. Trên máy hiện tại, `.venv` đã được tạo bằng Python 3.13.5 với `--system-site-packages` để dùng các thư viện sẵn có; khi chuyển máy, tạo lại môi trường bằng `setup.ps1`, không copy `.venv`.

Chỉ chuẩn bị, không chạy giao diện:

```powershell
.\setup.ps1 -NoLaunch
.\setup.ps1 -Rebuild -Evaluate -NoLaunch
```

`-Rebuild` thay toàn bộ chỉ mục trong database riêng của project, giữ các file WAV. Không sửa `cbir_faces`, tài khoản MySQL, mật khẩu hoặc cấu hình server.

## Các lệnh sử dụng

```powershell
# Kiểm tra mọi WAV và metadata
.\.venv\Scripts\python.exe -m scripts.check_dataset

# Dựng lại vector trực tiếp từ WAV và lưu MySQL
.\.venv\Scripts\python.exe -m scripts.build_index --rebuild

# Kiểm tra CSDL, Z-score và SHA-256 các file
.\.venv\Scripts\python.exe -m scripts.verify_index

# Rà soát sâu: trích lại mọi WAV, đối chiếu MySQL, schema, log, định dạng và số liệu đánh giá
.\.venv\Scripts\python.exe -m scripts.review_project

# Truy vấn violin; loại mọi đoạn cùng bản thu
.\.venv\Scripts\python.exe -m scripts.query_cli --audio data/audio/violin/violin_001.wav --exclude-source

# Truy vấn nhạc cụ chưa có trong CSDL
.\.venv\Scripts\python.exe -m scripts.query_cli --audio data/eval_external/ood_erhu.wav

# Bốn demo, xuất hình, CSV, JSON, audio và ZIP
.\.venv\Scripts\python.exe -m scripts.demo_query

# Đánh giá đầy đủ: corpus, 5 fold theo nguồn, ablation, 320 biến thể và OOD
.\.venv\Scripts\python.exe -m scripts.run_eval

# Kiểm thử cả giao diện và CSDL thật
$env:CBAR_INTEGRATION='1'
.\.venv\Scripts\python.exe -m pytest -q

# Xuất SQL backup của database riêng
.\.venv\Scripts\python.exe -m scripts.export_database

# Kiểm tra phục hồi dữ liệu backup bằng bảng tạm, giữ nguyên bảng thường trực
.\.venv\Scripts\python.exe -m scripts.check_backup
```

Các lệnh dùng `python -m scripts...` từ thư mục gốc. `build_index` từ chối ghi đè chỉ mục nếu không có `--rebuild`. Thay tham số trích đặc trưng hoặc phiên bản librosa cần dựng lại chỉ mục, sau đó chạy lại đánh giá. Thay trọng số tìm kiếm không cần dựng lại.

SQLite là tùy chọn cho máy không có MySQL:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_index --backend sqlite --rebuild
.\.venv\Scripts\python.exe -m scripts.verify_index --backend sqlite
$env:DB_BACKEND='sqlite'
.\.venv\Scripts\python.exe -m scripts.launch_streamlit run app.py
```

Xóa biến môi trường `DB_BACKEND` hoặc đặt thành `mysql` để trở lại MySQL. Không có cơ chế âm thầm chuyển backend khi MySQL lỗi.

## Thành phần bàn giao

```text
app.py                         Giao diện nghe Top 5 và 5 bước B1–B5
config.yaml                    Tham số âm thanh, tìm kiếm, đánh giá
.env.example                   Mẫu thông tin kết nối, không có mật khẩu
requirements.txt               Phiên bản thư viện đã dùng
setup.ps1 / start.ps1 / run.bat  Cài đặt và khởi chạy Windows
src/                           Tiền xử lý, 4 nhóm đặc trưng, CSDL, tìm kiếm, export
scripts/                       Kiểm tra, dựng index, truy vấn, đánh giá, SQL backup
db/                            Schema MySQL, SQLite và SQL kiểm chứng
tests/                         Kiểm thử thuật toán, giao dịch, export, giao diện
data/audio/                    8 thư mục nhạc cụ, mỗi thư mục 160 WAV v1 và v2
data/metadata.csv              Nhãn, nguồn v1/v2, nghệ sĩ, mốc cắt
data/provenance/v2/            Metadata, đặc trưng và script v2 gốc để đối chiếu
data/excluded/                 File harp gần trùng được giữ ngoài chỉ mục
data/eval_external/             3 WAV và metadata ngoài chỉ mục
docs/                          Kiến trúc, đối chiếu báo cáo, hướng dẫn demo
docs/references/               Bản báo cáo và kết quả cũ để tham khảo
outputs/dataset_audit.json      Kết quả kiểm tra WAV thực tế
outputs/build_index.json        Phiên bản chỉ mục và thời gian trích xuất
outputs/eval/                  Số liệu mới, CSV từng query, biểu đồ
outputs/queries/               Bốn demo và các truy vấn đã xuất
outputs/database_dump.sql      SQL backup sinh bằng export_database
```

Kết quả đã chạy của phiên bản hiện tại:

| Giao thức | Top 1 | Precision@5 | Recall@5 |
|---|---:|---:|---:|
| Loại chính clip, scaler toàn CSDL | 91,25% | 77,05% | 2,42% |
| Loại cùng bản thu, scaler toàn CSDL | 72,89% | 67,44% | 2,15% |
| 5 fold tách bản thu, scaler chỉ fit train | 73,44% | 66,89% | 2,61% |

Trang **Đánh giá** có biểu đồ Precision–Recall theo K và CSV tải xuống. Recall@K chia số kết quả cùng nhạc cụ trong K hạng đầu cho tổng số file cùng nhạc cụ hợp lệ trong tập tra cứu của từng truy vấn.

Số liệu chi tiết ở [báo cáo thực nghiệm](outputs/eval/evaluation.md). Không dùng số từ báo cáo cũ để giả lập kết quả. Score `1/(1+D)` là điểm tương đồng, không phải xác suất nhạc cụ; hệ thống vẫn trả các hàng xóm âm học cho nhạc cụ chưa có trong dữ liệu.

WAV của bộ dữ liệu là PCM 16-bit. Riêng `query_processed.wav` trong ZIP kết quả được lưu dạng WAV float32 để giữ nguyên tín hiệu phân tích, tránh lượng tử hóa hoặc clipping khi người dùng tải WAV float có biên độ vượt 1 lên.

## Tài liệu cần đọc trước khi bảo vệ

- [Đối chiếu tài liệu và quyết định áp dụng](docs/reference_review.md).
- [Sơ đồ khối, ERD, chức năng và đầu vào đầu ra](docs/architecture.md).
- [Mô tả triển khai và công thức đặc trưng](docs/bao_cao_trien_khai.md).
- [Kịch bản demo và câu hỏi thường gặp](docs/demo.md).
- [Kiểm chứng bản bàn giao](docs/verification.md).
- [Kết quả thực nghiệm tính lại](outputs/eval/evaluation.md).

Hai bản đóng gói nằm trong `dist/`: `cbar_strings_source.zip` chứa source, metadata, tài liệu và số liệu nhưng không chứa WAV; `cbar_strings_complete.zip` có thêm toàn bộ WAV để chuyển máy. Cả hai loại `.env`, `.venv` và file log. Khi giải nén ở máy khác, chạy `setup.ps1` để tạo môi trường và nhập thông tin MySQL của máy đó.

Hai cặp đoạn cello có mốc thời gian chồng lấn, đã ghi trong audit. V1 giữ nguyên WAV; v2 có một đoạn harp được thay, ghi rõ trong [manifest gộp](outputs/merge_v2/merge_manifest.json). Đánh giá tách theo bản thu để kiểm soát ảnh hưởng. Tuyên bố mọi clip chỉ có một nhạc cụ cần được kiểm tra bằng nghe và đối chiếu nguồn, không thể xác nhận chỉ từ header WAV hay cosine feature. Các bản thu được cung cấp có nguồn YouTube/Internet Archive; metadata không tự chứng minh giấy phép tái phân phối. Bộ source dùng các file cục bộ, không tự phát hành bản thu lên dịch vụ công khai.

## Xử lý lỗi

`Access denied for user`: kiểm tra tài khoản trong `.env`; không đổi authentication plugin của server. `Can't connect`: bật MySQL80 và kiểm tra port. `Chưa có chỉ mục`: chạy `scripts.build_index`. `Khác cấu hình`: dùng `--rebuild`. Port 8501 đang được dùng: thêm `--server.port 8502` vào lệnh Streamlit. File âm thanh im lặng, quá ngắn, quá dài hoặc sai định dạng sẽ được báo lỗi trên giao diện.

SQL backup chỉ dùng để nhập vào database dự án **còn trống** trên máy khác; không chứa mật khẩu. Cách đơn giản nhất để tái tạo dữ liệu CSDL là chạy `build_index` từ bộ WAV đã copy.
