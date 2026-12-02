import os
import json
import csv
import shutil
import warnings
from collections import defaultdict, Counter

import numpy as np
import soundfile as sf
import librosa
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import KNeighborsClassifier, NearestNeighbors
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, GroupKFold, cross_val_score

warnings.filterwarnings('ignore')

V1_META = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset\metadata.csv'
BASE_DIR = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2'
CAND_DIR = os.path.join(BASE_DIR, 'candidates')
CAND_META = os.path.join(BASE_DIR, 'candidates_metadata.csv')
FINAL_AUDIO_DIR = os.path.join(BASE_DIR, 'audio')
FINAL_META_PATH = os.path.join(BASE_DIR, 'metadata.csv')
FINAL_FEAT_PATH = os.path.join(BASE_DIR, 'features_55d.csv')
SCALER_PATH = os.path.join(BASE_DIR, 'scaler_params.json')
REPORT_PATH = os.path.join(BASE_DIR, 'verification_report.json')

INSTRUMENTS = [
    'violin', 'viola', 'cello', 'double_bass',
    'classical_guitar', 'steel_string_acoustic_guitar', 'harp', 'mandolin'
]
TARGET_PER_CLASS = 80
SR = 22050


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
    vec = np.concatenate([
        np.mean(mfcc, axis=1), np.std(mfcc, axis=1),
        np.mean(chroma, axis=1),
        [np.mean(cent), np.std(cent)],
        [np.mean(bw), np.std(bw)],
        [np.mean(roll), np.std(roll)],
        [np.mean(zcr), np.std(zcr)],
        [np.mean(rms), np.std(rms)],
        np.mean(contrast, axis=1),
    ]).astype(np.float64)
    assert len(vec) == 55
    return vec


def get_feature_names():
    names = []
    names += [f'mfcc_{i}_mean' for i in range(1, 14)]
    names += [f'mfcc_{i}_std' for i in range(1, 14)]
    names += [f'chroma_{i}_mean' for i in range(1, 13)]
    names += ['spectral_centroid_mean', 'spectral_centroid_std']
    names += ['spectral_bandwidth_mean', 'spectral_bandwidth_std']
    names += ['spectral_rolloff_mean', 'spectral_rolloff_std']
    names += ['zcr_mean', 'zcr_std']
    names += ['rms_mean', 'rms_std']
    names += [f'spectral_contrast_{i}_mean' for i in range(1, 8)]
    return names


def check_technical_integrity(fp):
    info = sf.info(fp)
    if info.format != 'WAV' or info.subtype != 'PCM_16':
        return False, f"Bad format {info.format}/{info.subtype}", None
    if info.samplerate != SR or info.channels != 1:
        return False, f"Bad sr/ch {info.samplerate}/{info.channels}", None
    dur = info.frames / info.samplerate
    if not (7.0 <= dur <= 10.0):
        return False, f"Bad duration {dur:.3f}s", None
    y, sr = sf.read(fp, dtype='float32')
    if np.any(np.isnan(y)) or np.any(np.isinf(y)):
        return False, "NaN/Inf", None
    peak = float(np.max(np.abs(y)))
    rms = float(np.sqrt(np.mean(y**2)))
    if peak >= 0.998 or rms < 0.010:
        return False, f"Bad level peak={peak:.3f} rms={rms:.4f}", None
    return True, "OK", y


def write_csv(path, rows):
    if not rows:
        return
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    v1_sources = set()
    if os.path.exists(V1_META):
        with open(V1_META, 'r', encoding='utf-8-sig') as f:
            v1_sources = {r['source_id'] for r in csv.DictReader(f)}

    with open(CAND_META, 'r', encoding='utf-8') as f:
        cand_rows = list(csv.DictReader(f))
    print(f"Loaded {len(cand_rows)} v2 candidate clips", flush=True)

    valid_rows, valid_vecs, rejected_tech = [], [], []
    for i, row in enumerate(cand_rows):
        if row['source_id'] in v1_sources:
            rejected_tech.append((row['candidate_file'], 'overlap_with_v1'))
            continue
        fp = os.path.join(CAND_DIR, row['candidate_file'].replace('/', os.sep))
        if not os.path.exists(fp):
            rejected_tech.append((row['candidate_file'], 'missing'))
            continue
        ok, msg, y = check_technical_integrity(fp)
        if not ok:
            rejected_tech.append((row['candidate_file'], msg))
            continue
        vec = extract_55_features(y, SR)
        if np.any(np.isnan(vec)) or np.any(np.isinf(vec)):
            rejected_tech.append((row['candidate_file'], 'NaN feature'))
            continue
        valid_rows.append(row)
        valid_vecs.append(vec)
        if (i + 1) % 150 == 0:
            print(f"  Verified & extracted features for {i+1}/{len(cand_rows)} clips...", flush=True)

    print(f"Technical QA passed: {len(valid_rows)} | rejected: {len(rejected_tech)}", flush=True)

    X_all = np.vstack(valid_vecs)
    X_std = StandardScaler().fit_transform(X_all)

    subgroups = [
        f"{r['instrument']}_{r['playing_technique']}" if r['instrument'] == 'double_bass' else r['instrument']
        for r in valid_rows
    ]
    centroid_dist = np.zeros(len(valid_rows))
    for sg in set(subgroups):
        idxs = [i for i, s in enumerate(subgroups) if s == sg]
        c = np.median(X_std[idxs], axis=0)
        for i in idxs:
            centroid_dist[i] = float(np.linalg.norm(X_std[i] - c))

    for inst in INSTRUMENTS:
        n_avail = sum(1 for r in valid_rows if r['instrument'] == inst)
        print(f"  Available valid v2 candidates for {inst:30s}: {n_avail}", flush=True)

    selected_indices = []
    pruned_info = {}

    for inst in INSTRUMENTS:
        inst_idxs = [i for i, r in enumerate(valid_rows) if r['instrument'] == inst]
        if inst == 'double_bass':
            arco = sorted([i for i in inst_idxs if valid_rows[i]['playing_technique'] == 'arco'], key=lambda i: centroid_dist[i])
            pizz = sorted([i for i in inst_idxs if valid_rows[i]['playing_technique'] == 'pizzicato'], key=lambda i: centroid_dist[i])

            def pick_diverse(pool, target):
                by_s = defaultdict(list)
                for i in pool:
                    by_s[valid_rows[i]['source_id']].append(i)
                picked = []
                while len(picked) < target:
                    added = False
                    for sid in sorted(by_s.keys()):
                        if by_s[sid]:
                            picked.append(by_s[sid].pop(0))
                            added = True
                            if len(picked) == target:
                                break
                    if not added:
                        break
                return picked

            n_pizz = min(35, len(pizz))
            n_arco = min(TARGET_PER_CLASS - n_pizz, len(arco))
            if n_arco + n_pizz < TARGET_PER_CLASS:
                rem = TARGET_PER_CLASS - (n_arco + n_pizz)
                if len(pizz) > n_pizz:
                    n_pizz = min(len(pizz), n_pizz + rem)
                elif len(arco) > n_arco:
                    n_arco = min(len(arco), n_arco + rem)
            chosen_idx = pick_diverse(arco, n_arco) + pick_diverse(pizz, n_pizz)
        else:
            dists = [centroid_dist[i] for i in inst_idxs]
            dist_thresh = float(np.percentile(dists, 90)) if len(inst_idxs) > TARGET_PER_CLASS else 1e9
            clean_by_src = defaultdict(list)
            extra_by_src = defaultdict(list)
            for i in sorted(inst_idxs, key=lambda idx: centroid_dist[idx]):
                sid = valid_rows[i]['source_id']
                if centroid_dist[i] <= dist_thresh:
                    clean_by_src[sid].append(i)
                else:
                    extra_by_src[sid].append(i)
            chosen_idx = []
            while len(chosen_idx) < TARGET_PER_CLASS:
                added = False
                for sid in sorted(clean_by_src.keys()):
                    if clean_by_src[sid]:
                        chosen_idx.append(clean_by_src[sid].pop(0))
                        added = True
                        if len(chosen_idx) == TARGET_PER_CLASS:
                            break
                if not added:
                    break
            if len(chosen_idx) < TARGET_PER_CLASS:
                leftovers = sorted([i for idxs in extra_by_src.values() for i in idxs], key=lambda idx: centroid_dist[idx])
                chosen_idx.extend(leftovers[:TARGET_PER_CLASS - len(chosen_idx)])

        pruned_info[inst] = {'available': len(inst_idxs), 'selected': len(chosen_idx), 'pruned_outliers': len(inst_idxs) - len(chosen_idx)}
        selected_indices.extend(chosen_idx)

    if os.path.exists(FINAL_AUDIO_DIR):
        shutil.rmtree(FINAL_AUDIO_DIR)
    os.makedirs(FINAL_AUDIO_DIR, exist_ok=True)

    feat_names = get_feature_names()
    final_meta_rows, final_feat_rows, X_final, y_final, groups_final = [], [], [], [], []

    for inst in INSTRUMENTS:
        os.makedirs(os.path.join(FINAL_AUDIO_DIR, inst), exist_ok=True)
        inst_sel = [i for i in selected_indices if valid_rows[i]['instrument'] == inst]
        inst_sel.sort(key=lambda i: (valid_rows[i]['playing_technique'], valid_rows[i]['source_id'], float(valid_rows[i]['start_sec'])))

        for seq, idx in enumerate(inst_sel, 1):
            row = valid_rows[idx]
            vec = X_all[idx]
            clip_id = f"{inst}_{seq:03d}"
            rel_path = f"{inst}/{clip_id}.wav"
            src_fp = os.path.join(CAND_DIR, row['candidate_file'].replace('/', os.sep))
            dst_fp = os.path.join(FINAL_AUDIO_DIR, inst, f"{clip_id}.wav")
            shutil.copy2(src_fp, dst_fp)

            info = sf.info(dst_fp)
            assert info.format == 'WAV' and info.subtype == 'PCM_16' and info.samplerate == SR and info.channels == 1
            dur = round(info.frames / info.samplerate, 3)
            assert 7.0 <= dur <= 10.0

            final_meta_rows.append({
                'clip_id': clip_id, 'filename': rel_path, 'instrument': inst,
                'group': row['group'], 'playing_technique': row['playing_technique'],
                'style': row['style'], 'duration_sec': dur, 'sample_rate': SR,
                'channels': 1, 'bit_depth': 16,
                'source_platform': row['source_platform'], 'source_id': row['source_id'],
                'source_title': row['source_title'], 'performer': row['performer'],
                'start_sec': float(row['start_sec']), 'end_sec': float(row['end_sec']),
                'rms_mean': round(float(vec[46]), 5), 'peak_amp': float(row['peak_amp']),
                'spectral_centroid_mean': round(float(vec[38]), 2),
                'spectral_bandwidth_mean': round(float(vec[40]), 2),
                'spectral_rolloff_mean': round(float(vec[42]), 2),
                'zcr_mean': round(float(vec[44]), 5),
                'flatness_med': float(row['flatness_med']),
            })
            feat_rec = {'clip_id': clip_id, 'instrument': inst, 'playing_technique': row['playing_technique']}
            for fn, val in zip(feat_names, vec):
                feat_rec[fn] = round(float(val), 6)
            final_feat_rows.append(feat_rec)
            X_final.append(vec)
            y_final.append(inst)
            groups_final.append(f"{inst}::{row['source_id']}")

    X_final = np.vstack(X_final)
    y_final = np.array(y_final)
    groups_final = np.array(groups_final)

    # Assert 0 overlap with v1!
    v2_sources = {r['source_id'] for r in final_meta_rows}
    overlap_v1 = v2_sources & v1_sources
    assert len(overlap_v1) == 0, f"Overlap with v1 detected: {overlap_v1}"

    write_csv(FINAL_META_PATH, final_meta_rows)
    write_csv(FINAL_FEAT_PATH, final_feat_rows)

    scaler = StandardScaler()
    X_final_std = scaler.fit_transform(X_final)
    with open(SCALER_PATH, 'w', encoding='utf-8') as f:
        json.dump({
            'feature_names': feat_names,
            'mean': [round(float(x), 8) for x in scaler.mean_],
            'std': [round(float(x), 8) for x in scaler.scale_]
        }, f, indent=2)

    norms = np.linalg.norm(X_final_std, axis=1, keepdims=True) + 1e-12
    X_unit = X_final_std / norms
    sim_mat = X_unit @ X_unit.T
    np.fill_diagonal(sim_mat, -1.0)
    max_cos_sim = float(np.max(sim_mat))
    near_dups = int(np.sum(sim_mat > 0.995) // 2)

    nn_cos = NearestNeighbors(n_neighbors=6, metric='cosine').fit(X_final_std)
    _, indices_cos = nn_cos.kneighbors(X_final_std)
    p5_per_class, p1_per_class = defaultdict(list), defaultdict(list)
    for i in range(len(y_final)):
        nbrs = [j for j in indices_cos[i] if j != i][:5]
        hits = [1 if y_final[j] == y_final[i] else 0 for j in nbrs]
        p5_per_class[y_final[i]].append(float(np.mean(hits)))
        p1_per_class[y_final[i]].append(float(hits[0]))

    overall_p5 = float(np.mean([v for vals in p5_per_class.values() for v in vals]))
    overall_p1 = float(np.mean([v for vals in p1_per_class.values() for v in vals]))

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    knn_acc = float(np.mean(cross_val_score(KNeighborsClassifier(n_neighbors=5, metric='cosine'), X_final_std, y_final, cv=skf)))
    rf_acc = float(np.mean(cross_val_score(RandomForestClassifier(n_estimators=200, random_state=42), X_final_std, y_final, cv=skf)))

    gkf = GroupKFold(n_splits=5)
    knn_group_acc = float(np.mean(cross_val_score(KNeighborsClassifier(n_neighbors=5, metric='cosine'), X_final_std, y_final, cv=gkf, groups=groups_final)))
    rf_group_acc = float(np.mean(cross_val_score(RandomForestClassifier(n_estimators=200, random_state=42), X_final_std, y_final, cv=gkf, groups=groups_final)))

    per_class_stats = {}
    for inst in INSTRUMENTS:
        sub = [r for r in final_meta_rows if r['instrument'] == inst]
        durs = [r['duration_sec'] for r in sub]
        per_class_stats[inst] = {
            'count': len(sub),
            'unique_sources': len(set(r['source_id'] for r in sub)),
            'unique_performers': len(set(r['performer'] for r in sub)),
            'techniques': dict(Counter(r['playing_technique'] for r in sub)),
            'styles': dict(Counter(r['style'] for r in sub)),
            'duration_min': min(durs),
            'duration_mean': round(float(np.mean(durs)), 2),
            'duration_max': max(durs),
            'spectral_centroid_mean_hz': round(float(np.mean([r['spectral_centroid_mean'] for r in sub])), 1),
            'spectral_bandwidth_mean_hz': round(float(np.mean([r['spectral_bandwidth_mean'] for r in sub])), 1),
            'spectral_rolloff_mean_hz': round(float(np.mean([r['spectral_rolloff_mean'] for r in sub])), 1),
            'zcr_mean': round(float(np.mean([r['zcr_mean'] for r in sub])), 4),
            'rms_mean': round(float(np.mean([r['rms_mean'] for r in sub])), 4),
            'top5_precision': round(float(np.mean(p5_per_class[inst])), 4),
            'top1_accuracy': round(float(np.mean(p1_per_class[inst])), 4),
        }

    all_durs = [r['duration_sec'] for r in final_meta_rows]
    report = {
        'dataset_version': 'v2_high_diversity_disjoint_from_v1',
        'total_clips': len(final_meta_rows),
        'total_unique_sources': len(v2_sources),
        'overlap_with_v1_sources': len(overlap_v1),
        'technical_compliance': {
            'format': 'WAV PCM_16',
            'sample_rate_hz': SR,
            'channels': 1,
            'duration_range_sec': [min(all_durs), max(all_durs)],
            'all_passed_100pct': True,
            'rejected_candidates_tech': len(rejected_tech),
            'pruned_by_class': pruned_info,
        },
        'duplicate_check': {
            'max_pairwise_cosine_sim': round(max_cos_sim, 5),
            'near_duplicate_pairs_gt_0_995': near_dups
        },
        'acoustic_verification_metrics': {
            'loo_top5_retrieval_precision_at_5': round(overall_p5, 4),
            'loo_top1_retrieval_accuracy': round(overall_p1, 4),
            'stratified_5fold_knn_cosine_acc': round(knn_acc, 4),
            'stratified_5fold_rf_acc': round(rf_acc, 4),
            'unseen_recording_group_5fold_knn_acc': round(knn_group_acc, 4),
            'unseen_recording_group_5fold_rf_acc': round(rf_group_acc, 4),
        },
        'per_class_summary': per_class_stats
    }
    with open(REPORT_PATH, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("\n================ V2 FINAL VERIFICATION SUMMARY ================", flush=True)
    print(f"Total verified v2 WAV clips: {report['total_clips']} | Unique sources: {len(v2_sources)} | Overlap with v1: {len(overlap_v1)}")
    print(f"Near-duplicate pairs (>0.995 cos): {near_dups} (max sim={max_cos_sim:.4f})")
    print(f"LOO Top-5 P@5 (55d cos): {overall_p5*100:.2f}% | Top-1: {overall_p1*100:.2f}%")
    print(f"Stratified 5-Fold CV -> kNN: {knn_acc*100:.2f}% | RF: {rf_acc*100:.2f}%")
    print(f"Unseen-Source Group 5-Fold CV -> kNN: {knn_group_acc*100:.2f}% | RF: {rf_group_acc*100:.2f}%")
    print(f"{'Instrument':30s} | {'N':>3s} | {'Src':>3s} | {'Cent(Hz)':>8s} | {'Roll(Hz)':>8s} | {'ZCR':>6s} | {'P@5':>6s}")
    for inst in INSTRUMENTS:
        s = per_class_stats[inst]
        print(f"{inst:30s} | {s['count']:3d} | {s['unique_sources']:3d} | {s['spectral_centroid_mean_hz']:8.1f} | {s['spectral_rolloff_mean_hz']:8.1f} | {s['zcr_mean']:6.4f} | {s['top5_precision']*100:5.1f}%")


if __name__ == '__main__':
    main()
