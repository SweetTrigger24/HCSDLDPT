"""Parameterized relational storage and consistent, versioned in-memory snapshots."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import json
import sqlite3
from typing import Iterator

import numpy as np

from src.config import ROOT, GROUP_DIMS, db_settings, fingerprint
from src.extract_all import feature_names
from src.normalizer import ZScore


@dataclass
class Snapshot:
    clips: list[dict]
    raw: dict[str, np.ndarray]
    normalized: dict[str, np.ndarray]
    scaler: ZScore
    state: dict

    def compatible(self, cfg: dict) -> None:
        if self.state["fingerprint"] != fingerprint(cfg):
            raise ValueError("Chỉ mục khác cấu hình/phiên bản trích đặc trưng. Hãy dựng lại chỉ mục.")


class FeatureDB:
    """Fresh connection per operation; no shared Streamlit connection across threads."""

    def __init__(self, backend: str | None = None, settings: dict | None = None):
        self.settings = settings or db_settings(backend)
        self.backend = self.settings["backend"]

    def _connect(self, *, server_only: bool = False):
        if self.backend == "sqlite":
            self.settings["path"].parent.mkdir(parents=True, exist_ok=True)
            con = sqlite3.connect(str(self.settings["path"]), timeout=30)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            return con
        import mysql.connector
        kwargs = {k: v for k, v in self.settings.items() if k != "backend"}
        if server_only:
            kwargs.pop("database")
        return mysql.connector.connect(**kwargs, charset="utf8mb4", connection_timeout=10,
                                       autocommit=False)

    def _cursor(self, con):
        return con.cursor(dictionary=True) if self.backend == "mysql" else con.cursor()

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.backend == "mysql" else sql

    @contextmanager
    def connection(self, *, consistent: bool = False) -> Iterator:
        con = self._connect()
        try:
            if consistent:
                if self.backend == "mysql":
                    con.start_transaction(isolation_level="REPEATABLE READ", consistent_snapshot=True)
                else:
                    con.execute("BEGIN")
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def initialize(self) -> None:
        """Create only cbar_strings_csdldpt; never alter other databases or users."""
        if self.backend == "mysql":
            if self.settings.get("database") != "cbar_strings_csdldpt":
                raise ValueError("Database phải là cbar_strings_csdldpt.")
            con = self._connect(server_only=True)
            try:
                cur = con.cursor()
                cur.execute("CREATE DATABASE IF NOT EXISTS cbar_strings_csdldpt CHARACTER SET utf8mb4")
                con.commit()
                cur.close()
            finally:
                con.close()
        schema = ROOT / "db" / ("schema.sql" if self.backend == "mysql" else "schema_sqlite.sql")
        text = "\n".join(line for line in schema.read_text(encoding="utf-8").splitlines()
                         if not line.lstrip().startswith("--"))
        with self.connection() as con:
            cur = self._cursor(con)
            for statement in text.split(";"):
                if statement.strip():
                    cur.execute(statement)
            cur.close()

    def version(self) -> str:
        with self.connection() as con:
            cur = self._cursor(con)
            cur.execute("SELECT version FROM index_state WHERE id=1")
            row = cur.fetchone()
            cur.close()
            if not row:
                raise ValueError("Chưa có chỉ mục. Chạy python -m scripts.build_index.")
            return row["version"]

    def publish(self, clips: list[dict], raw: dict, scaler: ZScore, state: dict,
                summaries: list[tuple], *, rebuild: bool = False) -> None:
        """Replace an entire index in one DML transaction; errors preserve the old index."""
        n = len(clips)
        if not n or set(raw) != set(GROUP_DIMS) or state.get('clip_count') != n:
            raise ValueError('Chỉ mục rỗng hoặc số clip/nhóm không khớp thông tin phiên bản.')
        for g,d in GROUP_DIMS.items():
            if raw[g].shape != (n,d) or not np.isfinite(raw[g]).all():
                raise ValueError(f'Ma trận raw {g} sai kích thước hoặc chứa NaN/Inf.')
        summary_array = np.asarray(summaries, dtype=np.float64)
        if summary_array.shape != (n,6) or not np.isfinite(summary_array).all():
            raise ValueError('Tóm tắt âm học thiếu hàng/cột hoặc chứa NaN/Inf.')
        normalized = scaler.transform(raw)
        if any(not np.isfinite(v).all() for v in normalized.values()):
            raise ValueError('Chuẩn hóa tạo NaN/Inf; kiểm tra tham số Z-score.')
        with self.connection() as con:
            cur = self._cursor(con)
            cur.execute("SELECT COUNT(*) AS n FROM audio_clips")
            if cur.fetchone()["n"] and not rebuild:
                raise ValueError("Chỉ mục đã tồn tại; dùng --rebuild để thay thế.")
            for table in ["audio_clips", "norm_stats", "feature_meta", "index_state"]:
                cur.execute(f"DELETE FROM {table}")  # fixed identifiers, no input interpolation
            sql = self._sql("INSERT INTO audio_clips (id,clip_id,filename,instrument,group_type,playing_technique,duration_sec,sample_rate,sha256,source_key,meta_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
            cur.executemany(sql, [(i+1, c["clip_id"], c["filename"], c["instrument"], c["group_type"],
                c["playing_technique"], c["duration_sec"], c["sample_rate"], c["sha256"],
                c["source_key"], json.dumps(c["metadata"], ensure_ascii=False)) for i, c in enumerate(clips)])
            for table, matrices in [("features", raw), ("features_norm", normalized)]:
                rows = [(i+1, g, d, np.asarray(matrices[g][i], dtype="<f4").tobytes())
                        for i in range(len(clips)) for g, d in GROUP_DIMS.items()]
                cur.executemany(self._sql(f"INSERT INTO {table} (clip_pk,group_name,dim,vector) VALUES (?,?,?,?)"), rows)
            cur.executemany(self._sql("INSERT INTO norm_stats VALUES (?,?,?,?)"),
                [(g, j, float(scaler.mean[g][j]), float(scaler.std[g][j])) for g,d in GROUP_DIMS.items() for j in range(d)])
            cur.executemany(self._sql("INSERT INTO feature_meta VALUES (?,?,?)"),
                [(g,j,n) for g,names in feature_names().items() for j,n in enumerate(names)])
            cur.executemany(self._sql("INSERT INTO acoustic_summary VALUES (?,?,?,?,?,?,?)"),
                            [(i+1, *s) for i,s in enumerate(summaries)])
            cur.execute(self._sql("INSERT INTO index_state VALUES (1,?,?,?)"),
                (state["version"], state["fingerprint"], json.dumps(state, ensure_ascii=False, allow_nan=False)))
            cur.close()

    def snapshot(self) -> Snapshot:
        """Read all tables from the same transaction, with row order checked explicitly."""
        with self.connection(consistent=True) as con:
            cur = self._cursor(con)
            cur.execute("SELECT * FROM index_state WHERE id=1")
            state_row = cur.fetchone()
            if not state_row:
                raise ValueError("Chưa dựng chỉ mục.")
            state = json.loads(state_row["info_json"])
            if state.get('version') != state_row['version'] or state.get('fingerprint') != state_row['fingerprint']:
                raise ValueError('Phiên bản/fingerprint trong index_state không nhất quán.')
            cur.execute("SELECT * FROM audio_clips ORDER BY id")
            clips = [dict(r) for r in cur.fetchall()]
            for c in clips:
                c["metadata"] = json.loads(c.pop("meta_json"))
                c["created_at"] = str(c["created_at"])
            if not clips:
                raise ValueError("Chỉ mục rỗng.")
            if state.get('clip_count') != len(clips):
                raise ValueError('Số clip không khớp index_state.')
            matrices = []
            for table in ["features", "features_norm"]:
                cur.execute(f"SELECT clip_pk,group_name,dim,vector FROM {table} ORDER BY clip_pk,group_name")
                rows = cur.fetchall()
                lookup = {(int(r["clip_pk"]),r["group_name"]): r for r in rows}
                if len(rows) != len(clips) * 4:
                    raise ValueError(f"Thiếu/thừa vector trong {table}.")
                groups = {}
                for g,d in GROUP_DIMS.items():
                    vectors = []
                    for c in clips:
                        r = lookup.get((int(c["id"]),g))
                        if r is None or r["dim"] != d or len(r["vector"]) != d * 4:
                            raise ValueError(f"BLOB {table}/{c['clip_id']}/{g} không hợp lệ.")
                        vectors.append(np.frombuffer(r["vector"], dtype="<f4").copy())
                    groups[g] = np.stack(vectors)
                    if not np.isfinite(groups[g]).all():
                        raise ValueError(f"NaN/Inf trong {table}/{g}.")
                matrices.append(groups)
            cur.execute("SELECT * FROM norm_stats ORDER BY group_name,dim_index")
            stats = {(r["group_name"],r["dim_index"]): r for r in cur.fetchall()}
            if set(stats) != {(g,j) for g,d in GROUP_DIMS.items() for j in range(d)}:
                raise ValueError("Thiếu 55 tham số Z-score.")
            scaler = ZScore({g: np.array([stats[g,j]["mean_val"] for j in range(d)],dtype=np.float64) for g,d in GROUP_DIMS.items()},
                            {g: np.array([stats[g,j]["std_val"] for j in range(d)],dtype=np.float64) for g,d in GROUP_DIMS.items()})
            for g in GROUP_DIMS:
                if not np.isfinite(scaler.mean[g]).all() or not np.isfinite(scaler.std[g]).all() or np.any(scaler.std[g] < 0):
                    raise ValueError(f'Tham số Z-score {g} không hữu hạn hoặc std âm.')
            cur.close()
        return Snapshot(clips, matrices[0], matrices[1], scaler, state)

    def log_query(self, trace) -> None:
        with self.connection() as con:
            cur = self._cursor(con)
            cur.execute(self._sql("INSERT INTO query_log (index_version,query_name,query_sha256,settings_json,top5_json,d_total_json) VALUES (?,?,?,?,?,?)"),
                (trace.index_version, trace.query_name[:255], trace.extraction.audio.sha256,
                 json.dumps(trace.settings), json.dumps(trace.top5, ensure_ascii=False),
                 json.dumps(trace.distances["D_total"].tolist(), allow_nan=False)))
            cur.close()

    def counts(self) -> dict:
        with self.connection() as con:
            cur = self._cursor(con)
            result = {}
            for table in ["audio_clips", "features", "features_norm", "acoustic_summary", "norm_stats", "feature_meta", "query_log", "index_state"]:
                cur.execute(f"SELECT COUNT(*) AS n FROM {table}")
                result[table] = int(cur.fetchone()["n"])
            cur.close()
            return result
