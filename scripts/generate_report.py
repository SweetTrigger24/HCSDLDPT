"""Generate a repository report using measured metrics and the real demo trace."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np

from src.config import ROOT,load_config,project_path,GROUP_DIMS
from src.database import FeatureDB
from src.evaluation import RETRIEVAL_METRICS


def table(headers,rows):
    lines=['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']
    lines += ['| '+' | '.join(str(v).replace('|','/') for v in row)+' |' for row in rows]
    return '\n'.join(lines)


def main():
    cfg=load_config(); db=FeatureDB(); snap=db.snapshot(); out=project_path(cfg['paths']['outputs'])
    metrics=json.loads((out/'eval/metrics.json').read_text(encoding='utf-8'))
    if metrics['index_version']!=snap.state['version']: raise ValueError('Evaluation belongs to an older index')
    traces=[]
    for p in sorted((out/'queries').glob('*/12_trace.json')):
        t=json.loads(p.read_text(encoding='utf-8'))
        if t['index_state']['version']==snap.state['version'] and t['query_name']=='violin_001.wav' and t['settings']['exclude_source']:
            traces.append((p,t))
    if not traces: raise ValueError('Run scripts.demo_query first')
    trace_path,t=traces[-1]
    audit=json.loads((out/'dataset_audit.json').read_text(encoding='utf-8'))
    sections=['# Xây dựng hệ cơ sở dữ liệu lưu trữ và tìm kiếm tiếng nhạc cụ bộ dây',
        '', 'Bản mô tả triển khai cho bài tập lớn Hệ cơ sở dữ liệu đa phương tiện. Hệ thống lưu metadata và đặc trưng âm thanh trong MySQL, nhận một file truy vấn và trả về năm file gần nhất theo nội dung. Các bảng kết quả dưới đây được sinh từ chỉ mục và thực nghiệm đã chạy, không sao chép số liệu từ báo cáo tham khảo.',
        '',f"Phiên bản chỉ mục: `{snap.state['version']}`. Cấu hình trích xuất: `{snap.state['contract']['version']}`, librosa {snap.state['contract']['librosa']}. Xem `outputs/environment.json` để kiểm tra môi trường và `outputs/eval/metrics.json` để lấy số chưa làm tròn.",
        '', '## 1 Bộ dữ liệu âm thanh',
        '',f"Bộ dữ liệu gồm {len(snap.clips)} WAV thuộc {len(audit['per_instrument'])} nhạc cụ; số file mỗi lớp: {', '.join(str(n) for n in sorted(set(audit['per_instrument'].values())))}. Tập nguồn có {audit['unique_recordings']} mã bản thu. Mỗi WAV là PCM 16 bit, mono, 22.050 Hz; thời lượng thực tế khoảng {audit['duration_range_sec'][0]:.2f}–{audit['duration_range_sec'][1]:.2f} giây. Pipeline kiểm định chấp nhận 7–10 giây theo yêu cầu cập nhật. Tổng dung lượng WAV là {audit['audio_bytes']:,} byte, tương đương {audit['audio_bytes']/2**20:.2f} MiB.",
        '', 'Nguồn thực tế theo metadata là YouTube và Internet Archive. Những nguồn RWC/Philharmonia/Freesound/URMP trong báo cáo sơ bộ là kế hoạch, không được coi là nguồn đã sử dụng trong bộ dữ liệu này. Thông tin bản thu, nghệ sĩ, kỹ thuật, thể loại và mốc cắt lưu trong metadata.csv và CSDL.', '']
    merge_manifest=out/'merge_v2/merge_manifest.json'
    if merge_manifest.exists():
        merged=json.loads(merge_manifest.read_text(encoding='utf-8'))
        interval=merged['replacement']['new_source_interval_sec']
        sections += ['',f"Corpus gộp v1 và v2, mỗi bộ {merged['v1_files']} file. WAV của hai bộ nằm chung trong 8 thư mục nhạc cụ thuộc data/audio; file và mã clip được đánh số liên tục 001–160 cho từng nhạc cụ. Bộ đầu dùng 001–080, bộ bổ sung dùng 081–160, ví dụ violin/violin_081.wav. Nguồn gốc vẫn lưu trong dataset_origin và original_clip_id. Riêng {merged['replacement']['clip_id']} được cắt lại từ bản thu gốc tại {interval[0]:.2f}–{interval[1]:.2f}s để thay đoạn gần trùng {merged['replacement'].get('similar_to_clip_id','harp_152')}. File bị thay nằm trong data/excluded, ngoài chỉ mục. Metadata gốc, đặc trưng tham khảo và script v2 ở data/provenance/v2; đặc trưng/scaler hoạt động được tính lại từ toàn bộ WAV gộp. Chi tiết ở outputs/merge_v2/merge_manifest.json và outputs/sequential_names/migration.json.",'']
    rows=[]
    for label in sorted({c['instrument'] for c in snap.clips}):
        subset=[c for c in snap.clips if c['instrument']==label]
        rows.append([label,len(subset),len({c['source_key'] for c in subset}),', '.join(sorted({c['playing_technique'] for c in subset}))])
    sections += [table(['Nhạc cụ','File','Bản thu','Kỹ thuật ghi nhận'],rows),'',
        'Các âm thanh đều xuất phát từ dao động dây, thường có tần số cơ bản và họa âm. Khác biệt về vật liệu dây, hộp cộng hưởng, âm vực và cách kích thích tạo ra khác biệt ở hình dạng phổ và đường bao biên độ. Kéo vĩ thường duy trì năng lượng; gảy dây thường có attack rồi decay. Double Bass cần xét kỹ thuật arco/pizzicato thay vì gán cùng một cơ chế cho mọi clip.',
        '', 'Bảng sau là trung bình các đặc trưng thực đo theo lớp; mô tả xu hướng của tập hiện tại, không phải hằng số vật lý của từng nhạc cụ.','']
    rows=[]
    for label in sorted({c['instrument'] for c in snap.clips}):
        idx=[i for i,c in enumerate(snap.clips) if c['instrument']==label]
        s=snap.raw['spectral'][idx].mean(axis=0); e=snap.raw['energy'][idx].mean(axis=0)
        rows.append([label,f'{s[0]:.1f}',f'{s[2]:.1f}',f'{s[4]:.1f}',f'{e[0]:.4f}',f'{e[2]:.4f}'])
    sections += [table(['Nhạc cụ','Centroid Hz','Bandwidth Hz','Rolloff Hz','ZCR','RMS'],rows),'',
        'Kiểm định tự động kiểm tra header, độ dài, năng lượng, hữu hạn, trùng byte, hash tín hiệu và khớp metadata. Kiểm tra này không chứng minh toàn bộ file chỉ có một nhạc cụ: cần nghe đối chiếu và kiểm tra nguồn. Các cảnh báo chồng thời gian theo metadata: '+ '; '.join(audit.get('warnings',[]))+'. Các đoạn cello này được giữ nguyên; đánh giá theo nguồn kiểm soát ảnh hưởng của các clip liên quan.',
        '', '## 2 Các bộ thuộc tính và giá trị thông tin','',
        'Cửa sổ Hann, n_fft=2048, hop_length=512; mỗi khung dài khoảng 92,9 ms, bước nhảy 23,2 ms. STFT dùng center=True và zero padding. Tính một STFT cho mọi đặc trưng miền tần số; RMS/ZCR tính trực tiếp từ waveform. Vector đầu ra là float32 hữu hạn, kích thước cố định.','',
        table(['Nhóm','Thành phần theo thứ tự','Chiều','Thông tin chính'],[
            ['timbre','MFCC c0–c12 mean, rồi std','26','Bao phổ và mức biến thiên âm sắc'],
            ['pitch','Chroma C..B mean','12','Lớp cao độ và cấu trúc hòa âm'],
            ['spectral','Centroid/Bandwidth/Rolloff mean+std, rồi Contrast mean 7 dải','13','Độ sáng, độ trải rộng và cấu trúc đỉnh/thung lũng'],
            ['energy','ZCR mean/std, RMS mean/std','4','Đổi dấu, mức tín hiệu và biến thiên năng lượng']]),'',
        'MFCC: phổ công suất → 128 Mel filters → log power → DCT lấy c0..c12 → mean/std theo thời gian. MFCC mô tả âm sắc nhưng còn ảnh hưởng bởi điều kiện ghi; không phải biểu diễn chỉ phụ thuộc nhạc cụ. Chroma dùng phổ công suất, 12 lớp cao độ và tuning ước lượng từ mỗi clip; trọng số thấp vì hai nhạc cụ có thể chơi cùng giai điệu.',
        '', 'Centroid = ΣfS/ΣS. Bandwidth = [Σp(f−centroid)²]^(1/2), với p=S/ΣS. Rolloff là tần số đầu tiên nơi tổng tích lũy S đạt 85% tổng S; S là phổ biên độ. Spectral Contrast chia 7 dải, lấy chênh lệch log peak/valley với quantile=0,02. Đặc trưng này bổ trợ phân biệt các phổ có hình dạng bao gần nhau.',
        '', 'ZCR là tỷ lệ đổi dấu trên mỗi khung. RMS = sqrt(mean(x²)). Mean/std dùng độ lệch chuẩn tổng thể ddof=0. RMS mean còn nhạy với mức ghi âm; ZCR/rolloff/contrast có thể nhạy nhiễu. Bốn nhóm giúp tìm cả nét giống nhau và khác nhau giữa các âm thanh, nhưng giá trị nhận diện thực tế phải kiểm tra bằng ablation.',
        '', 'Mỗi chiều được chuẩn hóa z=(x−μ)/σ; μ/σ chỉ fit từ tập tham chiếu. Query dùng lại chính tham số đã lưu; không fit lại trên từng file mới. Chiều hằng σ≤1e−12 được ánh xạ về 0. Không clip z về [0,1]. Khi đánh giá source folds, μ/σ được fit lại chỉ trên train của từng fold.',
        '', '## 3 Trích xuất và quản trị trong CSDL','',
        'Cấu trúc module và sơ đồ ERD đầy đủ nằm trong [architecture.md](architecture.md). MySQL database riêng là cbar_strings_csdldpt, dùng InnoDB/utf8mb4. Có 7 bảng nghiệp vụ và một bảng vận hành index_state.','',
        table(['Bảng','Vai trò','Số hàng hiện tại'],[[k,v,db.counts()[k]] for k,v in [
            ('audio_clips','Danh mục, nhãn, nguồn, hash và metadata'),('features','4 vector thô mỗi clip'),
            ('features_norm','4 vector Z-score mỗi clip'),('acoustic_summary','Mô tả âm học hỗ trợ thống kê'),
            ('norm_stats','Mean/std theo nhóm và chiều'),('feature_meta','Tên/thứ tự 55 chiều'),
            ('index_state','Phiên bản, cấu hình, hash dữ liệu'),('query_log','Cấu hình và kết quả truy vấn')]]),'',
        'BLOB dùng float32 little-endian; schema kiểm tra độ dài bằng dim×4. Khóa ngoại bảo đảm features_norm tham chiếu đúng vector thô. Âm thanh WAV lưu trong data/audio; CSDL lưu filename tương đối để có thể chuyển toàn project sang máy khác. meta_json giữ nguồn, nghệ sĩ, phong cách và mốc cắt; source_key là nền tảng::source_id để loại cùng bản thu.',
        '', 'Offline: kiểm định WAV/metadata → giải mã mono 22.050 Hz và khử DC → trích 4 vector → fit Z-score → ghi toàn chỉ mục trong một giao dịch. Một lỗi ghi làm rollback chỉ mục thay thế. Snapshot online được đọc ở REPEATABLE READ, mang version và fingerprint để tránh ghép vector khác phiên bản.','',
        '## 4 Hệ thống tìm kiếm tương đồng','',
        '### 4.1 Quy trình và sơ đồ khối','',
        '![Sơ đồ khối](../outputs/diagrams/architecture.png)','',
        'Đầu vào là file âm thanh mới, không cần có nhãn. Bộ giải mã kiểm tra kích thước/thời lượng, chuẩn hóa cùng pipeline offline, trích 55 số và Z-score bằng scaler của chỉ mục. NumPy tính khoảng cách với toàn bộ ứng viên trong RAM. Có thể loại tín hiệu tự khớp bằng SHA-256 hoặc loại toàn bộ clip cùng source_key nếu nguồn query đã biết.',
        '', 'Mặc định Manhattan: D_g_raw=Σ|z_q−z_i|; D_g=D_g_raw/n_g. Trọng số lần lượt timbre=0,50, pitch=0,05, spectral=0,35, energy=0,10. D_total=Σw_gD_g và similarity=1/(1+D_total). Sắp D_total tăng dần, ổn định theo thứ tự ID khi đồng điểm; trả Top 5 và lưu thêm Top 10 để kiểm tra. L2 là tùy chọn, chia √n_g. Với cosine, khoảng cách là 1−cos và divisor theo chiều bằng 1.',
        '', 'PreparedQuery cache vector và các khoảng cách nhóm; thay trọng số chỉ cộng lại và xếp hạng. QueryTrace giữ khoảng cách cả corpus cùng cờ eligible; các mục B1–B5, CLI và export dùng chung số liệu này. Similarity là điểm xếp hạng, không phải xác suất xác định đúng nhạc cụ.',
        '', '### 4.2 Minh họa số liệu trung gian','',
        'Query violin_001.wav là một clip trong bộ dữ liệu; phép demo loại toàn bộ clip cùng bản thu nguồn khỏi tập ứng viên. Đây không phải tuyên bố đã thu một file độc lập ngoài toàn bộ dữ liệu. Trace thực tế ở `'+trace_path.relative_to(ROOT).as_posix()+'`.','']
    rows=[]
    for g,j in [('timbre',0),('pitch',0),('spectral',0),('energy',0)]:
        rows.append([g,j,f"{t['query_raw'][g][j]:.6f}",f"{t['normalizer']['mean'][g][j]:.6f}",f"{t['normalizer']['std'][g][j]:.6f}",f"{t['query_normalized'][g][j]:.6f}"])
    sections += [table(['Nhóm','Chiều','x query','μ CSDL','σ CSDL','z query'],rows),'',
        'Bảng chi tiết khoảng cách với ứng viên đứng đầu:','']
    first=t['top5'][0]; parts=[r for r in t['breakdown'] if r['clip_id']==first['clip_id']]
    sections += [table(['Nhóm','D raw','Divisor','D scaled','Weight','Contribution'],[
        [r['group'],f"{r['D_raw']:.6f}",f"{r['divisor']:.2f}",f"{r['D_scaled']:.6f}",f"{r['weight']:.2f}",f"{r['contribution']:.6f}"] for r in parts]),'',
        f"Tổng đóng góp D_total={first['D_total']:.6f}; similarity=1/(1+{first['D_total']:.6f})={first['similarity']:.6f}. Các giá trị trong bảng được làm tròn; JSON lưu số dùng tính toán.",'',
        table(['Hạng','Clip','Nhạc cụ','D total','Similarity'],[[r['rank'],r['clip_id'],r['instrument'],f"{r['D_total']:.6f}",f"{r['similarity']:.6f}"] for r in t['top5']]),'',
        'Ba query OOD nằm ngoài chỉ mục: Banjo, Erhu và Ukulele. Tập ứng viên chỉ chứa 8 loại đã biết, nên kết quả là hàng xóm âm học chứ không phải nhãn nhận diện lớp mới.','']
    rows=[]
    for name,entry in metrics['ood'].items(): rows.append([name,', '.join(r['clip_id'] for r in entry['top5'])])
    sections += [table(['Query ngoài CSDL','Top 5 thực tế'],rows),'',
        '### 4.3 Đánh giá kết quả','',
        'Kết quả được tính là đúng nếu cùng nhãn nhạc cụ với truy vấn. Top 1 đo lớp của kết quả đầu. Precision@5 chia số kết quả đúng cho 5. Recall@5 chia cùng số đó cho tổng số ứng viên đúng và hợp lệ. Với 5 fold tách nguồn, mẫu số Recall chỉ đếm các file trong tập tra cứu của fold tương ứng. AP@5=Σ precision@r×relevance(r)/min(5,R), với R là số ứng viên đúng và hợp lệ. MRR@10 là nghịch đảo hạng của kết quả đúng đầu tiên trong 10 kết quả, bằng 0 nếu không tìm thấy.','']
    score_rows=[]
    for name,score in [*metrics['ablation']['proposed_l1'].items(),('strict_source_folds',metrics['strict_source_folds'])]:
        score_rows.append([name,*[f'{score[k]:.2%}' if k in score else '—' for k in RETRIEVAL_METRICS]])
    sections += [table(['Giao thức','Top 1','P@5','Recall@5','mAP@5','MRR@10'],score_rows),'',
        'LOO loại một clip nhưng vẫn cho phép các đoạn khác cùng bản thu; scaler toàn CSDL có chứa thống kê của clip query nên đây là chẩn đoán truy hồi mang tính transductive. exclude_same_recording loại ứng viên cùng nguồn nhưng scaler vẫn toàn corpus, dùng để đối chiếu số liệu báo cáo cũ. Strict source folds tách 5 fold theo bản thu, fit scaler chỉ trên train, query trên test và tìm trong train. Mỗi file xuất hiện đúng một lần ở vai trò test. Trọng số được lấy từ báo cáo đã khảo sát cùng dữ liệu, nên vẫn chưa phải một benchmark ngoài hoàn toàn độc lập.','',
        table(['Nhạc cụ','Strict Top 1','Strict P@5','Strict Recall@5'],
              [[label,f"{v['top1']:.2%}",f"{v['p5']:.2%}",f"{v['r5']:.2%}" if 'r5' in v else '—']
               for label,v in metrics['strict_source_folds']['per_class'].items()]),'']
    curve=metrics['strict_source_folds'].get('precision_recall_at_k',[])
    if curve:
        sections += ['Mỗi điểm dưới đây là trung bình Precision và Recall trên các truy vấn của 5 fold tách nguồn. K là số kết quả đầu được tính trong phép đánh giá.','',
            table(['K','Precision@K','Recall@K'],[[p['k'],f"{p['precision']:.2%}",f"{p['recall']:.2%}"] for p in curve]),'',
            '![Precision–Recall theo K](../outputs/eval/precision_recall_curve.png)','']
    sections += [
        'Nghiên cứu ablation dùng cùng hai giao thức corpus, chuẩn hóa trọng số còn lại về tổng 1 khi bỏ nhóm. Bảng đầy đủ ở outputs/eval/ablation.csv. MFCC là nhóm đơn lẻ mạnh; Chroma hoặc năng lượng dùng riêng yếu hơn. Bỏ energy có thể tăng kết quả trong dữ liệu này, cho thấy RMS/ZCR cũng mang nhiễu do điều kiện thu. Đây là gợi ý nghiên cứu, chưa đủ để đổi trọng số theo chính tập đánh giá.','',
        '![Ablation](../outputs/eval/ablation.png)','',
        '![Nhầm lẫn theo nguồn](../outputs/eval/confusion_strict_sources.png)','',
        'Chọn ngẫu nhiên 10 clip mỗi nhạc cụ với seed=42; mỗi clip sinh gain ±3dB, crop giữa 90% và nhiễu trắng SNR 25dB, tổng 320 query. Giữ file gốc trong chỉ mục để đo khả năng tìm lại.','']
    robust=metrics['robustness']
    if 'per_variant' in robust:
        sections += [table(['Biến đổi','Source Top 1','Source Top 5','Class P@5'],[[name,f"{v['source_top1']*100:.2f}%",f"{v['source_top5']*100:.2f}%",f"{v['class_p5']*100:.2f}%"] for name,v in robust['per_variant'].items()]),'',
            'Gain và crop giữ nhiều thông tin của file gốc; nhiễu trắng làm giảm mạnh khả năng tìm lại. Không trình bày kết quả perturbation như độ chính xác nhận diện bản thu chưa thấy.','']
        p=robust['performance_ms']
        sections += [table(['Công đoạn','Mean ms','P50 ms','P95 ms'],[[name,f"{v['mean']:.3f}",f"{v['p50']:.3f}",f"{v['p95']:.3f}"] for name,v in p.items()]),'',
            'Các số trên đo trích đặc trưng và lõi NumPy trên 320 biến thể sau khi khởi động; không bao gồm upload, giải mã, tải DB, Pandas QueryTrace, render hình hoặc ghi ZIP. Bước build ban đầu có chi phí JIT/cache cao hơn. Payload 2 bảng vector chỉ '+str(metrics['storage']['feature_blob_bytes'])+' byte; kích thước toàn CSDL còn có metadata, chỉ mục và log.','']
    sections += ['## 5 Demo và giới hạn','',
        'Chạy start.ps1, chọn file có sẵn hoặc upload file mới, nghe query và Top 5, mở B1–B5 rồi tải ZIP. CLI có scripts.query_cli và scripts.demo_query. Xem [demo.md](demo.md) cho kịch bản chi tiết và [README](../README.md) cho lệnh cài đặt, dựng lại, đánh giá và kiểm thử.',
        '', 'Giới hạn: đặc trưng thống kê toàn đoạn làm mất thứ tự diễn tiến; phụ thuộc âm vực, giai điệu, nghệ sĩ và điều kiện thu; nhạy nhiễu; chưa có bộ phân loại OOD; số nguồn còn hạn chế theo từng lớp; tính đơn nhạc cụ và giấy phép bản thu cần kiểm tra riêng. Các đoạn cùng nguồn và chồng lấn phải được khai báo trong đánh giá.',
        '', 'Hướng phát triển có thể thử onset strength, contrast std, đại lượng năng lượng bất biến gain, khử nhiễu, embedding âm thanh và chỉ mục ANN. Cần thiết kế validation theo bản thu và một tập test ngoài trước khi chọn cấu hình. Không gán kết quả nghiên cứu 66 chiều hoặc mô hình khác cho baseline 55 chiều hiện tại.',
        '', '## Tài liệu kỹ thuật','',
        '- Báo cáo sơ bộ và báo cáo hoàn chỉnh do người học cung cấp: docs/references. Thiết kế tham khảo CBIR ảnh: xem reference_review.md.',
        '- [librosa spectral bandwidth](https://librosa.org/doc/0.11.0/generated/librosa.feature.spectral_bandwidth.html): định nghĩa phổ chuẩn hóa và norm=True. API thực thi được đối chiếu thêm bằng kiểm thử trực tiếp với phiên bản đã cài.',
        '- [librosa chroma STFT](https://librosa.org/doc/0.11.0/generated/librosa.feature.chroma_stft.html): đầu vào phổ công suất và 12 lớp cao độ.',
        '- [MySQL Connector transaction](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlconnection-start-transaction.html): giao dịch và consistent snapshot.',
        '- [Streamlit caching](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data): cache kết quả và nạp lại theo tham số.'
    ]
    path=ROOT/'docs/bao_cao_trien_khai.md'; path.write_text('\n'.join(sections)+'\n',encoding='utf-8');print(path)


if __name__=='__main__':main()
