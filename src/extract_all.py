"""One shared STFT for all frequency-domain features; same path for queries/index."""
from dataclasses import dataclass
from time import perf_counter

import librosa
import numpy as np

from src.config import GROUP_DIMS
from src.features import timbre, pitch, spectral, energy
from src.preprocess import AudioData


@dataclass
class Extraction:
    audio: AudioData
    vectors: dict[str, np.ndarray]
    frames: dict[str, np.ndarray]
    elapsed_ms: float


def extract_all(audio: AudioData, cfg: dict) -> Extraction:
    start = perf_counter()
    a, y, sr = cfg["audio"], audio.samples, audio.sample_rate
    magnitude = np.abs(librosa.stft(y, n_fft=a["n_fft"], hop_length=a["hop_length"],
        window=a["window"], center=True, pad_mode="constant"))
    power = magnitude ** 2
    vectors, frames = {}, {"magnitude_db": librosa.amplitude_to_db(magnitude, ref=np.max),
                           "flatness": librosa.feature.spectral_flatness(S=magnitude)}
    for name, result in [("timbre", timbre.extract(power, sr, a)),
                         ("pitch", pitch.extract(power, sr, a)),
                         ("spectral", spectral.extract(magnitude, sr, a)),
                         ("energy", energy.extract(y, a))]:
        vector, intermediate = result
        if vector.shape != (GROUP_DIMS[name],) or not np.isfinite(vector).all():
            raise ValueError(f"Vector {name} sai số chiều hoặc chứa NaN/Inf.")
        vectors[name] = vector
        frames.update(intermediate)
    return Extraction(audio, vectors, frames, (perf_counter() - start) * 1000)


def feature_names() -> dict[str, list[str]]:
    return {"timbre": [f"mfcc_c{i}_{s}" for s in ["mean", "std"] for i in range(13)],
            "pitch": [f"chroma_{n}_mean" for n in ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]],
            "spectral": [f"{n}_{s}" for n in ["centroid", "bandwidth", "rolloff"] for s in ["mean", "std"]]
                        + [f"contrast_{i}_mean" for i in range(7)],
            "energy": ["zcr_mean", "zcr_std", "rms_mean", "rms_std"]}
