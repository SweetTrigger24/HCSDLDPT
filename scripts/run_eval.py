"""Reproduce corpus retrieval, source-held-out folds, ablation, OOD and robustness."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import json
import time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from src.config import load_config,project_path,GROUP_DIMS
from src.database import FeatureDB
from src.evaluation import RETRIEVAL_METRICS,corpus_evaluation,strict_source_folds
from src.extract_all import extract_all
from src.preprocess import load_audio,prepare_samples
from src.similarity import search,group_distance,dimension_divisor


def robustness(snapshot,cfg,per_class:int):
    rng=np.random.default_rng(cfg['evaluation']['seed']); clips=snapshot.clips
    selected=[]
    for label in sorted({c['instrument'] for c in clips}):
        indices=[i for i,c in enumerate(clips) if c['instrument']==label]
        selected.extend(rng.choice(indices,size=min(per_class,len(indices)),replace=False).tolist())
    rows=[]; root=project_path(cfg['dataset']['audio_dir']); weights=cfg['search']['weights']; rank_times=[]; extract_times=[]
    for n,i in enumerate(selected):
        audio=load_audio(root/clips[i]['filename'],cfg); y=audio.samples; power=np.mean(y.astype(float)**2)
        noise=rng.normal(0,np.sqrt(power/10**(cfg['evaluation']['snr_db']/10)),len(y)).astype(np.float32)
        variants={'gain_plus_3db':y*10**(3/20),'gain_minus_3db':y*10**(-3/20),
            'crop_middle_90pct':y[int(.05*len(y)):int(.95*len(y))],'white_noise_25db':y+noise}
        for kind,variant in variants.items():
            extraction=extract_all(prepare_samples(variant,audio.sample_rate,cfg),cfg); extract_times.append(extraction.elapsed_ms)
            q=snapshot.scaler.transform(extraction.vectors); start=time.perf_counter(); total=np.zeros(len(clips))
            for g,d in GROUP_DIMS.items(): total+=weights[g]*group_distance(q[g],snapshot.normalized[g],'manhattan')[0]/d
            order=np.argsort(total,kind='stable'); rank_times.append((time.perf_counter()-start)*1000)
            found=np.flatnonzero(order==i); source_rank=int(found[0])+1
            rows.append({'query_clip':clips[i]['clip_id'],'instrument':clips[i]['instrument'],'variant':kind,
                'source_rank':source_rank,'source_top1':float(source_rank==1),'source_top5':float(source_rank<=5),
                'source_mrr':1/source_rank,'class_p5':float(np.mean([clips[j]['instrument']==clips[i]['instrument'] for j in order[:5]]))})
        if (n+1)%10==0: print(f'Robustness {n+1}/{len(selected)} nguồn',flush=True)
    frame=pd.DataFrame(rows)
    cols=['source_top1','source_top5','source_mrr','class_p5']
    summary={'n_queries':len(frame),'per_variant':frame.groupby('variant')[cols].mean().to_dict(orient='index'),
        'overall':{c:float(frame[c].mean()) for c in cols},'seed':cfg['evaluation']['seed'],
        'note':'Retrieval of the original file: the source clip deliberately remains in the candidate index; this is not a held-out generalization score.',
        'performance_ms':{name:{'mean':float(np.mean(v)),'p50':float(np.median(v)),'p95':float(np.percentile(v,95))} for name,v in [('extract',extract_times),('rank_numpy',rank_times)]}}
    return summary,frame


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--backend',choices=['mysql','sqlite'])
    p.add_argument('--quick',action='store_true',help='Skip robustness; retain corpus, ablation, strict folds and OOD')
    p.add_argument('--perturb-per-class',type=int); args=p.parse_args()
    cfg=load_config(); db=FeatureDB(args.backend); snap=db.snapshot(); snap.compatible(cfg)
    output_root=project_path(cfg['paths']['outputs'])
    if db.backend=='sqlite': output_root=output_root/'sqlite'
    out=output_root/'eval'; out.mkdir(parents=True,exist_ok=True)
    proposed=cfg['search']['weights']; equal={g:.25 for g in GROUP_DIMS}
    configs={'proposed_l1':(proposed,'manhattan',True),'proposed_l2':(proposed,'euclidean',True),
             'equal_l1':(equal,'manhattan',True),'raw_l2':(proposed,'euclidean',False)}
    for g in GROUP_DIMS:
        configs['only_'+g]=({k:float(k==g) for k in GROUP_DIMS},'manhattan',True)
        remaining={k:(0.0 if k==g else proposed[k]/(1-proposed[g])) for k in GROUP_DIMS}
        configs['without_'+g]=(remaining,'manhattan',True)
    result={'generated_at_utc':datetime.now(timezone.utc).isoformat(),'index_version':snap.state['version'],
        'units':'Fractions 0..1; multiply by 100 for percent.','configuration':cfg['search'],
        'protocols':{'loo':'Remove query clip only; scaler is the fixed corpus scaler, a transductive retrieval diagnostic.',
                     'exclude_same_recording':'Remove all candidates from the query recording; scaler still references full corpus.',
                     'strict_source_folds':'Disjoint source recordings, scaler fit on training partition only.'},'ablation':{}}
    ablation_rows=[]
    for name,(weights,metric,zscore) in configs.items():
        scores,details=corpus_evaluation(snap,weights,metric,use_zscore=zscore)
        result['ablation'][name]=scores
        for mode,score in scores.items():
            ablation_rows.append({'configuration':name,'protocol':mode,**{k:score[k] for k in RETRIEVAL_METRICS}})
            if name=='proposed_l1': details[mode].to_csv(out/f'{mode}_queries.csv',index=False,encoding='utf-8-sig')
        print(name,{mode:round(score['p5']*100,2) for mode,score in scores.items()},flush=True)
    result['strict_source_folds'],fold_rows=strict_source_folds(snap,cfg,proposed)
    fold_rows.to_csv(out/'strict_source_fold_queries.csv',index=False,encoding='utf-8-sig')
    curve = pd.DataFrame(result['strict_source_folds']['precision_recall_at_k'])
    curve.to_csv(out/'precision_recall_at_k.csv',index=False,encoding='utf-8-sig')
    result['ood']={}
    for path in sorted(project_path(cfg['dataset']['external_dir']).glob('*.wav')):
        audio=load_audio(path,cfg)
        if any(c['sha256']==audio.sha256 for c in snap.clips): raise AssertionError('OOD clip accidentally indexed')
        trace=search(extract_all(audio,cfg),snap,cfg,query_name=path.name)
        result['ood'][path.name]={'audio':audio.info,'top5':trace.top5,
            'note':'Qualitative acoustic-neighbor demo. No closed-set accuracy or unknown-class detection claimed.'}
    per_class=args.perturb_per_class if args.perturb_per_class is not None else cfg['evaluation']['perturb_per_class']
    if not args.quick:
        if per_class<1: raise ValueError('perturb-per-class must be positive')
        result['robustness'],robust_rows=robustness(snap,cfg,per_class)
        robust_rows.to_csv(out/'robustness_queries.csv',index=False,encoding='utf-8-sig')
    else: result['robustness']={'skipped':True,'reason':'--quick'}
    result['storage']={'audio_bytes':snap.state['audio_bytes'],'feature_blob_bytes':len(snap.clips)*55*4*2,
        'scope':'Feature payload only, excluding indexes, metadata, DB engine overhead and query logs.'}
    result['build_performance']=snap.state['extraction_ms']
    ablation=pd.DataFrame(ablation_rows); ablation.to_csv(out/'ablation.csv',index=False,encoding='utf-8-sig')
    (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    fig,ax=plt.subplots(figsize=(11,5),layout='constrained')
    pivot=ablation.pivot(index='configuration',columns='protocol',values='p5')*100
    pivot.plot.barh(ax=ax,color=['#5a8176','#b57c4b']); ax.set(xlabel='Precision@5 (%)',ylabel='',title='So sánh cấu hình truy hồi'); fig.savefig(out/'ablation.png',dpi=160); plt.close(fig)
    s=result['strict_source_folds']; cm=np.array(s['confusion_top5']); labels=s['confusion_labels']
    fig,ax=plt.subplots(figsize=(10,7),layout='constrained'); im=ax.imshow(cm,cmap='YlOrBr')
    ax.set_xticks(range(len(labels)),labels,rotation=50,ha='right'); ax.set_yticks(range(len(labels)),labels)
    ax.set(title='Top 5 theo lớp — bản thu nguồn chưa thấy, scaler train-only',xlabel='Lớp kết quả',ylabel='Lớp truy vấn')
    for i in range(len(labels)):
        for j in range(len(labels)): ax.text(j,i,str(cm[i,j]),ha='center',va='center',fontsize=8)
    fig.colorbar(im,ax=ax,label='Số lượt xuất hiện'); fig.savefig(out/'confusion_strict_sources.png',dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 4.5), layout='constrained')
    ax.plot(curve.recall * 100, curve.precision * 100, '-o', color='#28736e', linewidth=2)
    for point in curve.itertuples():
        ax.annotate(f'K={point.k}', (point.recall * 100, point.precision * 100),
                    xytext=(6, 7), textcoords='offset points', fontsize=9)
    ax.set(xlim=(0, 100), ylim=(0, 100), xlabel='Recall (%)', ylabel='Precision (%)',
           title='Precision–Recall theo K trên 5 fold tách nguồn')
    ax.grid(alpha=.25)
    fig.savefig(out/'precision_recall_curve.png',dpi=160)
    plt.close(fig)
    lines=['# Kết quả thực nghiệm sinh từ mã nguồn','',f"Index `{snap.state['version']}`. {len(snap.clips)} file; số liệu tính lại từ WAV, không nhập từ báo cáo có sẵn.",'',
        '| Giao thức | Top 1 | P@5 | Recall@5 | mAP@5 | MRR@10 |','|---|---:|---:|---:|---:|---:|']
    primary=result['ablation']['proposed_l1']
    for name,score in [*primary.items(),('strict_source_folds',result['strict_source_folds'])]:
        lines.append('| '+name+' | '+' | '.join(f'{score[k]*100:.2f}%' for k in RETRIEVAL_METRICS)+' |')
    lines+=['','LOO và exclude_same_recording dùng scaler toàn CSDL để đối chiếu báo cáo. Strict source folds dùng scaler chỉ fit trên tập train từng fold và phù hợp hơn để mô tả khả năng tổng quát hóa. Trọng số lấy từ báo cáo đã xem dữ liệu, vì vậy strict folds vẫn chưa phải tập kiểm thử ngoài hoàn toàn độc lập.',
        '', 'AP@5 = tổng precision tại hạng relevant / min(5, số mẫu relevant hợp lệ). MRR@10 bằng 0 nếu không có relevant trong 10 kết quả đầu. P@5 đo cùng nhãn nhạc cụ, không phải thước đo cảm nhận âm nhạc tuyệt đối.',
        '', 'Recall@K là số kết quả cùng nhạc cụ trong K hạng đầu chia cho tổng số ứng viên cùng nhạc cụ hợp lệ của truy vấn. Precision@K là tỷ lệ đúng trong số kết quả đã lấy. Mỗi điểm là trung bình trên các truy vấn. Với 5 fold, mẫu số Recall chỉ đếm trong tập tra cứu của fold tương ứng. Truy vấn có 0 ứng viên đúng được quy ước Recall bằng 0.',
        '', '| K | Precision@K | Recall@K |', '|---:|---:|---:|']
    lines += [f'| {pt.k} | {pt.precision*100:.2f}% | {pt.recall*100:.2f}% |' for pt in curve.itertuples()]
    lines += ['', '![Precision–Recall theo K](precision_recall_curve.png)',
        '', 'Các ca nhầm lẫn cần nghe đối chiếu; tương quan MFCC/phổ không đủ chứng minh nguyên nhân vật lý hay nội dung độc tấu của toàn bộ mẫu. OOD chỉ minh họa tìm hàng xóm âm học, không xác định nhãn nhạc cụ chưa học.',
        '', 'Xem metrics.json, precision_recall_at_k.csv và các CSV theo từng query để kiểm chứng. Robustness giữ file gốc trong chỉ mục, đo khả năng tìm lại sau biến đổi. Thời gian tùy CPU, cache và tải hệ thống.']
    if not args.quick:
        lines+=['','| Biến đổi | Tìm lại gốc Top 1 | Tìm lại gốc Top 5 | Class P@5 |','|---|---:|---:|---:|']
        for name,v in result['robustness']['per_variant'].items(): lines.append(f"| {name} | {v['source_top1']*100:.2f}% | {v['source_top5']*100:.2f}% | {v['class_p5']*100:.2f}% |")
    (out/'evaluation.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('STRICT SOURCE FOLDS',json.dumps({k:s[k] for k in RETRIEVAL_METRICS})); print('Saved',out)


if __name__=='__main__': main()
