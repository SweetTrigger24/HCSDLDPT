"""Population Z-score fitted on reference candidates, never refitted on a query."""
from dataclasses import dataclass
import numpy as np


@dataclass
class ZScore:
    mean: dict[str, np.ndarray]
    std: dict[str, np.ndarray]

    @classmethod
    def fit(cls, matrices: dict[str, np.ndarray]) -> "ZScore":
        if any(len(x) == 0 or not np.isfinite(x).all() for x in matrices.values()):
            raise ValueError("Không thể fit scaler trên dữ liệu rỗng/không hữu hạn.")
        return cls({g: x.astype(np.float64).mean(axis=0) for g, x in matrices.items()},
                   {g: x.astype(np.float64).std(axis=0) for g, x in matrices.items()})

    def transform(self, vectors: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        out = {}
        for g, x in vectors.items():
            if x.shape[-1] != len(self.mean[g]) or not np.isfinite(x).all():
                raise ValueError(f"Dữ liệu {g} không tương thích scaler.")
            varying = self.std[g] > 1e-12
            z = np.where(varying, (x - self.mean[g]) / np.where(varying, self.std[g], 1), 0)
            out[g] = z.astype(np.float32)
        return out
