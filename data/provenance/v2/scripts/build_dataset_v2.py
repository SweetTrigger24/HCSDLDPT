import os
import sys
import json
import csv
import time
import shutil
import tempfile
import subprocess
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import soundfile as sf
import librosa
import imageio_ffmpeg

BASE_DIR = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2'
MANIFEST_PATH = os.path.join(BASE_DIR, 'scripts', 'curated_sources_v2.json')
CANDIDATES_DIR = os.path.join(BASE_DIR, 'candidates')
META_PATH = os.path.join(BASE_DIR, 'candidates_metadata.csv')
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()

TARGET_SR = 22050
CLIP_DURATIONS = [7.5, 8.0, 8.5, 9.0, 9.5]


def download_and_decode_to_mono_22k(src, tmpdir):
    raw_path = None
    wav_path = os.path.join(tmpdir, 'decoded.wav')

    if src['platform'] == 'youtube':
        url = f"https://www.youtube.com/watch?v={src['id']}"
        out_tmpl = os.path.join(tmpdir, 'raw.%(ext)s')
        cmd = [
            sys.executable, '-m', 'yt_dlp',
            '-f', 'bestaudio/best',
            '--download-sections', '*0-240',
            '--ffmpeg-location', FFMPEG_EXE,
            '--no-playlist',
            '--quiet', '--no-warnings',
            '-o', out_tmpl,
            url
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode != 0:
            cmd2 = [
                sys.executable, '-m', 'yt_dlp',
                '-f', 'bestaudio/best',
                '--no-playlist',
                '--quiet', '--no-warnings',
                '-o', out_tmpl,
                url
            ]
            res2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=180)
            if res2.returncode != 0:
                raise RuntimeError(f"yt-dlp failed: {res2.stderr[:180]}")

        for fn in os.listdir(tmpdir):
            if fn.startswith('raw.'):
                raw_path = os.path.join(tmpdir, fn)
                break
        if not raw_path:
            raise RuntimeError("No raw file downloaded")

    elif src['platform'] == 'internet_archive':
        encoded_file = urllib.parse.quote(src['file'])
        url = f"https://archive.org/download/{src['id']}/{encoded_file}"
        raw_path = os.path.join(tmpdir, 'raw_ia.mp3')
        req = urllib.request.Request(url, headers={'User-Agent': 'StringDatasetBuilderV2/1.0'})
        with urllib.request.urlopen(req, timeout=90) as resp, open(raw_path, 'wb') as out:
            shutil.copyfileobj(resp, out)
    else:
        raise ValueError(f"Unknown platform {src['platform']}")

    ff_cmd = [
        FFMPEG_EXE, '-y', '-loglevel', 'error',
        '-i', raw_path,
        '-t', '260',
        '-ac', '1',
        '-ar', str(TARGET_SR),
        '-acodec', 'pcm_s16le',
        wav_path
    ]
    r = subprocess.run(ff_cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(wav_path):
        raise RuntimeError(f"ffmpeg decode failed: {r.stderr[:180]}")

    y, sr = sf.read(wav_path, dtype='float32')
    if y.ndim > 1:
        y = np.mean(y, axis=1)
    return y, sr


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

    max_gap_frames = 0
    cur = 0
    for a in active:
        if not a:
            cur += 1
            if cur > max_gap_frames:
                max_gap_frames = cur
        else:
            cur = 0
    max_gap_sec = max_gap_frames * (512.0 / sr)

    if active_ratio < 0.84 or max_gap_sec > 1.1:
        return False, None

    flatness = librosa.feature.spectral_flatness(y=seg, n_fft=2048, hop_length=512)[0]
    flat_med = float(np.median(flatness))
    if flat_med > 0.22:
        return False, None

    centroid = librosa.feature.spectral_centroid(y=seg, sr=sr, n_fft=2048, hop_length=512)[0]
    cent_mean = float(np.mean(centroid))

    score = active_ratio * 2.0 - flat_med * 3.0 - (max_gap_sec * 0.5)
    return True, {
        'score': score,
        'rms_mean': rms_mean,
        'peak': peak,
        'active_ratio': active_ratio,
        'max_gap_sec': max_gap_sec,
        'flatness_med': flat_med,
        'centroid_mean': cent_mean
    }


def postprocess_clip(seg, sr):
    seg = seg.astype(np.float32, copy=True)
    seg -= np.mean(seg)
    peak = float(np.max(np.abs(seg)))
    if peak > 0.89:
        seg *= (0.89 / peak)
    elif 0 < peak < 0.22:
        seg *= (0.45 / peak)

    fade_len = int(0.015 * sr)
    if len(seg) > 2 * fade_len:
        t = np.linspace(0, np.pi, fade_len, dtype=np.float32)
        fade_in = 0.5 * (1.0 - np.cos(t))
        fade_out = fade_in[::-1]
        seg[:fade_len] *= fade_in
        seg[-fade_len:] *= fade_out

    return np.clip(seg, -0.99, 0.99)


def process_source(inst, idx, src):
    out_dir = os.path.join(CANDIDATES_DIR, inst)
    os.makedirs(out_dir, exist_ok=True)
    src_tag = f"{inst}_s{idx:02d}"
    n_want = src.get('clips', 3)

    existing = sorted([f for f in os.listdir(out_dir) if f.startswith(src_tag + '_') and f.endswith('.wav')])
    if len(existing) >= n_want:
        rows = []
        for fn in existing:
            fp = os.path.join(out_dir, fn)
            y, sr = sf.read(fp, dtype='float32')
            rows.append({
                'candidate_file': os.path.join(inst, fn).replace('\\', '/'),
                'instrument': inst,
                'group': 'bowed' if src['technique'] == 'arco' else 'plucked',
                'playing_technique': src['technique'],
                'style': src.get('style', ''),
                'duration_sec': round(len(y) / sr, 3),
                'sample_rate': sr,
                'channels': 1,
                'bit_depth': 16,
                'source_platform': src['platform'],
                'source_id': src['id'],
                'source_title': src['title'],
                'performer': src['performer'],
                'start_sec': -1.0,
                'end_sec': -1.0,
                'rms_mean': round(float(np.sqrt(np.mean(y**2))), 5),
                'peak_amp': round(float(np.max(np.abs(y))), 5),
                'active_ratio': 1.0,
                'flatness_med': round(float(np.median(librosa.feature.spectral_flatness(y=y, n_fft=2048, hop_length=512))), 5),
                'centroid_mean': round(float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=2048, hop_length=512))), 2),
            })
        return rows, f"CACHED {src_tag} ({len(rows)} clips)"

    tmpdir = tempfile.mkdtemp(prefix='str_v2_')
    try:
        y, sr = download_and_decode_to_mono_22k(src, tmpdir)
        total_dur = len(y) / sr
        if total_dur < 22.0:
            return [], f"SKIP {src_tag}: too short ({total_dur:.1f}s)"

        margin_start = min(12.0, total_dur * 0.12)
        margin_end = min(12.0, total_dur * 0.12)
        usable = total_dur - margin_start - margin_end
        if usable < 12.0:
            margin_start = 3.0
            margin_end = 3.0
            usable = total_dur - 6.0

        step = usable / max(n_want, 1)
        chosen_intervals = []
        rows = []

        for c in range(n_want):
            clip_dur = CLIP_DURATIONS[(idx + c) % len(CLIP_DURATIONS)]
            anchor = margin_start + c * step + max(0.0, (step - clip_dur) * 0.3)

            best_seg = None
            best_stats = None
            best_start = None

            for offset in [0.0, 2.0, -2.0, 4.0, -4.0, 6.0, -6.0, 9.0, -9.0]:
                st = anchor + offset
                en = st + clip_dur
                if st < margin_start * 0.5 or en > total_dur - margin_end * 0.5:
                    continue
                if any(not (en + 1.5 <= cs or st >= ce + 1.5) for cs, ce in chosen_intervals):
                    continue
                s_idx = int(round(st * sr))
                e_idx = int(round(en * sr))
                seg = y[s_idx:e_idx]
                ok, stats = evaluate_window(seg, sr)
                if ok:
                    if best_stats is None or stats['score'] > best_stats['score']:
                        best_seg = seg
                        best_stats = stats
                        best_start = st
                    if stats['active_ratio'] >= 0.94 and stats['flatness_med'] <= 0.08:
                        break

            if best_seg is not None:
                chosen_intervals.append((best_start, best_start + clip_dur))
                clean_seg = postprocess_clip(best_seg, sr)
                fn = f"{src_tag}_c{len(rows)+1:02d}.wav"
                fp = os.path.join(out_dir, fn)
                sf.write(fp, clean_seg, sr, subtype='PCM_16')
                rows.append({
                    'candidate_file': os.path.join(inst, fn).replace('\\', '/'),
                    'instrument': inst,
                    'group': 'bowed' if src['technique'] == 'arco' else 'plucked',
                    'playing_technique': src['technique'],
                    'style': src.get('style', ''),
                    'duration_sec': round(len(clean_seg) / sr, 3),
                    'sample_rate': sr,
                    'channels': 1,
                    'bit_depth': 16,
                    'source_platform': src['platform'],
                    'source_id': src['id'],
                    'source_title': src['title'],
                    'performer': src['performer'],
                    'start_sec': round(best_start, 2),
                    'end_sec': round(best_start + len(clean_seg) / sr, 2),
                    'rms_mean': round(float(np.sqrt(np.mean(clean_seg**2))), 5),
                    'peak_amp': round(float(np.max(np.abs(clean_seg))), 5),
                    'active_ratio': round(best_stats['active_ratio'], 4),
                    'flatness_med': round(best_stats['flatness_med'], 5),
                    'centroid_mean': round(best_stats['centroid_mean'], 2),
                })

        return rows, f"OK {src_tag} ({src['id']}): {len(rows)}/{n_want} clips (dur={total_dur:.0f}s)"
    except Exception as e:
        return [], f"ERR {src_tag} ({src['id']}): {e}"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    with open(MANIFEST_PATH, 'r', encoding='utf-8') as f:
        manifest = json.load(f)

    jobs = []
    for inst, sources in manifest.items():
        for idx, src in enumerate(sources):
            jobs.append((inst, idx, src))

    print(f"Starting v2 download & smart slicing for {len(jobs)} curated solo tracks across 8 instruments...", flush=True)
    t0 = time.time()
    all_rows = []
    counts = {k: 0 for k in manifest.keys()}

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(process_source, inst, idx, src): (inst, idx) for inst, idx, src in jobs}
        done = 0
        for fut in as_completed(futs):
            done += 1
            inst, idx = futs[fut]
            rows, msg = fut.result()
            all_rows.extend(rows)
            counts[inst] += len(rows)
            if done % 15 == 0 or msg.startswith('ERR') or done == len(jobs):
                print(f"[{done:3d}/{len(jobs)}] {msg} | totals={counts}", flush=True)

    all_rows.sort(key=lambda r: (r['instrument'], r['candidate_file']))
    if all_rows:
        fieldnames = list(all_rows[0].keys())
        with open(META_PATH, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(all_rows)

    elapsed = time.time() - t0
    print(f"\nDONE v2 slicing in {elapsed:.1f}s! Total candidate clips: {len(all_rows)}", flush=True)
    for k, v in counts.items():
        print(f"  {k:30s}: {v} clips", flush=True)


if __name__ == '__main__':
    main()
