"""Validate every copied WAV and its metadata without trusting previous reports."""
from __future__ import annotations
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import numpy as np
import soundfile as sf

from src.config import load_config, project_path


def inspect_dataset(cfg: dict) -> tuple[list[dict], dict]:
    root = project_path(cfg["dataset"]["audio_dir"])
    with project_path(cfg["dataset"]["metadata"]).open(encoding="utf-8-sig",newline="") as handle:
        rows = list(csv.DictReader(handle))
    errors, warnings, manifest, seen, intervals = [], [], [], {}, {}
    if len({r["clip_id"] for r in rows}) != len(rows) or len({r["filename"] for r in rows}) != len(rows):
        errors.append("Metadata trùng clip_id/filename")
    for row in rows:
        try:
            p = (root/row["filename"]).resolve()
            if not p.is_relative_to(root):
                raise ValueError("Đường dẫn vượt thư mục audio")
            info = sf.info(p)
            y,sr = sf.read(p,dtype="float32")
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            if digest in seen:
                raise ValueError(f"File trùng byte với {seen[digest]}")
            seen[digest] = row["clip_id"]
            if info.format != "WAV" or info.subtype != "PCM_16" or info.channels != 1 or sr != cfg["audio"]["sample_rate"]:
                raise ValueError("Không đạt WAV PCM_16 mono 22050Hz")
            if not cfg["dataset"]["min_seconds"] <= info.duration <= cfg["dataset"]["max_seconds"]:
                raise ValueError("Thời lượng ngoài 7–10s")
            if abs(info.duration-float(row["duration_sec"])) > 1/sr + 1e-4:
                raise ValueError("Thời lượng metadata không khớp WAV")
            if not np.isfinite(y).all() or np.sqrt(np.mean(y.astype(float)**2)) < cfg["audio"]["min_rms"]:
                raise ValueError("NaN/Inf hoặc im lặng")
            if np.max(np.abs(y)) >= 0.999:
                raise ValueError("Phát hiện mẫu sát clipping")
            if row["group"] not in {"bowed","plucked"} or not row["source_id"]:
                raise ValueError("Thiếu nhóm hoặc nguồn")
            key = row["source_platform"]+"::"+row["source_id"]
            start,end = float(row["start_sec"]),float(row["end_sec"])
            if abs(end-start-info.duration) > 0.03:
                raise ValueError("Mốc cắt không khớp thời lượng")
            for a,b,c in intervals.get(key,[]):
                if min(b,end)-max(a,start) > 0.03:
                    warnings.append(f"Đoạn chồng lấn {min(b,end)-max(a,start):.2f}s: {c} và {row['clip_id']}")
            intervals.setdefault(key,[]).append((start,end,row["clip_id"]))
            manifest.append({"clip_id":row["clip_id"],"filename":row["filename"],
                "sha256_file":digest,"duration_sec":info.duration,"bytes":p.stat().st_size})
        except Exception as exc:
            errors.append(f"{row['clip_id']}: {exc}")
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*.wav")}
    declared = {r["filename"].replace('\\','/') for r in rows}
    if actual != declared:
        errors.append(f"WAV và metadata khác nhau: thiếu {len(declared-actual)}, thừa {len(actual-declared)}")
    if len(rows) < cfg["dataset"]["min_files"]:
        errors.append("Chưa đủ 500 file")
    if len(rows) != cfg["dataset"]["expected_files"]:
        errors.append("Số lượng khác expected_files trong config.yaml")
    report = {"passed":not errors,"total_clips":len(rows),"per_instrument":dict(Counter(r['instrument'] for r in rows)),
        "unique_recordings":len(intervals),"duration_range_sec":[min((m['duration_sec'] for m in manifest),default=0),max((m['duration_sec'] for m in manifest),default=0)],
        "audio_bytes":sum(m["bytes"] for m in manifest),"errors":errors,"warnings":warnings,"files":manifest,
        "scope":"Kiểm tra kỹ thuật; không chứng minh tự động nội dung độc tấu hoặc quyền sử dụng bản thu."}
    return rows,report


def main() -> None:
    cfg=load_config(); _,report=inspect_dataset(cfg)
    out=project_path(cfg["paths"]["outputs"])/"dataset_audit.json"; out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!='files'},ensure_ascii=False,indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
