# Đối chiếu project String Atlas với slide của giảng viên

Ghi chú phiên bản: các số đo và bảng đối chiếu dưới đây ghi lại lần rà soát corpus v1 gồm 640 file. Corpus đang hoạt động đã gộp v2 thành 1.280 file và thay một đoạn harp gần trùng. Số liệu hiện hành nằm trong [báo cáo triển khai](bao_cao_trien_khai.md), [kết quả thực nghiệm](../outputs/eval/evaluation.md) và [manifest gộp](../outputs/merge_v2/merge_manifest.json). Các nhận xét về thuật ngữ và giao thức đánh giá vẫn áp dụng.

## 1 Kết luận

Project đi đúng hướng của môn Hệ cơ sở dữ liệu đa phương tiện và đáp ứng phần cốt lõi của đề tài tìm kiếm tiếng nhạc cụ bộ dây: có dữ liệu âm thanh, metadata, trích đặc trưng, lưu trữ quan hệ, tìm tương đồng Top 5, minh họa trung gian và đánh giá. Có thể giữ kiến trúc và bộ source hiện tại làm nền tảng demo.

Trước khi chốt báo cáo, nên bổ sung Recall và diễn giải chính xác các đại lượng âm học; trình bày rõ cơ chế tìm kiếm hiện tại là quét vector chính xác trong RAM. Cũng cần chuẩn bị một query độc lập thuộc lớp đã biết để demo đầu vào mới, bên cạnh các query Banjo/Erhu/Ukulele ngoài 8 lớp.

Đây là đánh giá từ tài liệu được cung cấp và source hiện tại, không phải một rubric chấm điểm mới. Một kỹ thuật được trình bày trong bài giảng không tự động trở thành yêu cầu phải triển khai. Đề bài cụ thể của giảng viên vẫn là căn cứ xác định phạm vi.

Đợt đối chiếu này không thay thuật toán, schema, dữ liệu hoặc giao diện của project. Recall được tính bổ sung thành tài liệu/CSV riêng để kiểm tra; chưa được tích hợp vào `run_eval.py` hoặc trang Đánh giá.

## 2 Phạm vi tài liệu

ZIP được cung cấp có 12 PDF, tổng 398 trang. Đã kiểm kê toàn bộ bộ slide và đọc kỹ các phần liên quan trực tiếp đến dữ liệu âm thanh, lưu trữ, metadata, không gian vector, chỉ số đa chiều và đánh giá truy hồi. Các công thức và sơ đồ chính được kiểm tra thêm trên ảnh render của trang PDF.

Số trang trong tài liệu này là **trang PDF đếm từ 1**. Một số bộ slide có số chân trang khác số trang PDF; ví dụ trang PDF 12 của bài âm thanh có chân trang 13.

| Mã | Tài liệu gốc được lưu trong project | Phần dùng để đối chiếu |
|---|---|---|
| S1 | [Bài 1 Giới thiệu](<references/teacher_slides/Bai 1 - Gioi thieu.pdf>) | Tr. 4–5: đánh giá và bài tập lớn; tr. 14–29: lưu trữ và truy hồi; tr. 43–51: hiệu năng, Precision, Recall và đánh giá người dùng |
| S2 | [Bài 2 Các loại dữ liệu đa phương tiện](<references/teacher_slides/Bai 2 - Cac loai du lieu DPT.pdf>) | Tr. 22–34: âm thanh, ADSR, số hóa, Nyquist, metadata kỹ thuật, đặc trưng thời gian/tần số |
| S3 | [Nén dữ liệu đa phương tiện](<references/teacher_slides/3- Nen du lieu DPT.pdf>) | Tr. 3–18: lượng tử hóa, nén âm thanh và MPEG audio |
| S4 | [Kiến trúc hệ CSDL đa phương tiện](<references/teacher_slides/4 - Kien truc he CSDL DPT.pdf>) | Tr. 2–5: lựa chọn kiến trúc theo ứng dụng; tr. 14–17: client-server |
| S5 | [Mô hình hóa dữ liệu đa phương tiện](<references/teacher_slides/5 - Mo hinh hoa du lieu DPT.pdf>) | Tr. 2–7: mô hình hóa, quan hệ, hướng đối tượng và thuộc tính |
| S6 | [Siêu dữ liệu và CSDL đa phương tiện](<references/teacher_slides/6 - Sieu du lieu va CSDL DPT.pdf>) | Tr. 2–8: khoảng cách cảm nhận/ngữ nghĩa; tr. 17–19: metadata âm thanh theo thời gian |
| S7 | [Cấu trúc dữ liệu đa chiều](<references/teacher_slides/7 - Cau truc du lieu da chieu.pdf>) | Tr. 8–20: k-d tree và NN/k-NN; tr. 49–62: R-tree |
| S8 | [Truy vấn không gian vector và phân cụm](<references/teacher_slides/8 - Truy van khong gian vecto va phan cum.pdf>) | Tr. 2–6: vector, cosine và xếp hạng; tr. 10–13: phản hồi; tr. 17: L1/L2; tr. 25–27: K-means/truy vấn cụm |
| S9 | [Dữ liệu văn bản và Boolean](<references/teacher_slides/9 - Du lieu van ban va Boolean.pdf>) | Đối chiếu nguyên lý đặc trưng/chỉ số/truy hồi; không áp dụng inverted file văn bản cho waveform |
| S10 | [Chỉ số hóa và truy vấn dữ liệu âm thanh](<references/teacher_slides/10 - Chi so hoa va truy van du lieu am thanh.pdf>) | Tr. 4–15: thuộc tính âm thanh; tr. 17–22: phân loại, vector và phân đoạn; tr. 27–29: truy vấn âm nhạc |
| S11 | [Chỉ số hóa và truy vấn dữ liệu ảnh](<references/teacher_slides/11 - Chi so hoa va truy van du lieu anh.pdf>) | Đối chiếu nguyên lý dùng đặc trưng mức thấp và khoảng cách; không chuyển nguyên đặc trưng ảnh sang âm thanh |
| S12 | [Chỉ số hóa và truy vấn dữ liệu video](<references/teacher_slides/12 - Chi so hoa va truy van du lieu video.pdf>) | Tham khảo phân đoạn và mô tả theo thời gian; không phải chức năng bắt buộc của đề tài âm thanh |

Inventory và SHA-256 các PDF ở [source_inventory.json](../outputs/lecture_review/source_inventory.json).

## 3 Những phần đã phù hợp

| Nội dung trong slide | Project hiện tại | Nhận xét |
|---|---|---|
| S1 tr. 5: thu thập dữ liệu, trích metadata, quản lý lưu trữ và truy vấn | 640 WAV, metadata CSV, MySQL và Top 5 | Phù hợp phạm vi bài tập lớn |
| S1 tr. 18: dữ liệu gốc + metadata + đặc trưng dẫn xuất | WAV ở filesystem; bảng `audio_clips`, `features`, `features_norm`, `norm_stats` | Phù hợp cách tổ chức lai; WAV không bắt buộc phải nhúng trong BLOB SQL |
| S1 tr. 24–28: offline/online dùng cùng cách xử lý đối tượng | Cùng gọi `load_audio()` và `extract_all()` | Phù hợp; giúp query và dữ liệu tham chiếu có cùng biểu diễn |
| S2 tr. 26–29: lấy mẫu, lượng tử hóa, metadata kỹ thuật | WAV PCM_16, mono, 22.050 Hz; metadata có sample rate/channels/bit depth | Phù hợp; cần giải thích giới hạn Nyquist 11.025 Hz |
| S10 tr. 5, 7: thuộc tính miền thời gian | ZCR, RMS mean/std và đường cong theo khung | Có liên hệ rõ; RMS khác mean-square energy, xem phần 4 |
| S10 tr. 10–15: Fourier/STFT, phổ và spectrogram | STFT Hann, centroid, bandwidth, rolloff, contrast và hình phổ | Phù hợp hướng xử lý miền tần số; một số định nghĩa cần gọi chính xác |
| S10 tr. 19, 27–29: tìm âm nhạc lấy mẫu dựa trên vector thuộc tính | Bốn nhóm 55 chiều; so sánh và xếp hạng | Phù hợp trực tiếp với bài âm thanh |
| S8 tr. 6, 17: cosine, L1, L2 và thứ tự tương đồng | Có Manhattan, Euclid, cosine, tổng trọng số và similarity | Phù hợp; chia nhóm/cân thang là lựa chọn thiết kế bổ sung |
| S4 tr. 2–3, 14: kiến trúc tùy ứng dụng và client-server | Browser → Streamlit → xử lý Python/MySQL/filesystem | Đủ cho demo cục bộ; không cần hệ phân tán chỉ vì slide có giới thiệu |
| S6 tr. 17–19: metadata âm thanh và nhãn thời gian | source_id, source_title, performer, technique, start_sec/end_sec được giữ trong metadata | Có khả năng truy xuất nguồn của clip |
| S1 tr. 44–45: effectiveness và efficiency | P@5/mAP/MRR, thời gian trích xuất, lõi truy vấn và dung lượng payload | Đã có hai nhóm đánh giá; cần ghi rõ phạm vi phép đo thời gian |
| Đề bài riêng yêu cầu Top 5 và giá trị trung gian | `QueryTrace`, B1–B5, CSV/PNG/JSON/WAV/ZIP | Phần minh họa đủ rõ để trình diễn phép tính |

Các vị trí source chính: [extract_all.py](../src/extract_all.py), [database.py](../src/database.py), [normalizer.py](../src/normalizer.py), [similarity.py](../src/similarity.py), [evaluation.py](../src/evaluation.py), [schema.sql](../db/schema.sql).

## 4 Các điểm cần chỉnh hoặc giải thích trước khi bảo vệ

### 4.1 Bổ sung Recall bên cạnh Precision

**Mức ưu tiên: cao để bám sát phần đánh giá trong slide.** S1 tr. 49 đưa Precision và Recall; tr. 50 nhấn mạnh cần xem cả hai. Code hiện tính Top 1, Precision@5, mAP@5 và MRR@10, nhưng chưa xuất Recall@5.

Với một query, đặt `h` là số kết quả cùng nhãn nhạc cụ trong Top 5, `R` là tổng số file cùng nhãn còn hợp lệ trong tập ứng viên:

```text
Precision@5 = h / 5
Recall@5    = h / R

ca = h
fa = 5 - h
fd = R - h
cd = N_hop_le - R - fa
```

Đây là cách ánh xạ về `ca/fa/fd/cd` trong slide khi định nghĩa relevant bằng cùng nhãn nhạc cụ. Với OOD chưa có nhãn trong CSDL, không áp dụng cách chấm cùng lớp này; cần đánh giá định tính hoặc nhãn liên quan do người nghe xác định.

Đã tính bổ sung từ các CSV theo từng query của cấu hình mặc định đang lưu, không sửa thứ hạng:

| Giao thức | Precision@5 | Recall@5 trung bình | Số relevant hợp lệ mỗi query |
|---|---:|---:|---:|
| LOO, loại chính clip | 79,31% | 5,02% | 79 |
| Loại toàn bộ cùng bản thu | 64,75% | 4,28% | 72–78 |
| 5 fold theo nguồn, scaler chỉ fit train | 64,72% | 5,06% | 63–67 |

Recall@5 thấp là hệ quả cần giải thích của Top 5: trong LOO có 79 file relevant nên Recall@5 tối đa chỉ là `5/79 = 6,33%`, kể cả khi cả năm kết quả đều đúng. Nó không có nghĩa hệ thống chỉ xác định đúng nhạc cụ 5%. Khi muốn trình bày khả năng phủ dữ liệu, nên thêm bảng/đường Precision–Recall theo nhiều k, chẳng hạn 5/10/20/50, trong phần đánh giá riêng; đầu ra demo vẫn giữ 5 file theo đề.

File bổ sung nằm trong [outputs/lecture_review](../outputs/lecture_review), gồm [recall_summary.json](../outputs/lecture_review/recall_summary.json) và ba CSV có cột `hits5`, `recall5`. Bước triển khai tiếp theo là tích hợp phép đo vào `score_rankings()`, các bảng tổng hợp, trang Đánh giá và báo cáo nếu muốn sử dụng chính thức.

### 4.2 Phân biệt định nghĩa băng thông

**Mức ưu tiên: cao về diễn giải, không phải lỗi tính toán của thư viện.** S10 tr. 12 mô tả bandwidth bằng hiệu tần số cao nhất và thấp nhất của các thành phần phổ vượt ngưỡng. Code dùng `librosa.feature.spectral_bandwidth(..., p=2, norm=True)`, tức độ phân tán của phổ quanh centroid:

```text
p_k = S_k / sum(S)
centroid = sum(f_k * p_k)
spectral_bandwidth = sqrt(sum(p_k * (f_k - centroid)^2))
```

Hai đại lượng đều có đơn vị Hz nhưng không phải cùng định nghĩa. Công thức trong báo cáo triển khai hiện đã phù hợp với code. Cần thêm một câu nêu đây là **spectral bandwidth theo moment phổ**, thay vì nói là cài đúng công thức bandwidth dải tần trong slide. Nếu bổ sung bandwidth theo slide, phải xác định rõ ngưỡng/mức nền và không thay lặng lẽ hai chiều hiện có rồi giữ nguyên các số đánh giá cũ.

### 4.3 Phân biệt RMS với năng lượng trung bình

S10 tr. 7 dùng `E = mean(x²)`. Code dùng `RMS = sqrt(mean(x²))` trên mỗi khung rồi lấy mean/std theo thời gian.

Trên cùng một khung, `E_t = RMS_t²`. Tuy nhiên `mean(E_t)` không bằng `mean(RMS_t)²` nói chung. Khi trình bày, gọi đúng là RMS và thống kê RMS; không gọi trực tiếp `rms_mean` là mean-square energy trong slide. Có thể bổ sung đường cong/bảng `E_t` để minh họa mà vẫn giữ vector xếp hạng 55 chiều.

ZCR cũng cần nêu quy ước cài đặt: librosa có cách xử lý mẫu bằng 0 và đệm biên. Có kiểm thử đối chiếu lời gọi thư viện, nhưng không nên tuyên bố mọi quy ước tại biên/zero đều trùng ký hiệu `sgn(0)=0` trên slide.

### 4.4 Chroma không phải phép đo tần số cơ bản

S10 tr. 13–14 giới thiệu harmonicity và pitch liên quan tới tần số cơ bản. Nhóm `pitch` của project hiện chứa Chroma 12 lớp nốt, gộp thông tin qua các quãng tám. Nó không trực tiếp trả ra `f0` theo Hz và không giữ đầy đủ diễn tiến giai điệu theo thời gian.

Nên mô tả nhóm này là **lớp cao độ/hòa âm Chroma**. Spectral Contrast là một đặc trưng về peak/valley của phổ, không đồng nhất với một phép đo harmonicity như tỉ lệ harmonic/noise. Muốn thêm f0 cần cân nhắc dữ liệu có hợp âm hoặc nhiều dây cùng vang; không nên mặc định toàn bộ guitar/harp đều là tín hiệu đơn âm.

MFCC và Chroma là lựa chọn đặc trưng của dự án. Cần trình bày giá trị thông tin và nguồn phương pháp, thay vì nói mọi đặc trưng này đều là danh sách giảng viên yêu cầu phải cài.

### 4.5 Gọi đúng cơ chế chỉ số hóa và tìm kiếm

**Mức ưu tiên: cao về giải thích kiến trúc.** S7 tr. 8–20 giới thiệu k-d tree và NN/k-NN, tr. 49–62 giới thiệu R-tree. Project hiện lưu tập đặc trưng và các SQL index cho trường metadata; khi tìm tương đồng, code nạp toàn bộ vector vào RAM và tính khoảng cách với mọi ứng viên.

Cách gọi chính xác: **tìm Top 5 bằng quét tuyến tính chính xác trên không gian vector**. Phần tính khoảng cách có độ phức tạp theo số ứng viên × số chiều; `argsort` tiếp tục xếp hạng toàn bộ ứng viên. Không mô tả MySQL B-tree trên instrument/source_key như một chỉ mục láng giềng gần nhất cho 55 chiều.

Với 640 file, có thể bảo vệ lựa chọn này bằng số đo và tính tái lập. Bài tập cụ thể được cung cấp không ghi bắt buộc k-d tree/R-tree/K-means. Nếu muốn tăng phần chỉ số hóa, có thể làm một nhánh đối chứng sau, nhưng phải chứng minh cùng phép đo/cùng kết quả Top 5 và đo thời gian thay vì mặc định cây luôn nhanh hơn.

Cân thang nhóm và Z-score là hai bước riêng. S8 tr. 6 minh họa chuẩn hóa cosine; project không được gọi Z-score hoặc chia số chiều là chính công thức cosine đó. Với L1, chia từng nhóm cho số chiều rồi cộng trọng số là lựa chọn thiết kế bổ sung và cần kiểm chứng bằng thực nghiệm.

### 4.6 Chuẩn bị query mới thật sự cho demo

Đề bài riêng yêu cầu đầu vào mới thuộc loại đã có và chưa có trong dữ liệu. Project nhận được hai trường hợp qua mục **Tải âm thanh**, dù nút chọn OOD riêng đã được bỏ theo yêu cầu giao diện.

Hiện đã có ba WAV OOD trong `data/eval_external/`. Nên chuẩn bị thêm một đoạn violin/cello/guitar 7–10s từ bản thu độc lập ngoài toàn bộ 640 file để demo trường hợp lớp đã biết. Chọn một clip trong CSDL rồi bật loại self là phép thử nội bộ, không phải bằng chứng query độc lập ngoài toàn bộ corpus. Source folds là đánh giá query chưa thấy đối với tập train của từng fold, nhưng không biến clip đó thành một bản thu ngoài toàn bộ bộ dữ liệu.

Không cần khôi phục nút OOD hoặc ô lọc cùng nguồn trên UI để đáp ứng yêu cầu: file OOD vẫn upload được, còn phép đánh giá loại cùng nguồn vẫn có ở CLI/evaluation.

### 4.7 Làm rõ dữ liệu gốc, chất lượng và thời gian xử lý

Theo S1 tr. 18 và S2 tr. 28, cần giữ dữ liệu và mô tả nguồn. Trong project, WAV 22.050 Hz là các clip đã chuẩn hóa dùng cho bài tập, không tự động là bản master chất lượng gốc của Internet. WAV không nén không khôi phục thông tin đã mất nếu nguồn trước đó là AAC/MP3. Cần giữ source_id, nghệ sĩ và mốc cắt; nếu có file nguồn chất lượng cao thì lưu riêng.

Header, hash và vector không chứng minh mọi clip chỉ có một nhạc cụ. Hai cặp cello chồng thời gian đã được ghi nhận: cello_005/cello_006 là 3,41s; cello_008/cello_009 là 5,32s theo metadata. Giữ công khai cảnh báo và đánh giá theo bản thu. Trước bảo vệ nên nghe kiểm tra mẫu theo lớp, các ca nhầm và các đoạn có cảnh báo; đây là việc kiểm tra nội dung cần thực hiện thêm, không phải kết quả đã được tự động xác nhận.

Các số thời gian NumPy trong báo cáo không bao gồm toàn bộ upload, giải mã, tải DB, tạo DataFrame, vẽ hình và xuất ZIP. S1 tr. 44–45 phân biệt chất lượng kết quả với hiệu năng hệ thống; vì vậy cần tách latency lõi tìm kiếm và thời gian đầu cuối khi trình bày.

## 5 Những bổ sung hữu ích nhưng chưa bắt buộc

| Bổ sung | Liên hệ bài giảng | Lợi ích dự kiến cần kiểm chứng |
|---|---|---|
| Silence ratio và khoảng lặng dài nhất | S10 tr. 5, 8–9 | Kiểm định dữ liệu và giải thích tiêu chí chọn clip |
| E theo khung, attack/decay hoặc onset | S10 tr. 7; S2 tr. 23 | Minh họa kéo vĩ/gảy dây rõ hơn mean/std của RMS |
| f0/harmonicity phù hợp tín hiệu | S10 tr. 13–14 | Thêm thông tin âm học ngoài Chroma; cần xử lý trường hợp đa âm |
| Một nhánh chỉ số k-NN có benchmark | S7 tr. 18–20 | Đối chứng với quét toàn bộ; chưa có bằng chứng tốc độ sẽ tốt hơn trên bộ 640 file |
| Phản hồi liên quan từ người nghe | S8 tr. 10–13; S1 tr. 51 | Đánh giá/điều chỉnh theo cảm nhận; đổi slider thủ công chưa phải học phản hồi tự động |
| Một tập nguồn/nghệ sĩ ngoài độc lập | S1 tr. 46, 51 | Kiểm chứng sau khi chọn đặc trưng/trọng số; hạn chế ảnh hưởng của việc đã xem cùng corpus |

Không cần triển khai ASR, HMM, mô hình video, inverted file văn bản, OODB, hệ phân tán hoặc tất cả các cây trong bài giảng cho một đề tài nhạc cụ bộ dây chỉ vì các kỹ thuật đó có mặt trong bộ slide.

## 6 Bám đề bài riêng đến mức nào

| Mục đề bài | Đánh giá hiện tại |
|---|---|
| 1 Tối thiểu 500 file; độ dài phù hợp; mô tả nhạc cụ | Đủ 640 file, 8 lớp, 7,5–9,5s. Nội dung độc tấu cần nghe đối chiếu; chồng lấn đã khai báo |
| 2 Bộ đặc trưng tìm giống và khác | Đủ một baseline 55d có nhiều nhóm; cần diễn giải chính xác RMS/BW/Chroma và giá trị thông tin |
| 3 Trích rút và hệ CSDL quản trị | Có pipeline thống nhất, MySQL, ràng buộc, snapshot/scaler/version và kiểm chứng |
| 4 Top 5 với query mới đã biết/chưa biết | Chức năng có; nên thêm minh chứng demo query độc lập thuộc lớp đã biết |
| 4a Sơ đồ và module | Có sơ đồ khối/ERD, mapping và tài liệu module |
| 4b Giá trị trung gian | Có B1–B5, vector, chuẩn hóa, đóng góp khoảng cách và trace để tính lại |
| 4c Đánh giá | Đã có corpus/source folds/ablation/robustness; cần tích hợp thêm Recall để bám slide |
| 5 Demo | Có giao diện và CLI; cần luyện giải thích quy trình và thuật ngữ |

S1 tr. 4 ghi demo cá nhân chiếm 60% theo slide được cung cấp. Vì vậy cần ưu tiên khả năng giải thích vì sao chọn đặc trưng, dữ liệu đi đâu, khoảng cách tính thế nào và chỉ số đánh giá có ý nghĩa gì. Chỉnh giao diện không thay thế phần hiểu và giải thích hệ thống.

## 7 Thứ tự nên hoàn thiện tiếp

1. Tích hợp Recall@5 vào code đánh giá, CSV/JSON, trang Đánh giá và báo cáo; ghi đúng tập relevant hợp lệ từng giao thức.
2. Bổ sung đoạn phân biệt RMS/E, bandwidth dải tần/moment phổ, Chroma/f0 và chỉ mục metadata/quét vector.
3. Chuẩn bị một WAV độc lập thuộc nhạc cụ đã có; giữ các WAV OOD để upload khi demo; nghe kiểm tra các ca dữ liệu đáng chú ý.
4. Thống nhất một cấu hình vận hành và các số liệu tương ứng. Trọng số mặc định hiện trong file cấu hình vẫn là 0,50/0,05/0,35/0,10; không lấy số của một preset khác rồi gắn cho cấu hình này.
5. Nếu còn thời gian mới làm chỉ số đa chiều, thêm đặc trưng hoặc phản hồi liên quan. Mỗi thay đổi biểu diễn cần dựng lại và đánh giá lại.

Các bổ sung ở trên không đòi hỏi viết lại toàn bộ project. Phần cần ưu tiên là hoàn thiện bằng chứng đánh giá và cách diễn giải để khớp nội dung môn học.
