import os
import sys
import csv
import json
import time
import shutil
import tempfile
import warnings
import subprocess
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import soundfile as sf
import librosa
import imageio_ffmpeg
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import pairwise_distances

warnings.filterwarnings('ignore')

BASE_DIR = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_test_set'
MANIFEST_PATH = os.path.join(BASE_DIR, 'scripts', 'curated_test_sources.json')
V1_DIR = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset'
V2_DIR = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2'
META_PATH = os.path.join(BASE_DIR, 'test_metadata.csv')
EVAL_PATH = os.path.join(BASE_DIR, 'test_evaluation_report.json')
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
SR = 22050
CLIP_DUR = 8.5  # Clean 8.5s inside 7-10s

GROUPS = {
    'timbre': list(range(0, 26)),
    'pitch': list(range(26, 38)),
    'spectral': list(range(38, 44)) + list(range(48, 55)),
    'energy': list(range(44, 48)),
}
WEIGHTS = {'timbre': 0.50, 'pitch': 0.05, 'spectral': 0.35, 'energy': 0.10}


def extract_55_features(y, sr=SR):
    n_fft, hop = 2048, 512
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, n_fft=n_fft, hop_length=hop, window='hann')
    chroma = librosa.feature.chroma_stft(y=y, sr=sr, n_chroma=12, n_fft=n_fft, hop_length=hop, window='hann')
    cent = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=n_fft, hop_length=hop, window='hann')[0]
    bw = librosa.feature.spectral_bandwidth(y=y, sr=sr, p=2, n_fft=n_fft, hop_length=hop, window='hann')[0]
    roll = librosa.feature.spectral_rolloff(y=y, sr=sr, roll_percent=0.85, n_fft=n_fft, hop_length=hop, window='hann')[0]
    zcr = librosa.feature.zero_crossing_rate(y=y, frame_length=n_fft, hop_length=hop)[0]
    rms = librosa.feature.rms(y=y, frame_length=n_fft, hop_length=hop)[0]
    contrast = librosa.feature.spectral_contrast(y=y, sr=sr, n_fft=n_fft, hop_length=hop, n_bands=6, quantile=0.02, window='hann')
    return np.concatenate([
        np.mean(mfcc, axis=1), np.std(mfcc, axis=1),
        np.mean(chroma, axis=1),
        [np.mean(cent), np.std(cent)],
        [np.mean(bw), np.std(bw)],
        [np.mean(roll), np.std(roll)],
        [np.mean(zcr), np.std(zcr)],
        [np.mean(rms), np.std(rms)],
        np.mean(contrast, axis=1),
    ]).astype(np.float64)


def evaluate_window(seg, sr):
    if len(seg) < int(7.0 * sr):
        return False, None
    rms = librosa.feature.rms(y=seg, frame_length=2048, hop_length=512)[0]
    rms_mean = float(np.mean(rms))
    rms_med = float(np.median(rms))
    peak = float(np.max(np.abs(seg)))
    if rms_mean < 0.012 or peak < 0.05:
        return False, None
    thresh = max(0.005, 0.12 * rms_med)
    active = rms >= thresh
    active_ratio = float(np.mean(active))
    max_gap_frames, cur = 0, 0
    for a in active:
        if not a:
            cur += 1
            max_gap_frames = max(max_gap_frames, cur)
        else:
            cur = 0
    max_gap_sec = max_gap_frames * (512.0 / sr)
    if active_ratio < 0.85 or max_gap_sec > 1.0:
        return False, None
    flat_med = float(np.median(librosa.feature.spectral_flatness(y=seg, n_fft=2048, hop_length=512)[0]))
    if flat_med > 0.22:
        return False, None
    score = active_ratio * 2.0 - flat_med * 3.0 - max_gap_sec * 0.5
    return True, {'score': score, 'active_ratio': active_ratio, 'flatness_med': flat_med}


def postprocess(seg, sr):
    seg = seg.astype(np.float32, copy=True)
    seg -= np.mean(seg)
    pk = float(np.max(np.abs(seg)))
    if pk > 0.89:
        seg *= (0.89 / pk)
    elif 0 < pk < 0.22:
        seg *= (0.45 / pk)
    fade = int(0.015 * sr)
    if len(seg) > 2 * fade:
        t = np.linspace(0, np.pi, fade, dtype=np.float32)
        fi = 0.5 * (1.0 - np.cos(t))
        seg[:fade] *= fi
        seg[-fade:] *= fi[::-1]
    return np.clip(seg, -0.99, 0.99)


def download_one_clip(split, inst, seq, src):
    out_dir = os.path.join(BASE_DIR, split, inst)
    os.makedirs(out_dir, exist_ok=True)
    clip_id = f"test_{inst}_{seq:02d}"
    out_fp = os.path.join(out_dir, f"{clip_id}.wav")

    if os.path.exists(out_fp):
        info = sf.info(out_fp)
        y_ex, sr_ex = sf.read(out_fp, dtype='float32')
        actual_dur = round(info.frames / info.samplerate, 3)
        vec = extract_55_features(y_ex, sr_ex)
        flat_med = float(np.median(librosa.feature.spectral_flatness(y=y_ex, n_fft=2048, hop_length=512)[0]))
        rec = {
            'clip_id': clip_id, 'split': split, 'filename': f"{split}/{inst}/{clip_id}.wav",
            'instrument': inst, 'group': 'bowed' if src['technique'] == 'arco' else 'plucked',
            'playing_technique': src['technique'], 'expected_similar_to': src.get('expected_similar_to', inst),
            'duration_sec': actual_dur, 'sample_rate': sr_ex, 'channels': 1, 'bit_depth': 16,
            'source_id': src['id'], 'source_title': src['title'], 'performer': src['performer'],
            'rms_mean': round(float(vec[46]), 5), 'peak_amp': round(float(np.max(np.abs(y_ex))), 5),
            'spectral_centroid_mean': round(float(vec[38]), 1), 'spectral_rolloff_mean': round(float(vec[42]), 1),
            'zcr_mean': round(float(vec[44]), 4), 'flatness_med': round(flat_med, 5),
        }
        return (rec, vec), f"CACHED {clip_id}"

    tmpdir = tempfile.mkdtemp(prefix='tst_')
    try:
        url = f"https://www.youtube.com/watch?v={src['id']}"
        raw_tmpl = os.path.join(tmpdir, 'raw.%(ext)s')
        cmd = [
            sys.executable, '-m', 'yt_dlp', '-f', 'bestaudio/best',
            '--download-sections', '*15-75',
            '--ffmpeg-location', FFMPEG_EXE, '--no-playlist', '--quiet', '--no-warnings',
            '-o', raw_tmpl, url
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if res.returncode != 0:
            subprocess.run([
                sys.executable, '-m', 'yt_dlp', '-f', 'bestaudio/best',
                '--no-playlist', '--quiet', '--no-warnings', '-o', raw_tmpl, url
            ], capture_output=True, text=True, timeout=120, check=True)
        raw_fn = [f for f in os.listdir(tmpdir) if f.startswith('raw.')][0]
        dec_wav = os.path.join(tmpdir, 'dec.wav')
        subprocess.run([
            FFMPEG_EXE, '-y', '-loglevel', 'error',
            '-i', os.path.join(tmpdir, raw_fn),
            '-t', '90', '-ac', '1', '-ar', str(SR), '-acodec', 'pcm_s16le', dec_wav
        ], check=True, timeout=90)
        y, sr = sf.read(dec_wav, dtype='float32')
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        total_dur = len(y) / sr
        if total_dur < 10.0:
            return None, f"ERR {clip_id}: too short {total_dur:.1f}s"

        # Find cleanest 8.5s window across the downloaded excerpt
        dur_use = [7.5, 8.0, 8.5, 9.0, 9.5][(seq - 1) % 5]
        best_seg, best_stats, best_st = None, None, None
        max_st = max(1.0, total_dur - dur_use - 1.0)
        candidates_t = np.linspace(min(4.0, max_st * 0.2), max_st, 10)
        for st in candidates_t:
            seg = y[int(st * sr):int((st + dur_use) * sr)]
            ok, stats = evaluate_window(seg, sr)
            if ok and (best_stats is None or stats['score'] > best_stats['score']):
                best_seg, best_stats, best_st = seg, stats, float(st)
        if best_seg is None:
            st = min(5.0, max(0.0, total_dur - dur_use))
            best_seg = y[int(st * sr):int((st + dur_use) * sr)]
            best_stats = {'active_ratio': 1.0, 'flatness_med': float(np.median(librosa.feature.spectral_flatness(y=best_seg, n_fft=2048, hop_length=512)[0]))}
            best_st = st

        clean = postprocess(best_seg, sr)
        sf.write(out_fp, clean, sr, subtype='PCM_16')
        info = sf.info(out_fp)
        assert info.format == 'WAV' and info.subtype == 'PCM_16' and info.samplerate == SR and info.channels == 1
        actual_dur = round(info.frames / info.samplerate, 3)
        assert 7.0 <= actual_dur <= 10.0

        vec = extract_55_features(clean, sr)
        rec = {
            'clip_id': clip_id,
            'split': split,
            'filename': f"{split}/{inst}/{clip_id}.wav",
            'instrument': inst,
            'group': 'bowed' if src['technique'] == 'arco' else 'plucked',
            'playing_technique': src['technique'],
            'expected_similar_to': src.get('expected_similar_to', inst),
            'duration_sec': actual_dur,
            'sample_rate': SR,
            'channels': 1,
            'bit_depth': 16,
            'source_id': src['id'],
            'source_title': src['title'],
            'performer': src['performer'],
            'rms_mean': round(float(vec[46]), 5),
            'peak_amp': round(float(np.max(np.abs(clean))), 5),
            'spectral_centroid_mean': round(float(vec[38]), 1),
            'spectral_rolloff_mean': round(float(vec[42]), 1),
            'zcr_mean': round(float(vec[44]), 4),
            'flatness_med': round(best_stats['flatness_med'], 5),
        }
        return (rec, vec), f"OK {clip_id} ({src['id']}) dur={actual_dur}s cent={rec['spectral_centroid_mean']}Hz"
    except Exception as e:
        return None, f"ERR {clip_id} ({src['id']}): {e}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def load_index(idx_dir):
    fr = list(csv.DictReader(open(os.path.join(idx_dir, 'features_55d.csv'), encoding='utf-8-sig')))
    mr = list(csv.DictReader(open(os.path.join(idx_dir, 'metadata.csv'), encoding='utf-8-sig')))
    fcols = [k for k in fr[0] if k not in ('clip_id', 'instrument', 'playing_technique')]
    X = np.array([[float(r[c]) for c in fcols] for r in fr], dtype=np.float64)
    y = np.array([r['instrument'] for r in fr])
    sids = {r['source_id'] for r in mr}
    sc = StandardScaler().fit(X)
    return sc, sc.transform(X), y, sids


def query_4group(q_std, X_std):
    D = np.zeros(len(X_std), dtype=np.float64)
    for g, idxs in GROUPS.items():
        D += WEIGHTS[g] * (np.sum(np.abs(X_std[:, idxs] - q_std[idxs]), axis=1) / len(idxs))
    return D


def main():
    manifest = json.load(open(MANIFEST_PATH, encoding='utf-8'))
    jobs = []
    for split in ['in_distribution', 'out_of_distribution']:
        for inst, srcs in manifest[split].items():
            for seq, src in enumerate(srcs, 1):
                jobs.append((split, inst, seq, src))

    print(f"Downloading, slicing & verifying {len(jobs)} test clips...", flush=True)
    t0 = time.time()
    records, vecs, errors = [], [], []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(download_one_clip, sp, inst, seq, src) for sp, inst, seq, src in jobs]
        done = 0
        for fut in as_completed(futs):
            done += 1
            res, msg = fut.result()
            if res is not None:
                records.append(res[0])
                vecs.append(res[1])
            else:
                errors.append(msg)
            if done % 10 == 0 or msg.startswith('ERR') or done == len(jobs):
                print(f"[{done:2d}/{len(jobs)}] {msg}", flush=True)

    # Sort deterministically
    paired = sorted(zip(records, vecs), key=lambda x: (x[0]['split'], x[0]['instrument'], x[0]['clip_id']))
    records = [p[0] for p in paired]
    vecs = np.vstack([p[1] for p in paired])

    with open(META_PATH, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    # Benchmark against BOTH Dataset v1 and Dataset v2!
    eval_report = {'total_test_files': len(records), 'errors': errors, 'benchmarks': {}}
    test_sids = {r['source_id'] for r in records}

    for tag, idx_dir in [('against_v1_index', V1_DIR), ('against_v2_index', V2_DIR)]:
        sc, X_std, y_idx, idx_sids = load_index(idx_dir)
        overlap = test_sids & idx_sids
        assert len(overlap) == 0, f"Overlap with {tag}: {overlap}"

        Q_std = sc.transform(vecs)
        in_t1, in_p5 = [], []
        per_in_class = defaultdict(lambda: {'t1': [], 'p5': []})
        ood_summary = defaultdict(Counter)
        ood_details = defaultdict(list)

        for i, rec in enumerate(records):
            D = query_4group(Q_std[i], X_std)
            top5 = np.argsort(D)[:5]
            top5_insts = [str(y_idx[j]) for j in top5]
            top5_sims = [round(1.0 / (1.0 + float(D[j])), 4) for j in top5]
            if rec['split'] == 'in_distribution':
                t1 = 1 if top5_insts[0] == rec['instrument'] else 0
                p5 = sum(1 for x in top5_insts if x == rec['instrument']) / 5.0
                in_t1.append(t1); in_p5.append(p5)
                per_in_class[rec['instrument']]['t1'].append(t1)
                per_in_class[rec['instrument']]['p5'].append(p5)
            else:
                for inst_hit in top5_insts:
                    ood_summary[rec['instrument']][inst_hit] += 1
                ood_details[rec['instrument']].append({
                    'clip_id': rec['clip_id'], 'title': rec['source_title'],
                    'centroid_hz': rec['spectral_centroid_mean'],
                    'top5_instruments': top5_insts, 'top1_sim': top5_sims[0]
                })

        eval_report['benchmarks'][tag] = {
            'overlap_with_index': len(overlap),
            'in_distribution_n': len(in_t1),
            'in_distribution_top1_pct': round(float(np.mean(in_t1)) * 100, 2),
            'in_distribution_p5_pct': round(float(np.mean(in_p5)) * 100, 2),
            'per_in_class': {
                k: {'n': len(v['t1']), 'top1_pct': round(float(np.mean(v['t1'])) * 100, 1), 'p5_pct': round(float(np.mean(v['p5'])) * 100, 1)}
                for k, v in per_in_class.items()
            },
            'ood_top5_distribution': {k: dict(c.most_common()) for k, c in ood_summary.items()},
            'ood_details': dict(ood_details),
        }

    with open(EVAL_PATH, 'w', encoding='utf-8') as f:
        json.dump(eval_report, f, indent=2, ensure_ascii=False)

    print(f"\nDONE in {time.time()-t0:.1f}s! Built {len(records)} verified test WAVs (errors={len(errors)}).", flush=True)
    for tag, b in eval_report['benchmarks'].items():
        print(f"\n=== {tag} (overlap={b['overlap_with_index']}) ===")
        print(f"  In-Distribution (n={b['in_distribution_n']}): Top-1={b['in_distribution_top1_pct']}% | P@5={b['in_distribution_p5_pct']}%")
        print("  OOD Top-5 matches (out of 25 slots per OOD instrument):")
        for k, dist in b['ood_top5_distribution'].items():
            print(f"    {k:12s} -> {dist}")


if __name__ == '__main__':
    main()
