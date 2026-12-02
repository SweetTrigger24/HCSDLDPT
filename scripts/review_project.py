"""Deep read-only review: re-extract every WAV and audit schema, metadata and query logs."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import json
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import numpy as np

from src.config import load_config,project_path,GROUP_DIMS,validate_weights
from src.database import FeatureDB
from src.extract_all import extract_all
from src.preprocess import load_audio
from src.similarity import search
from src.evaluation import RETRIEVAL_METRICS,corpus_evaluation,strict_source_folds
from scripts.verify_index import verify


def media_checks(snapshot,cfg):
    source=project_path(cfg['dataset']['audio_dir'])/'violin/violin_001.wav'
    results={}
    with tempfile.TemporaryDirectory(prefix='cbar_media_review_') as folder:
        for extension,codec in [('flac','flac'),('ogg','libvorbis'),('mp3','libmp3lame')]:
            target=Path(folder)/('query.'+extension)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(source),
                '-c:a',codec,str(target)],check=True,capture_output=True,timeout=30)
            audio=load_audio(target.read_bytes(),cfg)
            via_path=load_audio(target,cfg)
            if audio.sha256!=via_path.sha256:raise ValueError('Bytes/path decoding differs for '+extension)
            trace=search(extract_all(audio,cfg),snapshot,cfg,query_name=target.name)
            if len(trace.top5)!=5:raise ValueError('Not enough results for '+extension)
            results[extension]={'passed':True,'duration_sec':audio.info['duration_sec'],
                'top5':[r['clip_id'] for r in trace.top5], 'codec':codec}
    return results


def audit_database(db,snapshot):
    errors=[];details={}
    with db.connection(consistent=True) as con:
        cur=db._cursor(con)
        cur.execute('SELECT * FROM query_log ORDER BY id')
        logs=[dict(r) for r in cur.fetchall()]
        if db.backend=='mysql':
            cur.execute(db._sql('SELECT TABLE_NAME,ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=?'),(db.settings['database'],))
            engines={r['TABLE_NAME']:r['ENGINE'] for r in cur.fetchall()}
            if len(engines)!=8 or set(engines.values())!={'InnoDB'}:errors.append('Unexpected schema engines/tables')
            details['engines']=engines
            cur.execute(db._sql("SELECT COUNT(*) AS n FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=? AND CONSTRAINT_TYPE='FOREIGN KEY'"),(db.settings['database'],))
            fk=int(cur.fetchone()['n']); details['foreign_keys']=fk
            if fk!=3:errors.append('Expected 3 foreign key constraints')
        else:
            cur.execute('PRAGMA foreign_key_check')
            if cur.fetchall():errors.append('SQLite foreign key violations')
            cur.execute('PRAGMA integrity_check')
            details['sqlite_integrity']=[list(r)[0] if not isinstance(r,dict) else next(iter(r.values())) for r in cur.fetchall()]
            if details['sqlite_integrity']!=['ok']:errors.append('SQLite integrity_check failed')
        cur.close()
    checked=0
    for log in logs:
        try:
            settings=json.loads(log['settings_json']); top5=json.loads(log['top5_json']); d=np.array(json.loads(log['d_total_json']),dtype=float)
            validate_weights(settings['weights'])
            if not np.isfinite(d).all() or np.any(d<0):raise ValueError('invalid distances')
            if log['index_version']!=snapshot.state['version']:continue
            if len(d)!=len(snapshot.clips):raise ValueError('wrong candidate count')
            eligible=np.ones(len(d),dtype=bool)
            if settings['exclude_self']:eligible &= np.array([c['sha256']!=log['query_sha256'] for c in snapshot.clips])
            if settings['exclude_source']:eligible &= np.array([c['source_key'] not in settings['query_source_keys'] for c in snapshot.clips])
            if settings.get('instrument_filter'):eligible &= np.array([c['instrument']==settings['instrument_filter'] for c in snapshot.clips])
            indices=np.flatnonzero(eligible);indices=indices[np.argsort(d[indices],kind='stable')][:5]
            expected=[snapshot.clips[i]['clip_id'] for i in indices]
            if [r['clip_id'] for r in top5]!=expected:raise ValueError('logged order differs from distance array')
            for i,row in zip(indices,top5):
                if not np.isclose(row['D_total'],d[i],rtol=0,atol=1e-10):raise ValueError('wrong logged score')
                if not np.isclose(sum(row['contribution_'+g] for g in GROUP_DIMS),d[i],rtol=0,atol=1e-10):raise ValueError('wrong contribution sum')
                if not np.isclose(row['similarity'],1/(1+d[i]),rtol=0,atol=1e-10):raise ValueError('wrong similarity')
            checked+=1
        except Exception as exc:errors.append(f"query_log {log['id']}: {exc}")
    details.update(query_logs_checked=checked,errors=errors,passed=not errors)
    return details


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--backend',choices=['mysql','sqlite'])
    args=parser.parse_args();cfg=load_config();db=FeatureDB(args.backend);snapshot=db.snapshot()
    result={'generated_at_utc':datetime.now(timezone.utc).isoformat(),'backend':db.backend,
        'index_version':snapshot.state['version'],'index_verification':verify(db,cfg,files=True),
        'database':audit_database(db,snapshot)}
    errors=list(result['index_verification']['errors'])+list(result['database']['errors'])
    with db.connection(consistent=True) as con:
        cur=db._cursor(con);cur.execute('SELECT clip_pk,flatness_med FROM acoustic_summary')
        flatness={int(r['clip_pk']):r['flatness_med'] for r in cur.fetchall()};cur.close()
    root=project_path(cfg['dataset']['audio_dir']); max_errors={g:0.0 for g in GROUP_DIMS}
    for i,c in enumerate(snapshot.clips):
        fresh=extract_all(load_audio(root/c['filename'],cfg,strict_duration=True),cfg)
        for g in GROUP_DIMS:
            delta=float(np.max(np.abs(fresh.vectors[g].astype(float)-snapshot.raw[g][i])))
            max_errors[g]=max(max_errors[g],delta)
            if delta>1e-5:errors.append(f"WAV->vector mismatch {c['clip_id']}/{g}: {delta}")
        if not np.isclose(float(np.median(fresh.frames['flatness'])),flatness[c['id']],rtol=0,atol=1e-8):
            errors.append('Flatness mismatch: '+c['clip_id'])
        if (i+1)%80==0:print(f"Deep review {i+1}/{len(snapshot.clips)} WAV",flush=True)
    result['reextracted_clips']=len(snapshot.clips);result['max_abs_vector_error']=max_errors
    result['formats']=media_checks(snapshot,cfg)
    root_out=project_path(cfg['paths']['outputs'])
    if db.backend=='sqlite':root_out=root_out/'sqlite'
    metrics_path=root_out/'eval/metrics.json'
    if metrics_path.exists():
        saved=json.loads(metrics_path.read_text(encoding='utf-8'))
        if saved['index_version']!=snapshot.state['version']:errors.append('Evaluation references a stale index')
        primary,_=corpus_evaluation(snapshot,cfg['search']['weights'])
        strict,_=strict_source_folds(snapshot,cfg,cfg['search']['weights'])
        for mode,scores in primary.items():
            recorded=saved['ablation']['proposed_l1'][mode]
            for key in RETRIEVAL_METRICS:
                if key=='r5' and key not in recorded:continue
                if key not in recorded or abs(scores[key]-recorded[key])>1e-12:errors.append(f'Evaluation mismatch {mode}/{key}')
        recorded=saved['strict_source_folds']
        for key in RETRIEVAL_METRICS:
            if key=='r5' and key not in recorded:continue
            if key not in recorded or abs(strict[key]-recorded[key])>1e-12:errors.append('Strict evaluation mismatch: '+key)
        if 'precision_recall_at_k' in recorded and strict['precision_recall_at_k']!=recorded['precision_recall_at_k']:
            errors.append('Strict Precision–Recall curve mismatch')
        result['evaluation_reproduced']=True
    result.update(passed=not errors,errors=errors,warnings=result['index_verification']['warnings'])
    root_out.mkdir(exist_ok=True,parents=True)
    target=root_out/'deep_review.json';target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
