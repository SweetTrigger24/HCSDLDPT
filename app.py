"""Local Streamlit demo for content-based retrieval of string instrument audio."""
from __future__ import annotations
import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from src.config import load_config,project_path,fingerprint,GROUP_DIMS
from src.database import FeatureDB
from src.extract_all import extract_all
from src.preprocess import load_audio
from src.similarity import prepare_query,rank_prepared
from src.viz.intermediate import create_figures,vector_table,export_all,figure_png

st.set_page_config(page_title='String Atlas · Tìm tiếng nhạc cụ',page_icon='🎻',layout='wide')
st.markdown('''<style>
 .block-container{max-width:1450px;padding-top:4rem;padding-bottom:3rem}
 h1,h2,h3{font-family:Georgia,serif;font-weight:500!important;letter-spacing:-.02em}
 h1{font-size:3rem!important}
 [data-testid="stMetric"]{background:#f1ede4;padding:1rem 1.3rem;border-radius:10px}
 [data-testid="stSidebar"]{border-right:1px solid #e4dfd5}
 [data-testid="stAudio"]{margin-bottom:.5rem}
 .small-label{color:#8c704e;font-size:.8rem;letter-spacing:.1em}
</style>''',unsafe_allow_html=True)

LABELS={'violin':'Violin','viola':'Viola','cello':'Cello','double_bass':'Double Bass',
        'classical_guitar':'Guitar cổ điển','steel_string_acoustic_guitar':'Guitar dây thép',
        'harp':'Harp','mandolin':'Mandolin'}
GROUP_LABELS={'timbre':'Âm sắc · MFCC','pitch':'Cao độ · Chroma','spectral':'Phổ tần số','energy':'Năng lượng · ZCR/RMS'}


@st.cache_resource(max_entries=2)
def cached_snapshot(version: str,backend: str):
    return FeatureDB(backend).snapshot()


@st.cache_data(max_entries=12,show_spinner=False)
def cached_extract(content: bytes,contract: str):
    cfg=load_config()
    return extract_all(load_audio(content,cfg),cfg)


@st.cache_data(max_entries=12,show_spinner=False)
def cached_prepared(content: bytes,contract: str,version: str,backend: str,metric: str):
    extraction=cached_extract(content,contract)
    return prepare_query(extraction,cached_snapshot(version,backend),metric)


def dataset_view(snapshot):
    st.header('Bộ sưu tập âm thanh')
    st.write(f'{len(snapshot.clips):,} đoạn âm thanh trong bộ dữ liệu; xem nguồn bản thu và nghe từng mẫu để kiểm tra nội dung.')
    rows=[]
    for c in snapshot.clips:
        rows.append({'clip_id':c['clip_id'],'Nhạc cụ':LABELS.get(c['instrument'],c['instrument']),
            'Bộ dữ liệu':c['metadata'].get('dataset_origin','v1').upper(),
            'Nhóm':c['group_type'],'Kỹ thuật':c['playing_technique'],'Thời lượng (s)':c['duration_sec'],
            'Bản thu':c['metadata'].get('source_title',''),'Nghệ sĩ':c['metadata'].get('performer',''),
            'source_key':c['source_key']})
    frame=pd.DataFrame(rows)
    st.bar_chart(frame['Nhạc cụ'].value_counts(),color='#ad6832')
    labels=st.multiselect('Lọc nhạc cụ',sorted(frame['Nhạc cụ'].unique()))
    if labels: frame=frame[frame['Nhạc cụ'].isin(labels)]
    st.dataframe(frame,hide_index=True,width='stretch')
    st.download_button('Tải danh mục CSV',frame.to_csv(index=False).encode('utf-8-sig'),'audio_catalog.csv','text/csv')


def evaluation_view(snapshot,cfg):
    st.header('Đánh giá truy hồi')
    output_root=project_path(cfg['paths']['outputs'])
    if os.getenv('DB_BACKEND','mysql')=='sqlite': output_root=output_root/'sqlite'
    out=output_root/'eval'
    path=out/'metrics.json'
    if not path.exists():
        st.info('Chưa có kết quả thực nghiệm. Chạy: python -m scripts.run_eval'); return
    results=json.loads(path.read_text(encoding='utf-8'))
    if results['index_version']!=snapshot.state['version']:
        st.warning('Kết quả dưới đây thuộc phiên bản chỉ mục cũ. Hãy chạy lại đánh giá.')
    strict=results['strict_source_folds']
    labels={'top1':'Top 1','p5':'Precision@5','r5':'Recall@5','map5':'mAP@5','mrr10':'MRR@10'}
    rows=[]
    for name,score in [*results['ablation']['proposed_l1'].items(),('strict_source_folds',strict)]:
        rows.append({'Giao thức':name,**{label:f'{score[key]:.2%}' if key in score else '—'
                                       for key,label in labels.items()}})
    st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
    st.info('Strict source folds: bản thu test không xuất hiện trong chỉ mục ứng viên; tham số Z-score chỉ fit trên train từng fold. Hai giao thức còn lại dùng scaler toàn CSDL để đối chiếu báo cáo.')
    if strict.get('precision_recall_at_k'):
        st.subheader('Precision–Recall theo K')
        st.caption('Precision đo tỷ lệ đúng trong các kết quả trả về. Recall đo tỷ lệ đã tìm trong số file cùng nhạc cụ ở tập tra cứu của từng fold.')
        chart=out/'precision_recall_curve.png'
        if chart.exists(): st.image(str(chart),width=720)
        curve=pd.DataFrame(strict['precision_recall_at_k'])
        display=curve.rename(columns={'k':'K','precision':'Precision@K','recall':'Recall@K'})
        st.dataframe(display.style.format({'Precision@K':'{:.2%}','Recall@K':'{:.2%}'}),hide_index=True,width='stretch')
        st.download_button('Tải Precision–Recall CSV',curve.to_csv(index=False).encode('utf-8-sig'),
                           'precision_recall_at_k.csv','text/csv')
    else:
        st.caption('Chạy lại python -m scripts.run_eval để bổ sung Recall và biểu đồ Precision–Recall.')
    cols=st.columns(2)
    for col,name in zip(cols,['ablation.png','confusion_strict_sources.png']):
        if (out/name).exists(): col.image(str(out/name),width='stretch')
    robust=results.get('robustness',{})
    if 'per_variant' in robust:
        st.subheader('Tìm lại file gốc sau biến đổi')
        frame=pd.DataFrame(robust['per_variant']).T
        st.dataframe(frame.style.format('{:.2%}'),width='stretch')
        st.caption('Phép thử này giữ file gốc trong chỉ mục; mục đích đo độ bền với thay đổi tín hiệu.')
    st.download_button('Tải toàn bộ số liệu JSON',path.read_bytes(),'metrics.json','application/json')
    st.caption('Nhạc cụ ngoài CSDL được kiểm tra định tính bằng nghe đối chiếu; similarity không phải xác suất nhạc cụ hoặc bộ phát hiện nhạc cụ lạ.')


def architecture_view(snapshot):
    st.header('Từ âm thanh đến kết quả')
    st.write('Luồng offline trích đặc trưng của toàn bộ dữ liệu rồi lưu trong MySQL. Luồng online dùng cùng mã xử lý để biến một file mới thành vector, chuẩn hóa và so sánh với các vector đã lưu.')
    st.graphviz_chart('''digraph { rankdir=LR; node[shape=box,style="rounded,filled",fillcolor="#f1ede4",fontname="Arial"];
      audio[label="CORPUS_COUNT WAV\n7–10 giây"]; features[label="STFT + 4 nhóm\n55 đặc trưng"];
      db[label="MySQL\nVector + Metadata + Z-score"]; query[label="File truy vấn mới"];
      qfeatures[label="Cùng pipeline trích xuất"]; norm[label="Z-score từ CSDL"];
      distance[label="Khoảng cách theo nhóm\nTổng có trọng số"]; result[label="Top 5 + Audio\nCSV / PNG / JSON / ZIP"];
      audio -> features -> db; query -> qfeatures -> norm -> distance -> result; db -> norm; db -> distance;
    }'''.replace('CORPUS_COUNT',str(len(snapshot.clips))))
    st.latex(r'D_g=\frac{1}{n_g}\sum_j|z_{q,j}-z_{i,j}|,\quad D=\sum_g w_gD_g,\quad S=\frac{1}{1+D}')
    st.write('Bốn nhóm gồm MFCC 26 chiều, Chroma 12 chiều, phổ 13 chiều và ZCR/RMS 4 chiều.')
    st.caption('Âm thanh WAV nằm trong data/audio; CSDL lưu đường dẫn tương đối và vector float32 little-endian, không nhúng WAV vào BLOB đặc trưng.')


def search_view(snapshot,cfg,db):
    with st.sidebar:
        st.subheader('Cách so sánh')
        weights={g:st.slider(GROUP_LABELS[g],0.0,1.0,float(cfg['search']['weights'][g]),.05,key='w_'+g) for g in GROUP_DIMS}
        total=sum(weights.values()); st.caption(f'Tổng trọng số: {total:.2f} / 1,00')
        metric=st.selectbox('Độ đo',['manhattan','euclidean','cosine'],format_func=lambda x:{'manhattan':'Manhattan · L1','euclidean':'Euclid · L2','cosine':'Cosine'}[x])
        scale=st.selectbox('Cân thang nhóm',['dimension','median','none'],format_func=lambda x:{'dimension':'Theo số chiều','median':'Theo trung vị ứng viên','none':'Không cân thang'}[x])
        exclude_self=st.checkbox('Loại chính file truy vấn',value=True)
    content=None; name=''; source_key=None
    with st.container():
        st.subheader('Chọn âm thanh truy vấn')
        mode=st.radio('Nguồn truy vấn',['Tải âm thanh','Mẫu trong CSDL'],horizontal=True,label_visibility='collapsed')
        if mode=='Tải âm thanh':
            upload=st.file_uploader('WAV, MP3, FLAC hoặc OGG',type=['wav','mp3','flac','ogg'])
            st.caption('Khuyến nghị 7–10 giây, một nhạc cụ; hỗ trợ query 1–60 giây, tối đa 32 MB.')
            if upload: content=upload.getvalue(); name=upload.name
        elif mode=='Mẫu trong CSDL':
            label=st.selectbox('Nhạc cụ',list(LABELS),format_func=LABELS.get)
            clips=[c for c in snapshot.clips if c['instrument']==label]
            selected=st.selectbox('Đoạn âm thanh',clips,format_func=lambda c:f"{c['clip_id']} · {c['metadata'].get('source_title','')}")
            content=(project_path(cfg['dataset']['audio_dir'])/selected['filename']).read_bytes()
            name=selected['clip_id']+'.wav'; source_key=selected['source_key']
            st.caption(f"{selected['metadata'].get('performer','')} · {selected['duration_sec']:.2f}s · {selected['playing_technique']}")
        if content:
            mime={'.wav':'audio/wav','.mp3':'audio/mpeg','.flac':'audio/flac','.ogg':'audio/ogg'}.get(Path(name).suffix.lower(),'audio/wav')
            st.audio(content,format=mime)
        if st.button('Tìm 5 âm thanh tương đồng',type='primary',disabled=not content,width='stretch'):
            st.session_state['active_query']={'content':content,'name':name,'source_key':source_key}
            st.session_state.pop('exported_query',None)
            st.session_state.pop('last_logged',None)
    if 'active_query' not in st.session_state: return
    if not np.isclose(total,1.0,atol=1e-6):
        st.warning('Điều chỉnh bốn trọng số để tổng bằng 1,00.'); return
    active=st.session_state['active_query']
    try:
        with st.spinner('Đang phân tích và so sánh âm thanh…'):
            prepared=cached_prepared(active['content'],fingerprint(cfg),snapshot.state['version'],db.backend,metric)
            trace=rank_prepared(prepared,snapshot,weights=weights,scale=scale,exclude_self=exclude_self,
                exclude_source=False,query_source_key=active['source_key'],query_name=active['name'])
    except Exception as exc:
        st.error(f'Không thể xử lý truy vấn: {exc}'); return
    st.divider(); st.subheader('Kết quả gần nhất')
    st.caption(f"Truy vấn: {trace.query_name} · {trace.extraction.audio.info['duration_sec']:.2f}s · {trace.settings['eligible_count']} ứng viên hợp lệ")
    if len(trace.top5)<5: st.warning(f'Chỉ có {len(trace.top5)} ứng viên sau khi lọc.')
    for col,row in zip(st.columns(5),trace.top5):
        with col:
            st.markdown(f"<div class='small-label'>HẠNG {row['rank']:02d} · {row['clip_id']}</div>",unsafe_allow_html=True)
            st.markdown(f"### {LABELS.get(row['instrument'],row['instrument'])}")
            st.metric('Tương đồng',f"{row['similarity']:.4f}",delta=None)
            st.audio(str(project_path(cfg['dataset']['audio_dir'])/row['filename']))
            st.caption(row['comment']); st.caption(row['performer'])
    signature=json.dumps({'index':trace.index_version,'hash':trace.extraction.audio.sha256,'settings':trace.settings},sort_keys=True)
    if st.session_state.get('last_logged')!=signature:
        try: db.log_query(trace); st.session_state['last_logged']=signature
        except Exception as exc: st.warning(f'Đã tìm kiếm nhưng không ghi được lịch sử: {exc}')
    st.subheader('Theo dõi quá trình truy vấn')
    tabs=st.tabs(['B1 · Tiền xử lý','B2 · Đặc trưng','B3 · Z-score','B4 · Khoảng cách','B5 · Xếp hạng'])
    figs=create_figures(trace,cfg)
    try:
        with tabs[0]:
            st.dataframe(pd.DataFrame([trace.extraction.audio.info]),hide_index=True,width='stretch')
            st.pyplot(figs['01_preprocess']); st.download_button('Tải biểu đồ tín hiệu',figure_png(figs['01_preprocess']),'01_preprocess.png','image/png')
        with tabs[1]:
            for tab,g,num in zip(st.tabs([GROUP_LABELS[g] for g in GROUP_DIMS]),GROUP_DIMS,['02','03','04','05']):
                with tab:
                    st.pyplot(figs[f'{num}_{g}'])
                    frame=vector_table(trace,snapshot); frame=frame[frame.group==g][['feature','raw']]
                    st.dataframe(frame,hide_index=True,width='stretch')
                    st.download_button('Tải CSV đặc trưng',frame.to_csv(index=False).encode('utf-8-sig'),f'{g}.csv','text/csv',key='download_'+g)
        with tabs[2]:
            st.latex(r'z_j=(x_j-\mu_j)/\sigma_j')
            st.caption('μ và σ được lưu từ CSDL. Chiều có σ=0 được đặt thành 0; không fit lại trên query.')
            st.pyplot(figs['06_vectors']); vectors=vector_table(trace,snapshot)
            st.dataframe(vectors,hide_index=True,width='stretch')
            st.download_button('Tải 55 chiều và tham số Z-score',vectors.to_csv(index=False).encode('utf-8-sig'),'vectors.csv','text/csv')
        with tabs[3]:
            if trace.top5:
                selected=st.selectbox('Xem phép tính của ứng viên',[r['clip_id'] for r in trace.top5])
                detail=trace.breakdown[trace.breakdown.clip_id==selected]
                st.dataframe(detail,hide_index=True,width='stretch')
                candidate=next(r for r in trace.top5 if r['clip_id']==selected)
                st.write(f"Tổng đóng góp = {detail.contribution.sum():.6f}; similarity = 1 / (1 + {candidate['D_total']:.6f}) = {candidate['similarity']:.6f}")
                st.caption('L1: raw_sum=Σ|Δz|, D_raw=raw_sum. L2: raw_sum=ΣΔz², D_raw=√raw_sum. Cosine: D_raw=1−cos. Cột divisor là hệ số cân thang thực tế.')
            st.pyplot(figs['08_distance_distribution'])
            st.download_button('Tải khoảng cách mọi ứng viên',trace.distances.to_csv(index=False).encode('utf-8-sig'),'all_distances.csv','text/csv')
        with tabs[4]:
            ranking=pd.DataFrame(trace.top10).drop(columns=['comment','source_key','group_type'],errors='ignore')
            st.dataframe(ranking,hide_index=True,width='stretch')
            st.pyplot(figs['11_contributions'])
            st.download_button('Tải Top 10 CSV',ranking.to_csv(index=False).encode('utf-8-sig'),'top10.csv','text/csv')
    finally:
        for fig in figs.values(): plt.close(fig)
    if st.button('Chuẩn bị gói kết quả đầy đủ (.zip)'):
        with st.spinner('Đang xuất audio, CSV, PNG và trace JSON…'):
            _,archive=export_all(trace,snapshot,cfg)
            st.session_state['exported_query']=(signature,str(archive))
    exported=st.session_state.get('exported_query')
    if exported and exported[0]==signature:
        path=Path(exported[1]); st.download_button('Tải gói kết quả ZIP',path.read_bytes(),path.name,'application/zip',type='primary')


def main():
    cfg=load_config(); db=FeatureDB()
    try:
        version=db.version(); snapshot=cached_snapshot(version,db.backend); snapshot.compatible(cfg)
    except Exception as exc:
        st.title('String Atlas'); st.error(f'Chưa thể đọc chỉ mục: {exc}')
        st.code('.\\.venv\\Scripts\\python.exe -m scripts.build_index',language='powershell'); return
    with st.sidebar:
        st.markdown('### STRING ATLAS')
        st.caption('Kho âm thanh nhạc cụ bộ dây')
        page=st.radio('Không gian làm việc',['Tìm kiếm','Bộ dữ liệu','Đánh giá','Kiến trúc'],label_visibility='collapsed')
        st.divider()
        if st.button('Nạp lại chỉ mục'):
            cached_snapshot.clear(); cached_prepared.clear(); st.rerun()
        st.caption(f"MySQL · {snapshot.state['version'][:8]}" if db.backend=='mysql' else 'SQLite · demo độc lập')
    if page=='Tìm kiếm': search_view(snapshot,cfg,db)
    elif page=='Bộ dữ liệu': dataset_view(snapshot)
    elif page=='Đánh giá': evaluation_view(snapshot,cfg)
    else: architecture_view(snapshot)


if __name__=='__main__': main()
