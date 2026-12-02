-- MySQL 8.0.16+; run inside cbar_strings_csdldpt. No operation touches cbir_faces.
CREATE TABLE IF NOT EXISTS audio_clips (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 clip_id VARCHAR(128) NOT NULL UNIQUE,
 filename VARCHAR(255) NOT NULL UNIQUE,
 instrument VARCHAR(80) NOT NULL,
 group_type VARCHAR(16) NOT NULL,
 playing_technique VARCHAR(80) NOT NULL,
 duration_sec DOUBLE NOT NULL,
 sample_rate INT NOT NULL,
 sha256 CHAR(64) NOT NULL UNIQUE,
 source_key VARCHAR(255) NOT NULL,
 meta_json JSON NOT NULL,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 INDEX ix_instrument (instrument), INDEX ix_source (source_key),
 CHECK (duration_sec BETWEEN 7 AND 10), CHECK (sample_rate = 22050),
 CHECK (group_type IN ('bowed','plucked'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS features (
 clip_pk BIGINT UNSIGNED NOT NULL,
 group_name VARCHAR(16) NOT NULL,
 dim SMALLINT NOT NULL,
 vector MEDIUMBLOB NOT NULL,
 PRIMARY KEY (clip_pk, group_name),
 FOREIGN KEY (clip_pk) REFERENCES audio_clips(id) ON DELETE CASCADE,
 CHECK ((group_name='timbre' AND dim=26) OR (group_name='pitch' AND dim=12)
     OR (group_name='spectral' AND dim=13) OR (group_name='energy' AND dim=4)),
 CHECK (OCTET_LENGTH(vector)=dim*4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS features_norm (
 clip_pk BIGINT UNSIGNED NOT NULL,
 group_name VARCHAR(16) NOT NULL,
 dim SMALLINT NOT NULL,
 vector MEDIUMBLOB NOT NULL,
 PRIMARY KEY (clip_pk, group_name),
 FOREIGN KEY (clip_pk,group_name) REFERENCES features(clip_pk,group_name) ON DELETE CASCADE,
 CHECK (OCTET_LENGTH(vector)=dim*4)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS acoustic_summary (
 clip_pk BIGINT UNSIGNED PRIMARY KEY,
 centroid_mean DOUBLE NOT NULL, bandwidth_mean DOUBLE NOT NULL,
 rolloff_mean DOUBLE NOT NULL, zcr_mean DOUBLE NOT NULL, rms_mean DOUBLE NOT NULL,
 flatness_med DOUBLE NOT NULL,
 FOREIGN KEY (clip_pk) REFERENCES audio_clips(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS norm_stats (
 group_name VARCHAR(16) NOT NULL, dim_index SMALLINT NOT NULL,
 mean_val DOUBLE NOT NULL, std_val DOUBLE NOT NULL,
 PRIMARY KEY (group_name,dim_index), CHECK (std_val >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS feature_meta (
 group_name VARCHAR(16) NOT NULL, dim_index SMALLINT NOT NULL,
 feature_name VARCHAR(80) NOT NULL,
 PRIMARY KEY (group_name,dim_index)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS query_log (
 id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
 index_version VARCHAR(64) NOT NULL, query_name VARCHAR(255) NOT NULL,
 query_sha256 CHAR(64) NOT NULL, settings_json JSON NOT NULL,
 top5_json JSON NOT NULL, d_total_json JSON NOT NULL,
 ts DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 INDEX ix_query_ts (ts)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
-- Additional operational table: reproducible version/config and atomic publication.
CREATE TABLE IF NOT EXISTS index_state (
 id TINYINT PRIMARY KEY, version VARCHAR(64) NOT NULL,
 fingerprint CHAR(64) NOT NULL, info_json JSON NOT NULL,
 CHECK (id=1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
