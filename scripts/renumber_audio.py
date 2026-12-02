"""Continue each instrument's numbering at 081 for the 80 imported clips.

Rename WAVs and public clip IDs while preserving SQL primary keys, audio bytes,
source metadata, vectors, normalization, candidate order and ranking scores.
"""
from __future__ import annotations
import csv
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import io
import json
import shutil
import subprocess
import sys
import uuid

import numpy as np
import pandas as pd

from scripts.check_dataset import inspect_dataset
from src.config import ROOT,load_config,project_path,GROUP_DIMS
from src.database import FeatureDB


def update_db(db,clips,state):
    with db.connection() as con:
        cur=db._cursor(con)
        cur.executemany(db._sql('UPDATE audio_clips SET clip_id=?,filename=?,meta_json=? WHERE id=?'),
            [(c['clip_id'],c['filename'],json.dumps(c['metadata'],ensure_ascii=False),c['id']) for c in clips])
        cur.execute(db._sql('UPDATE index_state SET version=?,info_json=? WHERE id=1'),
            (state['version'],json.dumps(state,ensure_ascii=False)))
        cur.close()


def main():
    cfg=load_config();audio=project_path(cfg['dataset']['audio_dir']);meta=project_path(cfg['dataset']['metadata'])
    rows,before=inspect_dataset(cfg)
    if not before['passed']:raise ValueError(before['errors'])
    changes={}
    for row in rows:
        old_id=row['clip_id']
        if not old_id.startswith('v2_'):continue
        number=int(row['original_clip_id'].rsplit('_',1)[1])
        if not 1<=number<=80:raise ValueError('Unexpected original clip number')
        new_id=f"{row['instrument']}_{number+80:03d}"
        old=(audio/row['filename']).resolve();new=(audio/row['instrument']/(new_id+'.wav')).resolve()
        if not old.is_relative_to(audio) or not new.is_relative_to(audio):raise ValueError('Path outside audio root')
        if new.exists():raise FileExistsError(new)
        changes[old_id]={'clip_id':new_id,'filename':new.relative_to(audio).as_posix(),
            'old_filename':row['filename'],'source':old,'destination':new}
    if not changes:
        print('No prefixed clip IDs remain.');return
    if len(changes)!=640:raise ValueError('Expected 640 imported clips')
    new_ids=[changes.get(r['clip_id'],r)['clip_id'] for r in rows]
    if len(set(new_ids))!=1280:raise ValueError('Clip ID collision')
    for label in before['per_instrument']:
        expected={f'{label}_{i:03d}' for i in range(1,161)}
        if {new_ids[i] for i,r in enumerate(rows) if r['instrument']==label}!=expected:
            raise ValueError('Instrument numbering must be 001..160')
    dbs={b:FeatureDB(b) for b in ['mysql','sqlite']};snapshots={b:db.snapshot() for b,db in dbs.items()}
    old_rows={r['clip_id']:deepcopy(r) for r in rows}
    for backend,snap in snapshots.items():
        if len(snap.clips)!=1280 or any(c['metadata']!=old_rows[c['clip_id']] for c in snap.clips):
            raise ValueError('Database/CSV metadata mismatch')
        metric=ROOT/'outputs'/('sqlite' if backend=='sqlite' else '')/'eval/metrics.json'
        if metric.exists() and json.loads(metric.read_text(encoding='utf-8'))['index_version']!=snap.state['version']:
            raise ValueError('Stale evaluation; resolve before renumbering')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup=ROOT/'outputs/history'/('before_sequential_names_'+stamp);backup.mkdir(parents=True,exist_ok=False)
    subprocess.run([sys.executable,'-m','scripts.export_database'],cwd=ROOT,check=True)
    for name in ['data/metadata.csv','data/cbar_strings.sqlite3','outputs/database_dump.sql','outputs/build_index.json',
        'outputs/dataset_audit.json','outputs/final_review.json','outputs/deep_review.json',
        'outputs/merge_v2/merge_manifest.json','outputs/eval','outputs/sqlite/eval','outputs/sqlite/build_index.json']:
        src=ROOT/name;dst=backup/name
        if src.exists():
            dst.parent.mkdir(parents=True,exist_ok=True)
            if src.is_dir():shutil.copytree(src,dst)
            else:shutil.copy2(src,dst)
    original_csv=meta.read_bytes();moved=[];updated=[];states={}
    try:
        for change in changes.values():
            change['source'].rename(change['destination']);moved.append(change)
        for row in rows:
            old_id=row['clip_id']
            if old_id in changes:
                row.update(clip_id=changes[old_id]['clip_id'],filename=changes[old_id]['filename'])
                if row.get('replacement_reason'):
                    row['replacement_reason']='Near-duplicate of harp_152; recut original source at a different passage'
        content=io.StringIO(newline='');writer=csv.DictWriter(content,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
        temp=meta.with_suffix('.new.csv');temp.write_text(content.getvalue(),encoding='utf-8-sig',newline='');temp.replace(meta)
        _,audit=inspect_dataset(cfg)
        if not audit['passed']:raise ValueError(audit['errors'])
        old_hash={x['clip_id']:x['sha256_file'] for x in before['files']}
        new_hash={x['clip_id']:x['sha256_file'] for x in audit['files']}
        if any(old_hash[old]!=new_hash[changes.get(old,{'clip_id':old})['clip_id']] for old in old_hash):
            raise ValueError('WAV bytes changed')
        by_id={r['clip_id']:r for r in rows}
        for backend,db in dbs.items():
            snap=snapshots[backend];clips=[]
            for c in snap.clips:
                if c['clip_id'] in changes:
                    change=changes[c['clip_id']]
                    clips.append(dict(c,clip_id=change['clip_id'],filename=change['filename'],metadata=by_id[change['clip_id']]))
            state=deepcopy(snap.state)
            state.update(version=uuid.uuid4().hex,path_layout='instrument_folders_sequential_001_160',
                previous_identity_index_version=snap.state['version'],names_updated_at_utc=datetime.now(timezone.utc).isoformat(),
                dataset_sha256=hashlib.sha256(json.dumps(audit['files'],sort_keys=True).encode()).hexdigest(),
                metadata_sha256=hashlib.sha256(meta.read_bytes()).hexdigest())
            update_db(db,clips,state);updated.append(backend)
            fresh=db.snapshot()
            if [c['id'] for c in fresh.clips]!=[c['id'] for c in snap.clips]:raise ValueError('Primary keys changed')
            if [c['clip_id'] for c in fresh.clips]!=new_ids:raise ValueError('Candidate order changed')
            for g in GROUP_DIMS:
                np.testing.assert_array_equal(fresh.raw[g],snap.raw[g])
                np.testing.assert_array_equal(fresh.normalized[g],snap.normalized[g])
            states[backend]=state
    except BaseException:
        for backend in reversed(updated):update_db(dbs[backend],snapshots[backend].clips,snapshots[backend].state)
        meta.write_bytes(original_csv)
        for change in reversed(moved):change['destination'].rename(change['source'])
        raise
    output=ROOT/'outputs/sequential_names';output.mkdir(exist_ok=True,parents=True)
    report={'passed':True,'updated_at_utc':datetime.now(timezone.utc).isoformat(),'renamed_files':640,'total_files':1280,
        'wav_bytes_unchanged':True,'feature_vectors_unchanged':True,'primary_keys_and_candidate_order_unchanged':True,
        'backup':backup.relative_to(ROOT).as_posix(),'index_versions':{b:s['version'] for b,s in states.items()},
        'mappings':[{'old_clip_id':old,**{k:v for k,v in change.items() if k not in ['source','destination']}} for old,change in changes.items()]}
    (output/'migration.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    def rename_record(record):
        old=record.get('clip_id')
        if old in changes:record.update(clip_id=changes[old]['clip_id'],filename=changes[old]['filename'])
    for backend,state in states.items():
        out=ROOT/'outputs'/('sqlite' if backend=='sqlite' else '')
        (out/'build_index.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        (out/'dataset_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
        metric=out/'eval/metrics.json'
        if metric.exists():
            data=json.loads(metric.read_text(encoding='utf-8'))
            data['identity_only_revalidated_from_index_version']=data['index_version'];data['index_version']=state['version']
            for entry in data.get('ood',{}).values():
                for row in entry['top5']:rename_record(row)
            metric.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
            md=out/'eval/evaluation.md'
            if md.exists():md.write_text(md.read_text(encoding='utf-8').replace(snapshots[backend].state['version'],state['version']),encoding='utf-8')
        for path in (out/'eval').glob('*.csv'):
            frame=pd.read_csv(path,encoding='utf-8-sig');changed=False
            for column in ['clip_id','query_clip']:
                if column in frame:
                    frame[column]=frame[column].map(lambda value:changes[value]['clip_id'] if value in changes else value);changed=True
            if changed:frame.to_csv(path,index=False,encoding='utf-8-sig')
    manifest_path=ROOT/'outputs/merge_v2/merge_manifest.json'
    merged=json.loads(manifest_path.read_text(encoding='utf-8'));replacement=merged['replacement']
    replacement['previous_clip_id']=replacement['clip_id'];rename_record(replacement);replacement['similar_to_clip_id']='harp_152'
    merged.update(active_path_layout='instrument_folders_sequential_001_160',identity_migration='outputs/sequential_names/migration.json')
    manifest_path.write_text(json.dumps(merged,ensure_ascii=False,indent=2),encoding='utf-8')
    for name in ['data/excluded/v2_harp_073_original.json','data/provenance/v2/replacement_source.json']:
        p=ROOT/name
        if p.exists():
            value=json.loads(p.read_text(encoding='utf-8'));value['replacement_clip_id']='harp_153'
            p.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Renamed 640 files and clip IDs: each instrument is 001..160; databases and evaluation references synchronized.')


if __name__=='__main__':main()
