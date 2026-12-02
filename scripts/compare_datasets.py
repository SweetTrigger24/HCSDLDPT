"""Compare audio datasets from WAV, with source-separated and fixed-query experiments.

This command writes analysis artifacts only; it never changes data/audio or MySQL.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import correlate
from sklearn.model_selection import StratifiedGroupKFold

from scripts.check_dataset import inspect_dataset
from src.config import GROUP_DIMS,fingerprint,load_config,project_path
from src.database import Snapshot
from src.evaluation import corpus_evaluation,distance_matrix,score_rankings,strict_source_folds
from src.extract_all import extract_all
from src.normalizer import ZScore
from src.preprocess import load_audio


def longest_run(mask: np.ndarray) -> int:
    changes=np.diff(np.r_[False,mask,False].astype(int))
    return int(np.max(np.flatnonzero(changes==-1)-np.flatnonzero(changes==1),initial=0))


def read_dataset(root: Path,tag: str,cfg: dict,out: Path,force=False):
    local=deepcopy(cfg);local['dataset']['audio_dir']=str(root/'audio');local['dataset']['metadata']=str(root/'metadata.csv')
    # Source v1/v2 each contain 640 clips even after the active corpus is merged.
    local['dataset']['expected_files']=640
    metadata,audit=inspect_dataset(local)
    (out/f'{tag}_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    if not audit['passed']:raise ValueError(tag+': '+str(audit['errors']))
    cache_key=hashlib.sha256(json.dumps({'contract':fingerprint(cfg),'manifest':audit['files'],
        'metadata_sha256':hashlib.sha256((root/'metadata.csv').read_bytes()).hexdigest(),'analysis_version':1},sort_keys=True).encode()).hexdigest()
    cache=out/f'{tag}_features.npz';loaded=None
    if cache.exists() and not force:
        loaded=np.load(cache,allow_pickle=False)
        if str(loaded['cache_key'])!=cache_key:loaded.close();loaded=None
    if loaded is not None:
        raw={g:loaded[g].copy() for g in GROUP_DIMS};quality=json.loads(str(loaded['quality_json']));loaded.close()
        print(tag,'using verified WAV-feature cache',flush=True)
    else:
        collected={g:[] for g in GROUP_DIMS};quality=[]
        for i,row in enumerate(metadata):
            audio=load_audio(root/'audio'/row['filename'],cfg,strict_duration=True)
            features=extract_all(audio,cfg)
            for g in GROUP_DIMS:collected[g].append(features.vectors[g])
            rms=features.frames['rms'].ravel();threshold=max(1e-4,float(rms.max())*.01)
            quiet=rms<threshold
            quality.append({'clip_id':row['clip_id'],'signal_sha256':audio.sha256,
                'flatness_median':float(np.median(features.frames['flatness'])),
                'rms_signal':audio.info['rms'],'peak_after_dc':audio.info['peak'],
                'silence_frame_ratio':float(quiet.mean()),
                'longest_silence_sec':longest_run(quiet)*cfg['audio']['hop_length']/audio.sample_rate,
                'rms_cv':float(rms.std()/max(rms.mean(),1e-12))})
            if (i+1)%80==0:print(f'{tag}: extracted {i+1}/{len(metadata)} WAV',flush=True)
        raw={g:np.stack(v) for g,v in collected.items()}
        np.savez_compressed(cache,cache_key=np.array(cache_key),quality_json=np.array(json.dumps(quality)),**raw)
    for g,d in GROUP_DIMS.items():
        if raw[g].shape!=(len(metadata),d) or not np.isfinite(raw[g]).all():raise ValueError('Invalid cached feature matrix')
    clips=[]
    for i,(row,q) in enumerate(zip(metadata,quality)):
        clips.append({'id':i+1,'clip_id':tag+'::'+row['clip_id'],'original_clip_id':row['clip_id'],
            'origin':tag,'filename':row['filename'],'instrument':row['instrument'],'group_type':row['group'],
            'playing_technique':row['playing_technique'],'sha256':q['signal_sha256'],
            'source_key':row['source_platform']+'::'+row['source_id'],'metadata':row,
            'audio_path':str(root/'audio'/row['filename'])})
    scaler=ZScore.fit(raw)
    snap=Snapshot(clips,raw,scaler.transform(raw),scaler,{'version':'comparison_'+tag,'fingerprint':fingerprint(cfg),'clip_count':len(clips)})
    stats={'files':len(clips),'classes':dict(Counter(c['instrument'] for c in clips)),
        'sources':len({c['source_key'] for c in clips}),'performer_labels':len({c['metadata']['performer'] for c in clips}),
        'sources_per_class':{g:len({c['source_key'] for c in clips if c['instrument']==g}) for g in sorted({c['instrument'] for c in clips})},
        'mean_clips_per_source':len(clips)/len({c['source_key'] for c in clips}),
        'platforms':dict(Counter(c['metadata']['source_platform'] for c in clips)),
        'techniques':dict(Counter(c['playing_technique'] for c in clips)),
        'styles':len({c['metadata']['style'] for c in clips}),
        'duration_range_sec':audit['duration_range_sec'],'audio_bytes':audit['audio_bytes'],'warnings':audit['warnings'],
        'quality_note':'Silence uses frame RMS < max(1e-4, peak_frame_RMS*0.01). Flatness and silence are diagnostics, not proof of noise or solo content.'}
    frame=pd.DataFrame(quality)
    stats['acoustic_quality']={key:{'mean':float(frame[key].mean()),'median':float(frame[key].median()),'p95':float(frame[key].quantile(.95)),
        'max':float(frame[key].max())} for key in ['flatness_median','silence_frame_ratio','longest_silence_sec','rms_signal','rms_cv']}
    frame.to_csv(out/f'{tag}_audio_quality.csv',index=False,encoding='utf-8-sig')
    return snap,stats,audit


def combine(a,b,cfg):
    raw={g:np.vstack([a.raw[g],b.raw[g]]) for g in GROUP_DIMS}
    clips=[dict(c,id=i+1) for i,c in enumerate(a.clips+b.clips)]
    scaler=ZScore.fit(raw)
    return Snapshot(clips,raw,scaler.transform(raw),scaler,{'version':'comparison_merged','fingerprint':fingerprint(cfg),'clip_count':len(clips)})


def summary(frame):
    result={k:float(frame[k].mean()) for k in ['top1','p5','map5','mrr10']}
    hits=np.rint(frame.p5*5);result['recall5']=float((hits/frame.relevant_candidates).mean())
    result['n_queries']=len(frame)
    result['per_class']=frame.groupby('instrument')[['top1','p5']].mean().to_dict(orient='index')
    return result


def cross_dataset(reference,query,weights):
    scaler=ZScore.fit(reference.raw);x=scaler.transform(reference.raw);q=scaler.transform(query.raw)
    distances=distance_matrix(q,x,weights)
    for i,c in enumerate(query.clips):
        mask=np.array([r['source_key']==c['source_key'] or r['sha256']==c['sha256'] for r in reference.clips])
        distances[i,mask]=np.inf
    _,frame,_=score_rankings(distances,np.array([c['instrument'] for c in query.clips]),
        np.array([c['instrument'] for c in reference.clips]),[c['clip_id'] for c in query.clips])
    return summary(frame),frame


def fixed_query_folds(merged,cfg,profiles,out):
    """Compare v1-only, v2-only and merged indexes on EXACTLY the same held-out queries."""
    clips=merged.clips;y=np.array([c['instrument'] for c in clips]);origins=np.array([c['origin'] for c in clips])
    sources=np.array([c['source_key'] for c in clips]);ids=np.array([c['clip_id'] for c in clips])
    strata=np.char.add(np.char.add(y.astype(str),'::'),origins.astype(str))
    splitter=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=cfg['evaluation']['seed'])
    all_frames=[];folds=[]
    for fold,(train,test) in enumerate(splitter.split(np.zeros(len(y)),strata,sources),1):
        if set(sources[train])&set(sources[test]):raise AssertionError('Source leakage')
        for mode in ['v1','v2','merged']:
            selected=train if mode=='merged' else train[origins[train]==mode]
            raw={g:v[selected] for g,v in merged.raw.items()};scaler=ZScore.fit(raw)
            x=scaler.transform(raw);q=scaler.transform({g:v[test] for g,v in merged.raw.items()})
            if set(y[selected])!=set(y):raise AssertionError('Missing candidate class')
            folds.append({'fold':fold,'reference':mode,'candidate_count':len(selected),'test_count':len(test),
                'train_sources':len(set(sources[selected])),'test_sources':len(set(sources[test])),
                'source_overlap':len(set(sources[selected])&set(sources[test])),'scaler_fit':'reference_train_only'})
            for profile,weights in profiles.items():
                d=distance_matrix(q,x,weights)
                # Also guard against an exact audio copy under a different source ID.
                reference_hash=np.array([clips[j]['sha256'] for j in selected])
                for row,j in enumerate(test):d[row,reference_hash==clips[j]['sha256']]=np.inf
                _,frame,_=score_rankings(d,y[test],y[selected],ids[test].tolist())
                frame['origin']=origins[test];frame['source_key']=sources[test];frame['fold']=fold
                frame['reference']=mode;frame['profile']=profile;all_frames.append(frame)
        print('Fixed-query source fold',fold,'/ 5 complete',flush=True)
    joined=pd.concat(all_frames,ignore_index=True)
    joined.to_csv(out/'fixed_query_folds.csv',index=False,encoding='utf-8-sig')
    results={}
    for (profile,mode),frame in joined.groupby(['profile','reference']):
        if frame.clip_id.nunique()!=len(clips) or len(frame)!=len(clips):raise AssertionError('Queries not comparable')
        results.setdefault(profile,{})[mode]={'all':summary(frame),
            'by_query_origin':{g:summary(part) for g,part in frame.groupby('origin')}}
    return results,folds,joined


def bootstrap_merge_gain(frame,seed=42):
    """Exploratory paired confidence interval, resampling source recordings as clusters."""
    results={};rng=np.random.default_rng(seed)
    for profile,sub in frame.groupby('profile'):
        wide=sub.pivot(index='clip_id',columns='reference',values='p5')
        info=sub.drop_duplicates('clip_id').set_index('clip_id')[['origin','source_key']]
        for base in ['v1','v2']:
            for origin in ['all','v1','v2']:
                selected=wide if origin=='all' else wide.loc[info[info.origin==origin].index]
                diff=(selected.merged-selected[base]).rename('delta').to_frame().join(info)
                groups=diff.groupby('source_key').delta.agg(['sum','count'])
                picks=rng.integers(0,len(groups),size=(2000,len(groups)))
                boot=groups['sum'].to_numpy()[picks].sum(axis=1)/groups['count'].to_numpy()[picks].sum(axis=1)
                results[f'{profile}:merged_vs_{base}:query_{origin}']={'p5_difference':float(diff.delta.mean()),
                    'source_bootstrap_95pct':[float(np.quantile(boot,.025)),float(np.quantile(boot,.975))],
                    'scope':'Exploratory paired source-cluster resampling; folds share training data and this is not a new external test set.'}
    return results


def waveform_similarity(a,b,cfg):
    ya=load_audio(Path(a['audio_path']),cfg).samples.astype(float)
    yb=load_audio(Path(b['audio_path']),cfg).samples.astype(float)
    corr=correlate(ya,yb,mode='full',method='fft');lags=np.arange(-len(yb)+1,len(ya))
    lo=np.maximum(0,lags);hi=np.minimum(len(ya),lags+len(yb));overlap=hi-lo
    eligible=overlap>=int(.75*min(len(ya),len(yb)))
    ea=np.r_[0,np.cumsum(ya*ya)];eb=np.r_[0,np.cumsum(yb*yb)]
    den=np.sqrt(np.maximum(0,(ea[hi]-ea[lo])*(eb[hi-lags]-eb[lo-lags])))
    score=np.divide(np.abs(corr),den,out=np.zeros(len(corr)),where=eligible&(den>1e-12))
    i=int(score.argmax())
    return {'waveform_abs_cosine':float(np.clip(score[i],0,1)),'lag_sec':float(lags[i]/cfg['audio']['sample_rate']),
            'overlap_sec':float(overlap[i]/cfg['audio']['sample_rate'])}


def duplicate_review(snapshots,merged,cfg,out):
    rows=[];pairs={}
    for tag,snap in [*snapshots.items(),('merged',merged)]:
        x=np.hstack([snap.normalized[g] for g in GROUP_DIMS]).astype(float)
        x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12)
        sims=x@x.T;np.fill_diagonal(sims,-1)
        upper=np.triu(np.ones(sims.shape,dtype=bool),k=1)
        for i,j in zip(*np.where(upper&(sims>.995))):
            a,b=snap.clips[i],snap.clips[j];key=tuple(sorted([a['clip_id'],b['clip_id']]))
            pairs[key]=(a,b)
            rows.append({'scope':tag,'a':a['clip_id'],'b':b['clip_id'],'feature_cosine':float(sims[i,j]),
                         'same_source':a['source_key']==b['source_key']})
        if tag=='merged':
            n=len(snapshots['v1'].clips);cross=sims[:n,n:]
            for flat in np.argsort(cross,axis=None)[-20:][::-1]:
                i,j=np.unravel_index(flat,cross.shape);a,b=snap.clips[i],snap.clips[n+j]
                key=tuple(sorted([a['clip_id'],b['clip_id']]))
                pairs[key]=(a,b)
                rows.append({'scope':'cross_top20','a':a['clip_id'],'b':b['clip_id'],'feature_cosine':float(cross[i,j]),
                             'same_source':a['source_key']==b['source_key']})
    aligned={}
    for key,(a,b) in pairs.items():aligned[key]=waveform_similarity(a,b,cfg)
    for row in rows:
        row.update(aligned[tuple(sorted([row['a'],row['b']]))])
    pd.DataFrame(rows).to_csv(out/'similar_pair_review.csv',index=False,encoding='utf-8-sig')
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    base=Path.home()/'.gemini/antigravity/scratch'
    parser.add_argument('--v1',type=Path,default=base/'string_instruments_dataset')
    parser.add_argument('--v2',type=Path,default=base/'string_instruments_dataset_v2')
    parser.add_argument('--force',action='store_true');args=parser.parse_args()
    cfg=load_config();out=project_path('outputs/dataset_comparison');out.mkdir(parents=True,exist_ok=True)
    snapshots={};stats={};audits={}
    for tag,root in [('v1',args.v1),('v2',args.v2)]:
        snapshots[tag],stats[tag],audits[tag]=read_dataset(root.resolve(),tag,cfg,out,args.force)
    a,b=snapshots['v1'],snapshots['v2'];merged=combine(a,b,cfg)
    def overlap(field):return sorted({c[field] for c in a.clips}&{c[field] for c in b.clips})
    file_a={m['sha256_file'] for m in audits['v1']['files']};file_b={m['sha256_file'] for m in audits['v2']['files']}
    result={'scope':'Analysis only: original datasets, project data/audio and project database are unchanged.',
        'extractor_fingerprint':fingerprint(cfg),'profiles':{'default':cfg['search']['weights'],
            'no_energy_ui_preset':{'timbre':.55,'pitch':.05,'spectral':.40,'energy':0.0}},
        'stats':stats,'overlap':{'source_keys':overlap('source_key'),'signal_sha256':overlap('sha256'),
            'exact_file_sha256':sorted(file_a&file_b),'clip_ids':overlap('original_clip_id'),'filenames':overlap('filename'),
            'performer_labels':sorted({c['metadata']['performer'] for c in a.clips}&{c['metadata']['performer'] for c in b.clips})},
        'merged_files':len(merged.clips),'merged_sources':len({c['source_key'] for c in merged.clips}),
        'merged_performer_labels':len({c['metadata']['performer'] for c in merged.clips}),
        'within_dataset':{},'cross_dataset':{}}
    for tag,snap in [('v1',a),('v2',b),('merged',merged)]:
        scores,detail=corpus_evaluation(snap,cfg['search']['weights'])
        strict,strict_rows=strict_source_folds(snap,cfg,cfg['search']['weights'])
        scores['strict_source_folds']=strict;result['within_dataset'][tag]=scores
        strict_rows.to_csv(out/f'{tag}_strict_queries.csv',index=False,encoding='utf-8-sig')
        print(tag,{mode:{k:round(s[k]*100,2) for k in ['top1','p5']} for mode,s in scores.items()},flush=True)
    for ref,query in [('v1','v2'),('v2','v1')]:
        s,f=cross_dataset(snapshots[ref],snapshots[query],cfg['search']['weights'])
        result['cross_dataset'][f'{query}_query_{ref}_index']=s
        f.to_csv(out/f'{query}_query_{ref}_index.csv',index=False,encoding='utf-8-sig')
    result['fixed_query_source_folds'],result['fixed_query_fold_info'],fixed=fixed_query_folds(merged,cfg,result['profiles'],out)
    result['paired_merge_gain']=bootstrap_merge_gain(fixed,cfg['evaluation']['seed'])
    result['similar_pair_review']=duplicate_review(snapshots,merged,cfg,out)
    result['limitations']=['Technical headers, RMS/flatness and metadata do not establish that every clip is solo or correctly labelled.',
        'Disjoint source IDs do not prove different underlying performances; reuploads and artist aliases require listening/provenance checks.',
        'Fixed-query comparisons use identical test queries and fit every scaler on reference training candidates only; artist identities are not held out.',
        'Feature cosine is only a review flag, never a proof of duplicate audio. Waveform checks cover flagged pairs and 20 nearest cross-dataset feature pairs.']
    target=out/'comparison.json';target.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print('Saved',target,flush=True)
    for profile,modes in result['fixed_query_source_folds'].items():
        print('FIXED QUERIES',profile,{mode:{k:round(v['all'][k]*100,2) for k in ['top1','p5']} for mode,v in modes.items()},flush=True)


if __name__=='__main__':main()
