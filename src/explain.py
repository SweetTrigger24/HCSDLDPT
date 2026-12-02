"""All displayed/exported intermediate values come from the actual ranking trace."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
from src.extract_all import Extraction


@dataclass
class QueryTrace:
    query_name: str
    index_version: str
    extraction: Extraction
    query_normalized: dict[str, np.ndarray]
    settings: dict
    distances: pd.DataFrame
    top10: list[dict]
    top5: list[dict]
    breakdown: pd.DataFrame
    search_ms: float


def similarity_comment(row: dict) -> str:
    """Describe closest/farthest scaled groups, not inferred instrument identity."""
    labels = {"timbre": "âm sắc", "pitch": "cao độ", "spectral": "phổ", "energy": "năng lượng"}
    scores = {g: row[f"D_{g}"] for g in labels}
    best, worst = min(scores, key=scores.get), max(scores, key=scores.get)
    return f"Gần nhất về {labels[best]} ({scores[best]:.3f}); khác nhất về {labels[worst]} ({scores[worst]:.3f})."
