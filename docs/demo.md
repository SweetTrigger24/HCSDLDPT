# Hướng dẫn trình diễn và bảo vệ

## Chuẩn bị

Chạy MySQL80, mở PowerShell tại thư mục project và chạy `start.ps1`. Giao diện mặc định tại http://127.0.0.1:8501. Nếu port bị chiếm, dùng `.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502`. Chuẩn bị tai nghe hoặc loa để nghe query và kết quả.

Chạy `python -m scripts.verify_index` qua Python trong `.venv`. Giới thiệu đủ 1.280 file/8 loại, thời lượng khoảng 7,5–9,5s, mỗi mẫu có nguồn và kỹ thuật biểu diễn. Giải thích yêu cầu mới là 7–10s, không dùng khoảng 5–7s trong báo cáo sơ bộ.

## Demo tìm trong nhóm đã biết

Chọn **Mẫu trong CSDL**, **Violin**, `violin_001`, rồi bấm tìm kiếm. Đây là một mẫu có trong bộ 1.280; mặc định **Loại chính file truy vấn** bỏ chính clip đó, còn các đoạn khác cùng bản thu vẫn có thể là ứng viên. Không gọi mẫu này là một file thu mới ngoài toàn bộ dữ liệu.

Nếu cần minh họa phép truy vấn loại toàn bộ bản thu cùng nguồn như trong báo cáo, chạy bằng CLI:

```powershell
.\.venv\Scripts\python.exe -m scripts.query_cli --audio data/audio/violin/violin_001.wav --exclude-source
```

Nghe query rồi nghe 2–3 kết quả. Trong lần chạy đã kiểm chứng, Top 5 gồm violin_009, violin_014, violin_021, violin_022 và violin_011. Khi thay đổi trọng số hoặc độ đo, thứ tự có thể thay đổi.

Mở năm bước:

1. **B1:** waveform, phổ STFT, thời lượng, tần số lấy mẫu và năng lượng. Tiền xử lý không kéo dài mẫu ngắn bằng cách lặp hoặc thêm im lặng.
2. **B2:** 4 nhóm đặc trưng; MFCC 26, Chroma 12, spectral 13, energy 4. Các đường cong là kết quả trích từ query thực tế.
3. **B3:** vector thô, μ/σ của CSDL, z của query. Chọn một chiều centroid để minh họa `(x−μ)/σ`.
4. **B4:** chọn hạng 1, đọc D_raw, divisor, D_scaled, weight và contribution. Cộng 4 contribution để được D_total; thế vào `1/(1+D_total)`.
5. **B5:** bảng Top 10 và cột đóng góp Top 5. Chuẩn bị gói ZIP và tải xuống. Trong ZIP có JSON đủ vector để tính lại thứ hạng.

Đổi trọng số Chroma từ 0,05 lên 0,20, giảm MFCC từ 0,50 xuống 0,35 để tổng vẫn là 1. Giải thích vì sao cao độ giống nhau không đồng nghĩa cùng nhạc cụ. Cache giúp không phải trích đặc trưng lại khi chỉ đổi trọng số.

## Demo nhạc cụ chưa có trong chỉ mục

Chọn **Tải âm thanh**, tải một file WAV trong `data/eval_external/` rồi bấm tìm kiếm.

- Erhu: kết quả hiện tại thiên về viola/violin; nghe đối chiếu nhóm kéo vĩ.
- Banjo: các kết quả hiện tại thiên về guitar cổ điển; nghe so sánh âm gảy và decay.
- Ukulele: có mandolin/guitar/harp và một viola; dùng ca này để nói rõ giới hạn của đặc trưng mức thấp.

Đây là tìm kiếm tương đồng với query từ lớp mới; hệ thống không gán được nhãn Erhu/Banjo/Ukulele từ 8 nhãn đã biết và không có bộ phát hiện OOD được hiệu chỉnh. Điểm similarity không phải xác suất đúng.

Để trình diễn đầu vào thuộc loại đã có nhưng là bản thu mới đối với chỉ mục, dùng phép thử source-fold trong mục Đánh giá, hoặc tải một đoạn độc tấu 7–10s tự thu lên. Không cần thêm query mới vào CSDL trước khi tìm.

## Đánh giá

Mở trang **Đánh giá** và trình bày ba giao thức. P@5 cao hơn trong phép LOO, nơi các đoạn cùng bản thu vẫn có thể xuất hiện trong tập ứng viên. Chế độ 5 fold tách nguồn đạt Top 1 khoảng 73,44%, Precision@5 khoảng 66,89% và Recall@5 khoảng 2,61%. Dùng điểm K=5 trên biểu đồ Precision–Recall để giải thích rằng Recall chia số file đúng tìm được cho tổng số file cùng nhạc cụ trong tập tra cứu của fold tương ứng.

Cho xem ablation và ma trận nhầm lẫn. Phép thử 320 query biến đổi cho thấy ±3dB và crop dễ hơn nhiễu trắng 25dB. Chỉ số tìm lại file gốc không được gọi là khả năng tổng quát hóa trên người chơi mới.

## Một số câu hỏi có thể gặp

**Tại sao 22.050 Hz?** Nyquist 11.025 Hz bao phủ phần lớn thông tin cơ bản/họa âm cần dùng trong baseline này và giảm chi phí. Đây là lựa chọn thực nghiệm, không chứng minh tối ưu tuyệt đối.

**Tại sao cần Z-score?** Các chiều Hz có số lớn hơn ZCR/RMS; chuẩn hóa tránh thang đo lấn át. Scaler query phải dùng tham số của chỉ mục.

**Tại sao chia khoảng cách theo số chiều?** L1 chia n; L2 chia √n để nhóm nhiều chiều không tự động có khoảng cách lớn hơn chỉ vì dài hơn. Việc này không thay thế lựa chọn trọng số.

**Dữ liệu có độc lập hoàn toàn không?** Có nhiều clip cùng bản thu; hai cặp cello còn chồng lấn. Vì vậy có thêm đánh giá tách theo source_key. Trọng số đã lấy từ báo cáo khảo sát cùng dữ liệu, nên vẫn cần một tập test ngoài độc lập để kết luận rộng hơn.

**MySQL làm gì nếu khoảng cách tính trong NumPy?** MySQL quản lý metadata, vector, scaler, ràng buộc toàn vẹn và lịch sử. Với 1.280 file, tải snapshot RAM và tính chính xác thuận tiện để minh họa. Khi quy mô lớn hơn có thể nghiên cứu chỉ mục ANN.

**Tại sao không dùng mô hình deep learning?** Baseline 55 đặc trưng đủ giải thích từng chiều và phép tính theo yêu cầu môn học. Chưa có thực nghiệm đối chứng để tuyên bố deep learning tốt hơn trên bộ này.

**Có thể chỉ dựa vào MFCC không?** Ablation cho biết mức đóng góp thực tế. MFCC là nhóm mạnh, nhưng phổ và các nhóm khác bổ trợ; xem CSV số đo thay vì chỉ suy luận từ lý thuyết.
