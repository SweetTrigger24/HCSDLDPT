"""Restore exported INSERTs into connection-local MySQL temporary tables only."""
from collections import Counter
import json
import re

import numpy as np

from src.config import load_config,project_path,GROUP_DIMS
from src.database import FeatureDB


def main():
    cfg=load_config();db=FeatureDB('mysql');snap=db.snapshot()
    tables=['audio_clips','features','features_norm','acoustic_summary','norm_stats','feature_meta','index_state','query_log']
    backup=project_path(cfg['paths']['outputs'])/'database_dump.sql'
    statements=[line for line in backup.read_text(encoding='utf-8').splitlines() if line.startswith('INSERT INTO ')]
    expected=Counter();report={'passed':False,'method':'MySQL connection-local temporary tables; permanent project tables are never overwritten.','tables':{}}
    with db.connection() as con:
        cur=db._cursor(con)
        for table in tables:
            cur.execute(f'CREATE TEMPORARY TABLE review_{table} LIKE {table}')
        for statement in statements:
            match=re.match(r'INSERT INTO ([a-z_]+) \(',statement)
            if not match or match.group(1) not in tables:raise ValueError('Unrecognized backup INSERT')
            table=match.group(1);expected[table]+=1
            cur.execute(statement.replace('INSERT INTO '+table+' (','INSERT INTO review_'+table+' (',1))
        for table in tables:
            cur.execute(f'SELECT COUNT(*) AS n FROM review_{table}')
            actual=int(cur.fetchone()['n']);report['tables'][table]={'expected':expected[table],'restored':actual}
            if actual!=expected[table]:raise ValueError('Restored row count differs: '+table)
        cur.execute('SELECT * FROM review_index_state WHERE id=1');state=cur.fetchone()
        if state['version']!=snap.state['version']:raise ValueError('Backup index version is stale')
        if json.loads(state['info_json'])!=snap.state:raise ValueError('Restored index state differs')
        cur.execute('SELECT * FROM review_audio_clips ORDER BY id');rows=cur.fetchall()
        if len(rows)!=len(snap.clips):raise ValueError('Wrong restored clip count')
        for row,clip in zip(rows,snap.clips):
            if json.loads(row['meta_json'])!=clip['metadata']:raise ValueError('Restored JSON metadata differs')
            for key in ['id','clip_id','filename','instrument','group_type','playing_technique','duration_sec','sample_rate','sha256','source_key']:
                if row[key]!=clip[key]:raise ValueError('Restored metadata differs: '+key)
        for table,matrices in [('features',snap.raw),('features_norm',snap.normalized)]:
            cur.execute(f'SELECT * FROM review_{table} ORDER BY clip_pk,group_name')
            restored={(int(r['clip_pk']),r['group_name']):r for r in cur.fetchall()}
            for i,clip in enumerate(snap.clips):
                for g,d in GROUP_DIMS.items():
                    row=restored[clip['id'],g]
                    if row['dim']!=d or bytes(row['vector'])!=np.asarray(matrices[g][i],dtype='<f4').tobytes():
                        raise ValueError('Restored BLOB differs: '+table+'/'+clip['clip_id']+'/'+g)
        cur.close()
        # Connection close automatically removes every temporary review_* table.
    report.update(passed=True,index_version=snap.state['version'],vectors_compared=2*4*len(snap.clips))
    target=project_path(cfg['paths']['outputs'])/'backup_verification.json'
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
