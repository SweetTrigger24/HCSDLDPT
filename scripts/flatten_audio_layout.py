"""Move imported v2 WAVs into instrument folders and migrate index paths.

WAV bytes, clip IDs, feature vectors and normalization are preserved. Every
destination is checked before moving; database path updates are transactional.
"""
from __future__ import annotations
import csv
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

import numpy as np

from scripts.check_dataset import inspect_dataset
from src.config import ROOT, load_config, project_path, GROUP_DIMS
from src.database import FeatureDB


def update_database(db, clips, state):
    with db.connection() as con:
        cur=db._cursor(con)
        cur.executemany(db._sql('UPDATE audio_clips SET filename=?,meta_json=? WHERE clip_id=?'),
            [(c['filename'],json.dumps(c['metadata'],ensure_ascii=False),c['clip_id']) for c in clips])
        cur.execute(db._sql('UPDATE index_state SET version=?,info_json=? WHERE id=1'),
            (state['version'],json.dumps(state,ensure_ascii=False)))
        cur.close()


def main():
    cfg=load_config();audio=project_path(cfg['dataset']['audio_dir']);meta=project_path(cfg['dataset']['metadata'])
    rows,audit_before=inspect_dataset(cfg)
    if not audit_before['passed']:raise ValueError(audit_before['errors'])
    plans=[]
    for row in rows:
        if not row['filename'].startswith('v2/'):continue
        destination=audio/row['instrument']/(row['clip_id']+'.wav')
        source=(audio/row['filename']).resolve();destination=destination.resolve()
        if not source.is_relative_to(audio) or not destination.is_relative_to(audio):
            raise ValueError('Path outside audio directory')
        if destination.exists():raise FileExistsError(destination)
        plans.append((row['clip_id'],source,destination))
    if not plans:
        print('No v2 subdirectory paths remain; no changes made.');return
    if len(plans)!=640:raise ValueError('Expected exactly 640 imported v2 clips')
    databases={b:FeatureDB(b) for b in ['mysql','sqlite']}
    snapshots={b:db.snapshot() for b,db in databases.items()}
    expected={row['clip_id']:row for row in rows}
    for snap in snapshots.values():
        snap.compatible(cfg)
        if len(snap.clips)!=len(rows) or any(c['metadata']!=expected[c['clip_id']] for c in snap.clips):
            raise ValueError('Database metadata differs from the current CSV')
    for backend,snap in snapshots.items():
        metric_path=ROOT/'outputs'/('sqlite' if backend=='sqlite' else '')/'eval/metrics.json'
        if metric_path.exists() and json.loads(metric_path.read_text(encoding='utf-8'))['index_version']!=snap.state['version']:
            raise ValueError('Evaluation is stale; resolve before migrating paths')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup=ROOT/'outputs/history'/('before_instrument_folders_'+stamp)
    backup.mkdir(parents=True,exist_ok=False)
    subprocess.run([sys.executable,'-m','scripts.export_database'],cwd=ROOT,check=True)
    for name in ['data/metadata.csv','data/cbar_strings.sqlite3','outputs/database_dump.sql',
                 'outputs/build_index.json','outputs/dataset_audit.json','outputs/eval/metrics.json',
                 'outputs/sqlite/build_index.json','outputs/sqlite/eval/metrics.json','outputs/final_review.json',
                 'outputs/merge_v2/merge_manifest.json']:
        source=ROOT/name
        if source.exists():
            dest=backup/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
    mapped={clip_id:destination.relative_to(audio).as_posix() for clip_id,_,destination in plans}
    original_metadata=meta.read_bytes();moved=[];updated=[]
    try:
        for clip_id,source,dest in plans:
            dest.parent.mkdir(parents=True,exist_ok=True)
            source.rename(dest);moved.append((source,dest))
        for row in rows:
            if row['clip_id'] in mapped:row['filename']=mapped[row['clip_id']]
        content=io.StringIO(newline='');writer=csv.DictWriter(content,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
        temp=meta.with_suffix('.new.csv');temp.write_text(content.getvalue(),encoding='utf-8-sig',newline='')
        temp.replace(meta)
        _,audit=inspect_dataset(cfg)
        if not audit['passed']:raise ValueError(audit['errors'])
        before={x['clip_id']:x['sha256_file'] for x in audit_before['files']}
        if any(before[x['clip_id']]!=x['sha256_file'] for x in audit['files']):
            raise ValueError('WAV bytes changed')
        lookup={r['clip_id']:r for r in rows};states={}
        for backend,db in databases.items():
            snap=snapshots[backend];clips=[]
            for clip in snap.clips:
                if clip['clip_id'] in mapped:
                    clips.append(dict(clip,filename=mapped[clip['clip_id']],metadata=lookup[clip['clip_id']]))
            state=deepcopy(snap.state)
            state.update(version=uuid.uuid4().hex,
                dataset_sha256=hashlib.sha256(json.dumps(audit['files'],sort_keys=True).encode()).hexdigest(),
                metadata_sha256=hashlib.sha256(meta.read_bytes()).hexdigest(),
                paths_updated_at_utc=datetime.now(timezone.utc).isoformat(),
                path_layout='instrument_folders',previous_path_index_version=snap.state['version'])
            update_database(db,clips,state);updated.append(backend)
            fresh=db.snapshot()
            for g in GROUP_DIMS:
                np.testing.assert_array_equal(fresh.raw[g],snap.raw[g])
                np.testing.assert_array_equal(fresh.normalized[g],snap.normalized[g])
            if [c['clip_id'] for c in fresh.clips]!=[c['clip_id'] for c in snap.clips]:
                raise ValueError('Clip order changed')
            states[backend]=state
    except BaseException:
        for backend in reversed(updated):
            snap=snapshots[backend];update_database(databases[backend],snap.clips,snap.state)
        meta.write_bytes(original_metadata)
        for source,dest in reversed(moved):dest.rename(source)
        raise
    old_v2=(audio/'v2').resolve()
    if not old_v2.is_relative_to(audio):raise ValueError('Unexpected v2 directory')
    for path in sorted(old_v2.rglob('*'),key=lambda p:len(p.parts),reverse=True):
        if path.is_dir() and not any(path.iterdir()):path.rmdir()
    if not any(old_v2.iterdir()):old_v2.rmdir()
    output=ROOT/'outputs/path_layout';output.mkdir(exist_ok=True,parents=True)
    mappings=[{'clip_id':clip_id,'old_filename':source.relative_to(audio).as_posix(),
               'filename':dest.relative_to(audio).as_posix()} for clip_id,source,dest in plans]
    report={'passed':True,'updated_at_utc':datetime.now(timezone.utc).isoformat(),
        'moved_files':len(plans),'total_files':len(rows),'per_instrument':audit['per_instrument'],
        'wav_bytes_unchanged':True,'feature_vectors_unchanged':True,'backup':backup.relative_to(ROOT).as_posix(),
        'index_versions':{b:s['version'] for b,s in states.items()},'mappings':mappings}
    (output/'migration.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'outputs/dataset_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    for backend,state in states.items():
        out=ROOT/'outputs'/('sqlite' if backend=='sqlite' else '')
        (out/'build_index.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        if backend=='sqlite':
            (out/'dataset_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
        # Scores depend on vectors, clip IDs and source IDs, all checked unchanged.
        metric_path=out/'eval/metrics.json'
        if metric_path.exists():
            metrics=json.loads(metric_path.read_text(encoding='utf-8'))
            if metrics['index_version']!=snapshots[backend].state['version']:
                raise ValueError('Cannot revalidate metrics from an unrelated index')
            metrics['path_only_revalidated_from_index_version']=metrics['index_version']
            metrics['index_version']=state['version']
            for entry in metrics.get('ood',{}).values():
                for row in entry['top5']:
                    if row['clip_id'] in mapped:row['filename']=mapped[row['clip_id']]
            metric_path.write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding='utf-8')
            md=out/'eval/evaluation.md'
            if md.exists():md.write_text(md.read_text(encoding='utf-8').replace(snapshots[backend].state['version'],state['version']),encoding='utf-8')
    merge_file=ROOT/'outputs/merge_v2/merge_manifest.json'
    if merge_file.exists():
        merged=json.loads(merge_file.read_text(encoding='utf-8'))
        replacement=merged['replacement'];replacement['original_import_filename']=replacement['filename']
        replacement['filename']=mapped[replacement['clip_id']]
        merged['active_path_layout']='instrument_folders'
        merged['path_migration']='outputs/path_layout/migration.json'
        merge_file.write_text(json.dumps(merged,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Moved',len(plans),'WAVs into instrument folders; both indexes migrated; vectors and WAV bytes unchanged.')


if __name__=='__main__':main()
