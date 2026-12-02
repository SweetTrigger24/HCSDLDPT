"""Read project-relative settings; credentials stay in the local .env."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
GROUP_DIMS = {"timbre": 26, "pitch": 12, "spectral": 13, "energy": 4}
EXTRACTOR_VERSION = "cbar-55-v1"


def load_config(path: Path | None = None) -> dict:
    """Load YAML and validate the feature contract before connecting to a DB."""
    load_dotenv(ROOT / ".env", override=False)
    cfg = yaml.safe_load((path or ROOT / "config.yaml").read_text(encoding="utf-8"))
    a = cfg["audio"]
    if (a["n_mfcc"], a["n_chroma"], a["contrast_bands"]) != (13, 12, 6):
        raise ValueError("Phiên bản 55d yêu cầu MFCC=13, Chroma=12, contrast_bands=6.")
    if a["sample_rate"] < 16000 or a["n_fft"] < 512 or a["hop_length"] <= 0:
        raise ValueError("Cấu hình tần số lấy mẫu/khung không hợp lệ.")
    validate_weights(cfg["search"]["weights"])
    return cfg


def validate_weights(weights: dict[str, float]) -> None:
    """Reject missing, negative, nonfinite, or unnormalized weights."""
    import math
    if set(weights) != set(GROUP_DIMS):
        raise ValueError("Cần đủ 4 trọng số timbre, pitch, spectral, energy.")
    if any(not math.isfinite(v) or v < 0 for v in weights.values()):
        raise ValueError("Trọng số phải hữu hạn và không âm.")
    if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-6):
        raise ValueError("Tổng bốn trọng số phải bằng 1.")


def project_path(value: str | Path) -> Path:
    """Resolve a project-relative path independently of the working directory."""
    p = Path(value)
    return p.resolve() if p.is_absolute() else (ROOT / p).resolve()


def feature_contract(cfg: dict) -> dict:
    """Only feature-affecting settings determine compatibility of an index."""
    return {"version": EXTRACTOR_VERSION, "audio": cfg["audio"],
            "librosa": importlib.metadata.version("librosa"), "groups": GROUP_DIMS}


def fingerprint(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(feature_contract(cfg), sort_keys=True).encode()).hexdigest()


def db_settings(backend: str | None = None) -> dict:
    selected = backend or os.getenv("DB_BACKEND", "mysql")
    if selected == "sqlite":
        return {"backend": selected, "path": project_path(os.getenv("SQLITE_PATH", "data/cbar_strings.sqlite3"))}
    if selected != "mysql":
        raise ValueError("DB_BACKEND phải là mysql hoặc sqlite.")
    database = os.getenv("MYSQL_DATABASE", "cbar_strings_csdldpt")
    if database != "cbar_strings_csdldpt":
        raise ValueError("Project này chỉ thao tác MySQL database cbar_strings_csdldpt.")
    return {"backend": selected, "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
            "port": int(os.getenv("MYSQL_PORT", "3306")), "database": database,
            "user": os.getenv("MYSQL_USER", "root"), "password": os.getenv("MYSQL_PASSWORD", "")}
