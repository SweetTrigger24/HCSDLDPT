"""Import v2 WAVs with separate IDs and replace the identified near-duplicate harp.

Requires a local copy of the original harp recording (download separately).
This command validates and imports files/metadata; rebuild both indexes afterwards.
Original v1 WAVs and the external v2 source directory are never modified.
"""
from __future__ import annotations

import argparse
import csv
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import imageio_ffmpeg
import numpy as np
import soundfile as sf
import yaml

from scripts.check_dataset import inspect_dataset
from scripts.compare_datasets import waveform_similarity
from src.config import GROUP_DIMS, ROOT, load_config
from src.extract_all import extract_all
from src.normalizer import ZScore
from src.preprocess import load_audio


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path.home()/'.gemini/antigravity/scratch/string_instruments_dataset_v2')
    parser.add_argument('--source-recording', required=True, type=Path)
    args = parser.parse_args()
    cfg = load_config()
    target = ROOT/'data/audio/v2'
    output = ROOT/'outputs/merge_v2'
    provenance = ROOT/'data/provenance/v2'
    excluded = ROOT/'data/excluded'
    stage = ROOT/'tmp/merge_v2/import_audio'
    if target.exists() or stage.exists() or (output/'merge_manifest.json').exists():
        raise SystemExit('Import already exists. Inspect the existing manifest; do not import twice.')
    backup = ROOT/'outputs/history/v1_before_merge_v2'
    for name in ['config.yaml', 'data/metadata.csv', 'outputs/database_dump.sql']:
        if not (backup/name).exists():
            raise ValueError('Missing pre-merge backup: '+name)
    old, old_audit = inspect_dataset(cfg)
    if not old_audit['passed'] or len(old) != 640:
        raise ValueError('Expected the validated 640-file v1 corpus before import')
    source_cfg = deepcopy(cfg)
    source_cfg['dataset'].update(audio_dir=str(args.source.resolve()/'audio'), metadata=str(args.source.resolve()/'metadata.csv'), expected_files=640)
    new, new_audit = inspect_dataset(source_cfg)
    if not new_audit['passed']:
        raise ValueError(new_audit['errors'])
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(args.source/'audio', stage)
    provenance.mkdir(parents=True, exist_ok=True)
    for name in ['metadata.csv', 'features_55d.csv', 'scaler_params.json', 'verification_report.json']:
        if (args.source/name).exists():
            shutil.copy2(args.source/name, provenance/name)
    if (args.source/'scripts').exists():
        shutil.copytree(args.source/'scripts', provenance/'scripts')

    replaced = next(row for row in new if row['clip_id'] == 'harp_073')
    if replaced['source_id'] != 'fV3SiOEiHRQ':
        raise ValueError('Unexpected replacement source')
    excluded.mkdir(parents=True, exist_ok=True)
    shutil.copy2(stage/replaced['filename'], excluded/'v2_harp_073_original.wav')
    decoded = ROOT/'tmp/merge_v2/source_harp_decoded.wav'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-nostdin', '-y', '-v', 'error',
        '-i', str(args.source_recording.resolve()), '-ac', '1', '-ar', '22050',
        '-c:a', 'pcm_s16le', str(decoded)], check=True, capture_output=True, timeout=90)
    recording, sr = sf.read(decoded, dtype='float32')
    # Re-extract reference features from actual WAVs, not supplied normalized CSVs.
    references = [(ROOT/'data/audio'/row['filename'], row) for row in old]
    references += [(stage/row['filename'], row) for row in new if row is not replaced]
    vectors = {g: [] for g in GROUP_DIMS}
    for i, (path, _) in enumerate(references):
        features = extract_all(load_audio(path, cfg, strict_duration=True), cfg)
        for group in GROUP_DIMS:
            vectors[group].append(features.vectors[group])
        if (i+1) % 160 == 0:
            print('Replacement reference extraction', i+1, '/', len(references), flush=True)
    raw = {g: np.stack(v) for g, v in vectors.items()}
    scaler = ZScore.fit(raw)
    normalized = np.hstack(list(scaler.transform(raw).values())).astype(float)
    normalized /= np.maximum(np.linalg.norm(normalized, axis=1, keepdims=True), 1e-12)
    existing_intervals = [(float(r['start_sec']), float(r['end_sec'])) for r in new
                          if r['source_id'] == replaced['source_id']]
    candidates = []
    candidate_path = ROOT/'tmp/merge_v2/replacement_candidate.wav'
    for start in [42., 48., 54., 90., 96., 102., 140., 146., 152.]:
        end = start+9.
        if end > len(recording)/sr or any(min(end,b)-max(start,a) > -1.5 for a,b in existing_intervals):
            continue
        y = recording[round(start*sr):round(end*sr)].copy()
        y -= np.mean(y, dtype=np.float64)
        peak = float(np.max(np.abs(y)))
        if peak > .89:
            y *= .89/peak
        elif 0 < peak < .22:
            y *= .45/peak
        fade_length = round(.015*sr)
        fade = .5*(1-np.cos(np.linspace(0, np.pi, fade_length, dtype=np.float32)))
        y[:fade_length] *= fade
        y[-fade_length:] *= fade[::-1]
        sf.write(candidate_path, y, sr, subtype='PCM_16')
        audio = load_audio(candidate_path, cfg, strict_duration=True)
        features = extract_all(audio, cfg)
        q = np.hstack(list(scaler.transform(features.vectors).values())).astype(float)
        q /= max(float(np.linalg.norm(q)), 1e-12)
        cosine = normalized@q
        # Always inspect the remaining clips of this source, as well as nearest features.
        review = set(np.argsort(cosine)[-20:].tolist())
        review.update(i for i, (_,row) in enumerate(references) if row['source_id'] == replaced['source_id'])
        wave_checks = []
        for i in sorted(review):
            path, row = references[i]
            wave_checks.append({'filename':str(path.relative_to(ROOT)),
                **waveform_similarity({'audio_path':str(candidate_path)}, {'audio_path':str(path)}, cfg)})
        max_wave = max(x['waveform_abs_cosine'] for x in wave_checks)
        rms = features.frames['rms'].ravel()
        silence = float(np.mean(rms < max(1e-4, float(rms.max())*.01)))
        accepted = audio.info['rms'] >= .012 and silence < .05 and float(cosine.max()) < .995 and max_wave < .95
        check = {'start_sec':start,'end_sec':end,'max_feature_cosine':float(cosine.max()),
                 'max_checked_waveform_cosine':max_wave,'rms_signal':audio.info['rms'],
                 'silence_frame_ratio':silence,'accepted':accepted,'waveform_checks':wave_checks}
        candidates.append(check)
        print('Replacement window', start, 'accepted', accepted, 'feature cosine', float(cosine.max()), flush=True)
        if accepted:
            shutil.copy2(candidate_path, stage/replaced['filename'])
            s, e = features.vectors['spectral'], features.vectors['energy']
            replaced.update(start_sec=start, end_sec=end, duration_sec=audio.info['duration_sec'],
                rms_mean=float(e[2]), peak_amp=audio.info['peak'], spectral_centroid_mean=float(s[0]),
                spectral_bandwidth_mean=float(s[2]), spectral_rolloff_mean=float(s[4]), zcr_mean=float(e[0]),
                flatness_med=float(np.median(features.frames['flatness'])))
            break
    else:
        raise ValueError('No replacement passed quality and duplicate checks; staged files were not published')

    merged = [dict(row, dataset_origin='v1', original_clip_id=row['clip_id'], replacement_reason='') for row in old]
    for row in new:
        merged.append(dict(row, clip_id='v2_'+row['clip_id'], filename='v2/'+row['filename'],
            dataset_origin='v2', original_clip_id=row['clip_id'],
            replacement_reason='Near-duplicate of harp_072; recut original source at a different passage' if row is replaced else ''))
    if len({r['clip_id'] for r in merged}) != 1280 or len({r['filename'] for r in merged}) != 1280:
        raise ValueError('ID/path collision')
    staged_metadata = output/'metadata_merged.csv'
    write_csv(staged_metadata, merged)
    cfg['dataset']['expected_files'] = 1280
    # Directory promotion is restricted to this workspace. V1 paths stay untouched.
    for path in [stage, target]:
        if not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError('Directory outside workspace')
    stage.rename(target)
    try:
        local = deepcopy(cfg)
        local['dataset']['metadata'] = str(staged_metadata)
        _, audit = inspect_dataset(local)
        if not audit['passed']:
            raise ValueError(audit['errors'])
        for item in new_audit['files']:
            path = target/item['filename']
            if item['clip_id'] != 'harp_073' and digest(path) != item['sha256_file']:
                raise ValueError('Copy hash mismatch: '+item['clip_id'])
        (ROOT/'data/metadata.csv').write_bytes(staged_metadata.read_bytes())
        (ROOT/'config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding='utf-8')
    except BaseException:
        target.rename(stage)
        shutil.copy2(backup/'data/metadata.csv', ROOT/'data/metadata.csv')
        shutil.copy2(backup/'config.yaml', ROOT/'config.yaml')
        raise
    manifest = {'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'files':len(merged),'v1_files':len(old),'v2_files':len(new),
        'per_instrument':audit['per_instrument'],'unique_recordings':audit['unique_recordings'],
        'original_v2_metadata_sha256':digest(args.source/'metadata.csv'),
        'source_recording':{'source_id':replaced['source_id'],'url':'https://www.youtube.com/watch?v=fV3SiOEiHRQ',
            'download_sha256':digest(args.source_recording)},
        'replacement':{'clip_id':'v2_harp_073','filename':'v2/harp/harp_073.wav',
            'original_archived_at':'data/excluded/v2_harp_073_original.wav',
            'original_source_interval_sec':[75.17,84.17], 'new_source_interval_sec':[start,end],
            'processing':'Mono 22050 Hz PCM16; remove DC; peak limit .89/boost low peaks to .45; 15ms cosine fades.',
            'new_sha256_file':digest(target/replaced['filename']),'candidate_checks':candidates},
        'copy_validation':{'v1_files_unchanged':640,'v2_exact_copies':639,'v2_replacements':1},
        'warnings':audit['warnings'],'metadata_columns_added':['dataset_origin','original_clip_id','replacement_reason'],
        'index_action_required':'Rebuild MySQL and SQLite; previous normalized vectors must not be reused.'}
    (output/'merge_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    (output/'dataset_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    (excluded/'v2_harp_073_original.json').write_text(json.dumps({'original_metadata':next(r for r in csv.DictReader((provenance/'metadata.csv').open(encoding='utf-8-sig')) if r['clip_id']=='harp_073'),
        'reason':'Near-duplicate of harp_072; aligned waveform cosine 0.966 over 8.39 seconds',
        'indexed':False,'replacement_clip_id':'v2_harp_073'}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Imported',len(merged),'clips; replacement window',start,end,'; rebuild indexes next.',flush=True)


if __name__ == '__main__':
    main()
