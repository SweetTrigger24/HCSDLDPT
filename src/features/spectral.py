import librosa
import numpy as np


def extract(magnitude: np.ndarray, sr: int, cfg: dict) -> tuple[np.ndarray, dict]:
    """Magnitude centroid, normalized bandwidth, rolloff statistics + 7 contrasts."""
    cent = librosa.feature.spectral_centroid(S=magnitude, sr=sr)
    bw = librosa.feature.spectral_bandwidth(S=magnitude, sr=sr, centroid=cent, norm=True, p=2)
    roll = librosa.feature.spectral_rolloff(S=magnitude, sr=sr, roll_percent=cfg["roll_percent"])
    contrast = librosa.feature.spectral_contrast(S=magnitude, sr=sr,
        n_bands=cfg["contrast_bands"], quantile=cfg["contrast_quantile"])
    vector = np.r_[cent.mean(), cent.std(), bw.mean(), bw.std(), roll.mean(), roll.std(), contrast.mean(axis=1)]
    return vector.astype(np.float32), {"centroid": cent, "bandwidth": bw, "rolloff": roll, "contrast": contrast}
