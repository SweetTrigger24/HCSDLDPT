"""Configure local credentials, create/verify the index and optionally evaluate."""
from __future__ import annotations
import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

from src.config import ROOT,load_config
from src.database import FeatureDB


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild',action='store_true')
    parser.add_argument('--evaluate',action='store_true')
    args=parser.parse_args()
    env=ROOT/'.env'
    if not env.exists():
        password=getpass.getpass('Mật khẩu MySQL root: ')
        # Single-quoted dotenv values protect #, spaces, and dollar signs.
        escaped=password.replace('\\','\\\\').replace("'","\\'")
        text=(ROOT/'.env.example').read_text(encoding='utf-8')
        env.write_text(text.replace('MYSQL_PASSWORD=',f"MYSQL_PASSWORD='{escaped}'"),encoding='utf-8')
    cfg=load_config(); db=FeatureDB(); db.initialize()
    need_build=db.counts()['audio_clips']==0
    if need_build or args.rebuild:
        cmd=[sys.executable,'-m','scripts.build_index']
        if args.rebuild: cmd.append('--rebuild')
        subprocess.run(cmd,cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-m','scripts.verify_index'],cwd=ROOT,check=True)
    if args.evaluate:
        subprocess.run([sys.executable,'-m','scripts.run_eval'],cwd=ROOT,check=True)
    print('Project sẵn sàng. Chạy start.ps1 để mở giao diện.')


if __name__=='__main__': main()
