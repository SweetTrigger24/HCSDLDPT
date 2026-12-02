"""Static figures and portable evidence bundles from a single QueryTrace."""
from __future__ import annotations
from datetime import datetime
import io
import json
from pathlib import Path
import uuid
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import soundfile as sf

from src.config import GROUP_DIMS, project_path
from src.extract_all import feature_names

plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,
                     "axes.spines.right":False,"figure.dpi":120,"font.size":10})
COLORS = ["#b5733b", "#78a99c", "#546d87", "#cba853"]


def create_figures(trace, cfg: dict) -> dict:
    frames, audio = trace.extraction.frames, trace.extraction.audio
    hop=cfg['audio']['hop_length']; sr=audio.sample_rate
    t=np.arange(frames['magnitude_db'].shape[1])*hop/sr
    figs={}
    fig,axs=plt.subplots(2,1,figsize=(10,6),layout='constrained')
    stride=max(1,len(audio.samples)//20000)
    axs[0].plot(np.arange(0,len(audio.samples),stride)/sr,audio.samples[::stride],color=COLORS[0],lw=.5)
    axs[0].set(title='Tín hiệu sau tiền xử lý',xlabel='Thời gian (s)',ylabel='Biên độ')
    im=axs[1].imshow(frames['magnitude_db'],origin='lower',aspect='auto',
        extent=[0,t[-1],0,sr/2],vmin=-80,vmax=0,cmap='magma')
    axs[1].set(title='STFT spectrogram',xlabel='Thời gian (s)',ylabel='Tần số (Hz)')
    fig.colorbar(im,ax=axs[1],label='dB so với đỉnh'); figs['01_preprocess']=fig
    for key,title,ylabel in [('mfcc','MFCC theo khung','Hệ số c0–c12'),('chroma','Chromagram','Lớp cao độ')]:
        fig,ax=plt.subplots(figsize=(10,3.8),layout='constrained')
        im=ax.imshow(frames[key],origin='lower',aspect='auto',extent=[0,t[-1],-.5,frames[key].shape[0]-.5],cmap='viridis')
        ax.set(title=title,xlabel='Thời gian (s)',ylabel=ylabel)
        if key=='chroma': ax.set_yticks(range(12),['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'])
        fig.colorbar(im,ax=ax); figs['02_timbre' if key=='mfcc' else '03_pitch']=fig
    fig,axs=plt.subplots(2,1,figsize=(10,6),layout='constrained')
    for key in ['centroid','bandwidth','rolloff']:
        axs[0].plot(t,frames[key].ravel(),label=key,lw=1)
    axs[0].set(title='Đặc trưng phổ biên độ',xlabel='Thời gian (s)',ylabel='Hz'); axs[0].legend()
    im=axs[1].imshow(frames['contrast'],aspect='auto',origin='lower',extent=[0,t[-1],-.5,6.5],cmap='magma')
    axs[1].set(title='Spectral contrast',xlabel='Thời gian (s)',ylabel='Dải tần'); fig.colorbar(im,ax=axs[1],label='dB')
    figs['04_spectral']=fig
    fig,axs=plt.subplots(2,1,figsize=(10,5),layout='constrained')
    for ax,key in zip(axs,['zcr','rms']):
        values=frames[key].ravel(); ax.plot(np.arange(len(values))*hop/sr,values,color=COLORS[0])
        ax.set(title=key.upper(),xlabel='Thời gian (s)',ylabel='Tỷ lệ' if key=='zcr' else 'Biên độ hiệu dụng')
    figs['05_energy']=fig
    fig,axs=plt.subplots(2,1,figsize=(10,5),layout='constrained')
    for ax,values,title in [(axs[0],trace.extraction.vectors,'Vector thô — đơn vị khác nhau'),(axs[1],trace.query_normalized,'Z-score — cùng hệ quy chiếu CSDL')]:
        offset=0
        for (g,d),color in zip(GROUP_DIMS.items(),COLORS):
            ax.bar(np.arange(offset,offset+d),values[g],color=color,label=g); offset+=d
        ax.set(title=title,xlabel='Chỉ số vector nhóm nối (0–54)',ylabel='Giá trị'); ax.legend(ncol=4,fontsize=8)
    figs['06_vectors']=fig
    fig,ax=plt.subplots(figsize=(9,3.5),layout='constrained')
    eligible=trace.distances[trace.distances.eligible]
    ax.hist(eligible.D_total,bins=32,color=COLORS[2],alpha=.8)
    for row in trace.top5: ax.axvline(row['D_total'],color=COLORS[0],alpha=.6,lw=1)
    ax.set(title='Phân bố khoảng cách của tập ứng viên hợp lệ',xlabel='D_total',ylabel='Số file'); figs['08_distance_distribution']=fig
    fig,ax=plt.subplots(figsize=(10,3.8),layout='constrained'); bottom=np.zeros(len(trace.top5))
    for (g,_),color in zip(GROUP_DIMS.items(),COLORS):
        vals=np.array([r[f'contribution_{g}'] for r in trace.top5])
        ax.bar([r['clip_id'] for r in trace.top5],vals,bottom=bottom,label=g,color=color); bottom+=vals
    ax.set(title='Đóng góp khoảng cách Top 5',xlabel='Ứng viên',ylabel='Đóng góp có trọng số'); ax.legend(ncol=4)
    figs['11_contributions']=fig
    return figs


def vector_table(trace, snapshot) -> pd.DataFrame:
    rows=[]
    for g,names in feature_names().items():
        for j,name in enumerate(names):
            rows.append({'group':g,'dim_index':j,'feature':name,
                'raw':float(trace.extraction.vectors[g][j]),'mean_db':float(snapshot.scaler.mean[g][j]),
                'std_db':float(snapshot.scaler.std[g][j]),'z_query':float(trace.query_normalized[g][j])})
    return pd.DataFrame(rows)


def trace_payload(trace, snapshot, cfg) -> dict:
    return {'query_name':trace.query_name,'query_sha256':trace.extraction.audio.sha256,
        'audio':trace.extraction.audio.info,'index_state':snapshot.state,'settings':trace.settings,
        'feature_names':feature_names(),'query_raw':{g:v.tolist() for g,v in trace.extraction.vectors.items()},
        'query_normalized':{g:v.tolist() for g,v in trace.query_normalized.items()},
        'normalizer':{'mean':{g:v.tolist() for g,v in snapshot.scaler.mean.items()},
                      'std':{g:v.tolist() for g,v in snapshot.scaler.std.items()}},
        'candidate_raw':{g:v.tolist() for g,v in snapshot.raw.items()},
        'candidate_normalized':{g:v.tolist() for g,v in snapshot.normalized.items()},
        'distances':trace.distances.to_dict(orient='records'),'breakdown':trace.breakdown.to_dict(orient='records'),
        'top5':trace.top5,'top10':trace.top10,'extraction_ms':trace.extraction.elapsed_ms,
        'ranking_ms':trace.search_ms,'export_audio_subtype':'FLOAT',
        'note':'Similarity=1/(1+D_total) là điểm tương đồng, không phải xác suất nhận diện.'}


def export_all(trace, snapshot, cfg: dict, destination: Path | None = None) -> tuple[Path,Path]:
    """Save plots, 55-dimensional vectors, every candidate distance, audio and a ZIP."""
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    out=destination or project_path(cfg['paths']['outputs'])/'queries'/f'{stamp}_{uuid.uuid4().hex[:8]}'
    out.mkdir(parents=True,exist_ok=False)
    figs=create_figures(trace,cfg)
    try:
        for name,fig in figs.items(): fig.savefig(out/f'{name}.png',dpi=150)
    finally:
        for fig in figs.values(): plt.close(fig)
    pd.DataFrame([trace.extraction.audio.info]).to_csv(out/'01_audio_info.csv',index=False,encoding='utf-8-sig')
    vectors=vector_table(trace,snapshot); vectors.to_csv(out/'06_vectors.csv',index=False,encoding='utf-8-sig')
    for g,num in [('timbre','02'),('pitch','03'),('spectral','04'),('energy','05')]:
        vectors[vectors.group==g].to_csv(out/f'{num}_{g}_values.csv',index=False,encoding='utf-8-sig')
    trace.breakdown.to_csv(out/'07_distance_breakdown.csv',index=False,encoding='utf-8-sig')
    trace.distances.to_csv(out/'08_all_distances.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(trace.top10).to_csv(out/'09_ranking_top10.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(trace.top5).to_csv(out/'10_top5.csv',index=False,encoding='utf-8-sig')
    payload=trace_payload(trace,snapshot,cfg)
    (out/'12_trace.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    # Preserve the float32 signal actually used for extraction, including peaks > 1.
    # PCM_16 would quantize it and can clip otherwise valid float WAV uploads.
    sf.write(out/'query_processed.wav',trace.extraction.audio.samples,trace.extraction.audio.sample_rate,subtype='FLOAT')
    audio_root=project_path(cfg['dataset']['audio_dir'])
    import shutil
    for row in trace.top5:
        shutil.copy2(audio_root/row['filename'],out/f"top{row['rank']}_{row['clip_id']}.wav")
    (out/'README.txt').write_text('Dùng 12_trace.json để tính lại toàn bộ khoảng cách. Các vector candidate và thứ tự dòng trùng với distances. Nhóm spectral gồm centroid/bandwidth/rolloff mean+std rồi contrast mean 7 dải. Xếp tăng D_total, giảm similarity; loại các dòng eligible=false. query_processed.wav lưu FLOAT 32-bit để giữ đúng tín hiệu đã dùng trích đặc trưng. WAV gốc trong bộ dữ liệu vẫn là PCM_16.\n',encoding='utf-8')
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()): z.write(p,p.name)
    return out,archive


def figure_png(fig) -> bytes:
    stream=io.BytesIO(); fig.savefig(stream,format='png',dpi=140); return stream.getvalue()
