"""Export only this project's MySQL schema/index to a self-contained SQL backup."""
from datetime import date,datetime
import json
from pathlib import Path
from src.config import ROOT,load_config,project_path
from src.database import FeatureDB


def sql_literal(value):
    if value is None: return 'NULL'
    if isinstance(value,(bytes,bytearray)): return "X'"+bytes(value).hex()+"'"
    if isinstance(value,(int,float)): return str(value)
    if isinstance(value,(date,datetime)): value=value.isoformat(sep=' ') if isinstance(value,datetime) else value.isoformat()
    # Hex string conversion avoids dependence on NO_BACKSLASH_ESCAPES sql_mode.
    return "CONVERT(X'"+str(value).encode('utf-8').hex()+"' USING utf8mb4)"


def main():
    cfg=load_config(); db=FeatureDB()
    if db.backend!='mysql': raise ValueError('SQL backup requires MySQL backend')
    tables=['audio_clips','features','features_norm','acoustic_summary','norm_stats','feature_meta','index_state','query_log']
    lines=['-- Import into an EMPTY cbar_strings_csdldpt database; does not drop existing data.',
           'CREATE DATABASE IF NOT EXISTS cbar_strings_csdldpt CHARACTER SET utf8mb4;',
           'USE cbar_strings_csdldpt;',(ROOT/'db/schema.sql').read_text(encoding='utf-8'),'START TRANSACTION;']
    with db.connection(consistent=True) as con:
        cur=con.cursor(dictionary=True)
        for table in tables:
            cur.execute(f'SELECT * FROM {table}')
            rows=cur.fetchall()
            if not rows: continue
            columns=list(rows[0]); header=f"INSERT INTO {table} ("+','.join('`'+c+'`' for c in columns)+') VALUES '
            for row in rows:
                lines.append(header+'('+','.join(sql_literal(row[c]) for c in columns)+');')
        cur.close()
    lines.append('COMMIT;')
    path=project_path(cfg['paths']['outputs'])/'database_dump.sql'; path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('SQL backup:',path)


if __name__=='__main__': main()
