"""Vectorized exact search with explicit filtering, group scaling and stable ties."""
from __future__ import annotations
from dataclasses import dataclass
from time import perf_counter
import numpy as np
import pandas as pd

from src.config import GROUP_DIMS, validate_weights
from src.database import Snapshot
from src.extract_all import Extraction
from src.explain import QueryTrace, similarity_comment


@dataclass
class PreparedQuery:
    extraction: Extraction
    normalized: dict[str, np.ndarray]
    raw_distances: dict[str, np.ndarray]
    raw_sums: dict[str, np.ndarray]
    metric: str
    index_version: str


def group_distance(q: np.ndarray, x: np.ndarray, metric: str) -> tuple[np.ndarray, np.ndarray]:
    diff = x.astype(np.float64) - q.astype(np.float64)
    if metric == "manhattan":
        s = np.abs(diff).sum(axis=1)
        return s, s
    if metric == "euclidean":
        s = np.einsum("ij,ij->i", diff, diff)
        return np.sqrt(s), s
    if metric == "cosine":
        q64, x64 = q.astype(np.float64), x.astype(np.float64)
        qnorm, xnorm = np.linalg.norm(q64), np.linalg.norm(x64, axis=1)
        denom = qnorm * xnorm
        sim = np.divide(x64 @ q64, denom, out=np.zeros(len(x)), where=denom > 1e-12)
        d = np.clip(1-sim, 0, 2)
        d[(qnorm <= 1e-12) & (xnorm <= 1e-12)] = 0
        return d, d
    raise ValueError(f"Độ đo không hỗ trợ: {metric}")


def dimension_divisor(metric: str, dim: int) -> float:
    return float(dim) if metric == "manhattan" else float(np.sqrt(dim)) if metric == "euclidean" else 1.0


def prepare_query(extraction: Extraction, snapshot: Snapshot, metric: str) -> PreparedQuery:
    q = snapshot.scaler.transform(extraction.vectors)
    raw, sums = {}, {}
    for g in GROUP_DIMS:
        raw[g], sums[g] = group_distance(q[g], snapshot.normalized[g], metric)
    return PreparedQuery(extraction, q, raw, sums, metric, snapshot.state["version"])


def rank_prepared(prepared: PreparedQuery, snapshot: Snapshot, *, weights: dict,
                  scale: str = "dimension", exclude_self: bool = True,
                  exclude_source: bool = False, query_source_key: str | None = None,
                  instrument_filter: str | None = None, query_name: str = "query") -> QueryTrace:
    start = perf_counter()
    validate_weights(weights)
    if prepared.index_version != snapshot.state["version"]:
        raise ValueError("PreparedQuery thuộc một phiên bản chỉ mục khác.")
    if scale not in {"dimension", "median", "none"}:
        raise ValueError("scale phải là dimension, median hoặc none.")
    clips = snapshot.clips
    same = np.array([c["sha256"] == prepared.extraction.audio.sha256 for c in clips])
    source_keys = {c["source_key"] for i,c in enumerate(clips) if same[i]}
    if query_source_key:
        source_keys.add(query_source_key)
    if exclude_source and not source_keys:
        raise ValueError("Không biết bản thu nguồn của query; không thể loại cùng nguồn.")
    eligible = np.ones(len(clips), dtype=bool)
    if exclude_self:
        eligible &= ~same
    if exclude_source:
        eligible &= np.array([c["source_key"] not in source_keys for c in clips])
    if instrument_filter:
        eligible &= np.array([c["instrument"] == instrument_filter for c in clips])
    total = np.zeros(len(clips), dtype=np.float64)
    distances = pd.DataFrame([{k:c[k] for k in ["id", "clip_id", "filename", "instrument", "group_type", "playing_technique", "source_key"]} for c in clips])
    distances["eligible"] = eligible
    group_details = {}
    for g,d in GROUP_DIMS.items():
        raw = prepared.raw_distances[g]
        divisor = dimension_divisor(prepared.metric,d) if scale == "dimension" else 1.0
        if scale == "median":
            sample = raw[eligible & ~same & (raw > 1e-12)]
            divisor = float(np.median(sample)) if len(sample) else dimension_divisor(prepared.metric,d)
        scaled, contribution = raw/divisor, weights[g]*raw/divisor
        distances[f"D_{g}"] = scaled
        distances[f"contribution_{g}"] = contribution
        group_details[g] = (divisor, scaled, contribution)
        total += contribution
    distances["D_total"] = total
    distances["similarity"] = 1/(1+total)
    order = np.flatnonzero(eligible)
    order = order[np.argsort(total[order], kind="stable")]
    top10 = distances.iloc[order[:10]].drop(columns="eligible").to_dict(orient="records")
    for rank,row in enumerate(top10,1):
        row["rank"] = rank
        row["comment"] = similarity_comment(row)
        row["source_title"] = clips[int(order[rank-1])]["metadata"].get("source_title", "")
        row["performer"] = clips[int(order[rank-1])]["metadata"].get("performer", "")
    breakdown = []
    for rank,i in enumerate(order[:5],1):
        for g,d in GROUP_DIMS.items():
            divisor,scaled,contribution = group_details[g]
            breakdown.append({"rank":rank,"clip_id":clips[i]["clip_id"],"group":g,"dim":d,
                "raw_sum":float(prepared.raw_sums[g][i]),"D_raw":float(prepared.raw_distances[g][i]),
                "divisor":divisor,"D_scaled":float(scaled[i]),"weight":weights[g],
                "contribution":float(contribution[i])})
    settings = {"weights":weights, "metric":prepared.metric,"scale":scale,
                "exclude_self":exclude_self,"exclude_source":exclude_source,
                "query_source_keys":sorted(source_keys),"instrument_filter":instrument_filter,
                "eligible_count":int(eligible.sum())}
    return QueryTrace(query_name,prepared.index_version,prepared.extraction,prepared.normalized,
                      settings,distances,top10,top10[:5],pd.DataFrame(breakdown),
                      (perf_counter()-start)*1000)


def search(extraction: Extraction, snapshot: Snapshot, cfg: dict, **kwargs) -> QueryTrace:
    snapshot.compatible(cfg)
    metric = kwargs.pop("metric", cfg["search"]["metric"])
    weights = kwargs.pop("weights", cfg["search"]["weights"])
    scale = kwargs.pop("scale", cfg["search"]["scale"])
    return rank_prepared(prepare_query(extraction,snapshot,metric),snapshot,
                         weights=weights,scale=scale,**kwargs)
