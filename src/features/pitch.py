import librosa
import numpy as np


def extract(power: np.ndarray, sr: int, cfg: dict) -> tuple[np.ndarray, dict]:
    """Twelve pitch classes from a power spectrogram, tuning estimated per clip."""
    frames = librosa.feature.chroma_stft(S=power, sr=sr, n_chroma=cfg["n_chroma"],
                                        n_fft=cfg["n_fft"], hop_length=cfg["hop_length"])
    return frames.mean(axis=1).astype(np.float32), {"chroma": frames}
