"""Verify DB shape, finite BLOBs, scaler consistency and all on-disk WAV hashes."""
import argparse
import hashlib
import json
import numpy as np
from src.config import load_config,project_path,GROUP_DIMS
from src.database import FeatureDB
from src.preprocess import load_audio
from src.normalizer import ZScore
from src.extract_all import feature_names
from scripts.check_dataset import inspect_dataset


def verify(db,cfg,files=True):
    snap=db.snapshot(); snap.compatible(cfg); counts=db.counts(); n=len(snap.clips)
    expected={'audio_clips':n,'features':n*4,'features_norm':n*4,'norm_stats':55,
              'feature_meta':55,'acoustic_summary':n,'index_state':1}
    errors=[]
    for table,count in expected.items():
        if counts[table]!=count: errors.append(f'{table}: {counts[table]} != {count}')
    if n!=cfg['dataset']['expected_files']: errors.append('Sai tổng số clip')
    recalculated=snap.scaler.transform(snap.raw)
    fitted=ZScore.fit(snap.raw)
    for g in GROUP_DIMS:
        if not np.allclose(recalculated[g],snap.normalized[g],rtol=0,atol=1e-6): errors.append(f'Z-score sai: {g}')
        if not np.allclose(fitted.mean[g],snap.scaler.mean[g],rtol=0,atol=1e-8) or not np.allclose(fitted.std[g],snap.scaler.std[g],rtol=0,atol=1e-8): errors.append(f'Scaler fit sai: {g}')
    with db.connection(consistent=True) as con:
        cur=db._cursor(con)
        cur.execute('SELECT * FROM feature_meta')
        actual_meta={(r['group_name'],r['dim_index']):r['feature_name'] for r in cur.fetchall()}
        expected_meta={(g,j):name for g,names in feature_names().items() for j,name in enumerate(names)}
        if actual_meta!=expected_meta: errors.append('Tên/thứ tự các chiều trong feature_meta không khớp extractor')
        cur.execute('SELECT * FROM acoustic_summary')
        summaries={int(r['clip_pk']):dict(r) for r in cur.fetchall()}
        cur.close()
    for i,c in enumerate(snap.clips):
        summary=summaries.get(c['id'])
        if summary is None:
            errors.append('Thiếu acoustic_summary: '+c['clip_id']); continue
        columns=['centroid_mean','bandwidth_mean','rolloff_mean','zcr_mean','rms_mean','flatness_med']
        values=np.array([summary[k] for k in columns],dtype=float)
        if not np.isfinite(values).all(): errors.append('Tóm tắt âm học có NaN/Inf: '+c['clip_id'])
        expected_summary=np.r_[snap.raw['spectral'][i,[0,2,4]],snap.raw['energy'][i,[0,2]]]
        if not np.allclose(values[:5],expected_summary,rtol=0,atol=1e-6):
            errors.append('Tóm tắt âm học không khớp vector: '+c['clip_id'])
    warnings=[]
    if files:
        rows,audit=inspect_dataset(cfg); errors+=audit['errors']; warnings+=audit['warnings']
        by_clip={r['clip_id']:r for r in rows}
        digest=hashlib.sha256(json.dumps(audit['files'],sort_keys=True).encode()).hexdigest()
        if digest!=snap.state['dataset_sha256']: errors.append('Dataset trên đĩa khác dataset đã lập chỉ mục')
        if hashlib.sha256(project_path(cfg['dataset']['metadata']).read_bytes()).hexdigest()!=snap.state['metadata_sha256']: errors.append('Metadata đã đổi từ khi dựng chỉ mục')
        root=project_path(cfg['dataset']['audio_dir'])
        for c in snap.clips:
            row=by_clip.get(c['clip_id'])
            if row is None or c['metadata']!=row:
                errors.append('Metadata trong DB khác CSV: '+c['clip_id'])
            if row:
                mapped={'filename':row['filename'],'instrument':row['instrument'],'group_type':row['group'],
                        'playing_technique':row['playing_technique'],
                        'source_key':row['source_platform']+'::'+row['source_id']}
                if any(c[k]!=v for k,v in mapped.items()):
                    errors.append('Nhãn/nguồn/đường dẫn DB không khớp CSV: '+c['clip_id'])
            path=(root/c['filename']).resolve()
            if not path.is_relative_to(root):
                errors.append('Đường dẫn vượt thư mục audio: '+c['clip_id']); continue
            audio=load_audio(path,cfg,strict_duration=True)
            if audio.sha256!=c['sha256']:
                errors.append('Hash tín hiệu khác DB: '+c['clip_id'])
            if abs(audio.info['duration_sec']-c['duration_sec'])>1/audio.sample_rate or c['sample_rate']!=audio.sample_rate:
                errors.append('Thông số audio DB không khớp WAV: '+c['clip_id'])
    return {'passed':not errors,'backend':db.backend,'counts':counts,'index_version':snap.state['version'],
            'errors':errors,'warnings':warnings,'checked_files':files}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--backend',choices=['mysql','sqlite']); p.add_argument('--skip-files',action='store_true')
    args=p.parse_args(); cfg=load_config(); report=verify(FeatureDB(args.backend),cfg,not args.skip_files)
    out=project_path(cfg['paths']['outputs'])
    if report['backend']=='sqlite': out=out/'sqlite'
    out.mkdir(exist_ok=True,parents=True)
    (out/'index_verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not report['passed']: raise SystemExit(1)


if __name__=='__main__': main()
