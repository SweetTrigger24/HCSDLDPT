USE cbar_strings_csdldpt;
SELECT COUNT(*) AS clips, MIN(duration_sec), MAX(duration_sec) FROM audio_clips;
SELECT instrument, COUNT(*) AS clips, COUNT(DISTINCT source_key) AS recordings
FROM audio_clips GROUP BY instrument;
SELECT group_name, dim, COUNT(*) AS vectors,
 SUM(OCTET_LENGTH(vector) <> 4*dim) AS invalid_blob FROM features GROUP BY group_name,dim;
SELECT group_name, dim, COUNT(*) AS vectors,
 SUM(OCTET_LENGTH(vector) <> 4*dim) AS invalid_blob FROM features_norm GROUP BY group_name,dim;
SELECT group_name, COUNT(*) AS dimensions FROM norm_stats GROUP BY group_name;
SELECT COUNT(*) AS summaries FROM acoustic_summary;
SELECT version, fingerprint, info_json FROM index_state;
SELECT id,query_name,ts,top5_json FROM query_log ORDER BY id DESC LIMIT 5;
