"""Bounded audio decoding and the exact same preprocessing offline and online."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import subprocess
import tempfile

import librosa
import numpy as np
import soundfile as sf


@dataclass
class AudioData:
    samples: np.ndarray
    sample_rate: int
    sha256: str
    info: dict


def prepare_samples(y: np.ndarray, sr: int, cfg: dict, *, strict_duration: bool = False) -> AudioData:
    """Convert to mono float32, resample, remove DC; never pad short dataset clips."""
    a = cfg["audio"]
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 2:
        y = y.mean(axis=1)
    if y.ndim != 1 or len(y) == 0 or sr <= 0 or not np.isfinite(y).all():
        raise ValueError("Tín hiệu rỗng hoặc chứa NaN/Inf.")
    duration = len(y) / sr
    low, high = (cfg["dataset"]["min_seconds"], cfg["dataset"]["max_seconds"]) if strict_duration else (a["min_query_seconds"], a["max_query_seconds"])
    if not low - 1e-4 <= duration <= high + 1e-4:
        raise ValueError(f"Âm thanh dài {duration:.3f}s; khoảng cho phép {low}–{high}s.")
    target = a["sample_rate"]
    if sr != target:
        y = librosa.resample(y, orig_sr=sr, target_sr=target, res_type="soxr_hq")
    if a["remove_dc"]:
        y = y - np.mean(y, dtype=np.float64)
    y = np.ascontiguousarray(y, dtype="<f4")
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)))
    if rms < a["min_rms"]:
        raise ValueError("Âm thanh im lặng hoặc năng lượng quá thấp.")
    digest = hashlib.sha256(str(target).encode() + y.tobytes()).hexdigest()
    return AudioData(y, target, digest, {"duration_sec": len(y) / target,
        "original_sample_rate": sr, "sample_rate": target, "rms": rms,
        "peak": float(np.max(np.abs(y))), "dc_removed": bool(a["remove_dc"])})


def load_audio(source: Path | str | bytes, cfg: dict, *, strict_duration: bool = False) -> AudioData:
    """Decode WAV/FLAC/OGG/MP3; bundled FFmpeg fallback has no shell invocation."""
    a = cfg["audio"]
    size = len(source) if isinstance(source, bytes) else Path(source).stat().st_size
    if size > a["max_upload_mb"] * 1024 * 1024:
        raise ValueError(f"File vượt {a['max_upload_mb']} MB.")
    handle = io.BytesIO(source) if isinstance(source, bytes) else str(source)
    try:
        info = sf.info(handle)
    except (sf.LibsndfileError, RuntimeError):
        import imageio_ffmpeg
        with tempfile.TemporaryDirectory(prefix="cbar_decode_") as tmp:
            inp, out = Path(tmp) / "input.bin", Path(tmp) / "decoded.wav"
            if isinstance(source, bytes):
                inp.write_bytes(source)
            else:
                inp = Path(source).resolve()
            try:
                subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
                    "-i", str(inp), "-t", str(a["max_query_seconds"] + 1), "-ac", "1", "-ar",
                    str(a["sample_rate"]), "-c:a", "pcm_f32le", str(out)],
                    check=True, capture_output=True, timeout=30)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                raise ValueError("Không giải mã được âm thanh. Hãy chọn file WAV, MP3, FLAC hoặc OGG hợp lệ.") from exc
            return load_audio(out, cfg, strict_duration=strict_duration)
    if info.duration > a["max_query_seconds"] + 1e-4:
        raise ValueError(f"Chọn một đoạn tối đa {a['max_query_seconds']} giây.")
    if isinstance(handle, io.BytesIO):
        handle.seek(0)
    y, sr = sf.read(handle, dtype="float32", always_2d=True)
    data = prepare_samples(y, sr, cfg, strict_duration=strict_duration)
    data.info.update(original_channels=info.channels, subtype=info.subtype)
    return data
