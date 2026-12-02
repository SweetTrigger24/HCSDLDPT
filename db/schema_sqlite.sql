PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS audio_clips (
 id INTEGER PRIMARY KEY AUTOINCREMENT, clip_id TEXT NOT NULL UNIQUE,
 filename TEXT NOT NULL UNIQUE, instrument TEXT NOT NULL, group_type TEXT NOT NULL,
 playing_technique TEXT NOT NULL, duration_sec REAL NOT NULL CHECK(duration_sec BETWEEN 7 AND 10),
 sample_rate INTEGER NOT NULL CHECK(sample_rate=22050), sha256 TEXT NOT NULL UNIQUE,
 source_key TEXT NOT NULL, meta_json TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS ix_source ON audio_clips(source_key);
CREATE INDEX IF NOT EXISTS ix_instrument ON audio_clips(instrument);
CREATE TABLE IF NOT EXISTS features (
 clip_pk INTEGER NOT NULL, group_name TEXT NOT NULL, dim INTEGER NOT NULL,
 vector BLOB NOT NULL CHECK(length(vector)=dim*4), PRIMARY KEY(clip_pk,group_name),
 FOREIGN KEY(clip_pk) REFERENCES audio_clips(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS features_norm (
 clip_pk INTEGER NOT NULL, group_name TEXT NOT NULL, dim INTEGER NOT NULL,
 vector BLOB NOT NULL CHECK(length(vector)=dim*4), PRIMARY KEY(clip_pk,group_name),
 FOREIGN KEY(clip_pk,group_name) REFERENCES features(clip_pk,group_name) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS acoustic_summary (
 clip_pk INTEGER PRIMARY KEY, centroid_mean REAL, bandwidth_mean REAL, rolloff_mean REAL,
 zcr_mean REAL, rms_mean REAL, flatness_med REAL,
 FOREIGN KEY(clip_pk) REFERENCES audio_clips(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS norm_stats (
 group_name TEXT, dim_index INTEGER, mean_val REAL, std_val REAL CHECK(std_val>=0),
 PRIMARY KEY(group_name,dim_index));
CREATE TABLE IF NOT EXISTS feature_meta (
 group_name TEXT, dim_index INTEGER, feature_name TEXT, PRIMARY KEY(group_name,dim_index));
CREATE TABLE IF NOT EXISTS query_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT, index_version TEXT, query_name TEXT, query_sha256 TEXT,
 settings_json TEXT, top5_json TEXT, d_total_json TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS index_state (
 id INTEGER PRIMARY KEY CHECK(id=1), version TEXT, fingerprint TEXT, info_json TEXT);
