import librosa
import numpy as np


def extract(y: np.ndarray, cfg: dict) -> tuple[np.ndarray, dict]:
    """Time-domain ZCR mean/std and RMS mean/std, including centered edge frames."""
    args = {"frame_length": cfg["n_fft"], "hop_length": cfg["hop_length"]}
    zcr = librosa.feature.zero_crossing_rate(y, **args)
    rms = librosa.feature.rms(y=y, **args)
    return np.array([zcr.mean(), zcr.std(), rms.mean(), rms.std()], dtype=np.float32), {"zcr": zcr, "rms": rms}
