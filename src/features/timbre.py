import librosa
import numpy as np


def extract(power: np.ndarray, sr: int, cfg: dict) -> tuple[np.ndarray, dict]:
    """MFCC coefficients c0..c12: mean then population std (26d)."""
    mel = librosa.feature.melspectrogram(S=power, sr=sr, n_mels=cfg["n_mels"])
    frames = librosa.feature.mfcc(S=librosa.power_to_db(mel), sr=sr, n_mfcc=cfg["n_mfcc"])
    return np.r_[frames.mean(axis=1), frames.std(axis=1)].astype(np.float32), {"mfcc": frames}
