"""Re-extract every audio clip; publish atomically after complete validation."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import time
import uuid

import librosa
import numpy as np

from scripts.check_dataset import inspect_dataset
from src.config import load_config, project_path, GROUP_DIMS, fingerprint, feature_contract
from src.database import FeatureDB
from src.extract_all import extract_all
from src.normalizer import ZScore
from src.preprocess import load_audio


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild",action="store_true")
    parser.add_argument("--backend",choices=["mysql","sqlite"])
    args=parser.parse_args(); cfg=load_config(); db=FeatureDB(args.backend); db.initialize()
    if db.counts()["audio_clips"] and not args.rebuild:
        raise SystemExit("Chỉ mục đã tồn tại. Dùng --rebuild khi cần trích lại toàn bộ.")
    rows,audit=inspect_dataset(cfg)
    out=project_path(cfg['paths']['outputs'])
    if db.backend=='sqlite': out=out/'sqlite'
    out.mkdir(parents=True,exist_ok=True)
    (out/'dataset_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    if not audit['passed']:
        raise SystemExit(json.dumps(audit['errors'],ensure_ascii=False))
    raw={g:[] for g in GROUP_DIMS}; clips=[]; summaries=[]; timings=[]; hashes=set(); start=time.perf_counter()
    root=project_path(cfg['dataset']['audio_dir'])
    for i,row in enumerate(rows):
        audio=load_audio(root/row['filename'],cfg,strict_duration=True)
        extraction=extract_all(audio,cfg)
        if audio.sha256 in hashes:
            raise ValueError(f"Trùng tín hiệu sau tiền xử lý: {row['clip_id']}")
        hashes.add(audio.sha256)
        for g in raw: raw[g].append(extraction.vectors[g])
        spec,energy=extraction.vectors['spectral'],extraction.vectors['energy']
        # Flatness is an audit descriptor, not a hidden 56th ranking feature.
        flat=float(np.median(extraction.frames['flatness']))
        summaries.append((float(spec[0]),float(spec[2]),float(spec[4]),float(energy[0]),float(energy[2]),flat))
        clips.append({'clip_id':row['clip_id'],'filename':row['filename'],
            'instrument':row['instrument'],'group_type':row['group'],
            'playing_technique':row['playing_technique'],'duration_sec':audio.info['duration_sec'],
            'sample_rate':audio.sample_rate,'sha256':audio.sha256,
            'source_key':row['source_platform']+'::'+row['source_id'],'metadata':row})
        timings.append(extraction.elapsed_ms)
        if (i+1)%40==0: print(f'Trích xuất {i+1}/{len(rows)}',flush=True)
    matrices={g:np.stack(v) for g,v in raw.items()}; scaler=ZScore.fit(matrices)
    dataset_digest=hashlib.sha256(json.dumps(audit['files'],sort_keys=True).encode()).hexdigest()
    state={'version':uuid.uuid4().hex,'fingerprint':fingerprint(cfg),'contract':feature_contract(cfg),
        'built_at_utc':datetime.now(timezone.utc).isoformat(),'clip_count':len(clips),
        'dataset_sha256':dataset_digest,'metadata_sha256':hashlib.sha256(project_path(cfg['dataset']['metadata']).read_bytes()).hexdigest(),
        'duration_range_sec':audit['duration_range_sec'],'per_instrument':audit['per_instrument'],
        'unique_recordings':audit['unique_recordings'],'audio_bytes':audit['audio_bytes'],
        'extraction_ms':{'mean':float(np.mean(timings)),'p50':float(np.median(timings)),
                         'p95':float(np.percentile(timings,95)),'first':timings[0]},
        'build_seconds_before_publish':time.perf_counter()-start}
    db.publish(clips,matrices,scaler,state,summaries,rebuild=args.rebuild)
    (out/'build_index.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(db.counts(),indent=2)); print(f"Index version: {state['version']}")


if __name__=='__main__': main()
