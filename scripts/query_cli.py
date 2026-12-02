"""Retrieve five closest indexed string sounds and export intermediate evidence."""
import argparse
import json
from pathlib import Path

from src.config import load_config
from src.database import FeatureDB
from src.extract_all import extract_all
from src.preprocess import load_audio
from src.similarity import search
from src.viz.intermediate import export_all


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audio',type=Path,required=True)
    p.add_argument('--backend',choices=['mysql','sqlite'])
    p.add_argument('--include-self',action='store_true')
    p.add_argument('--exclude-source',action='store_true')
    p.add_argument('--metric',choices=['manhattan','euclidean','cosine'])
    p.add_argument('--scale',choices=['dimension','median','none'])
    p.add_argument('--no-export',action='store_true')
    args=p.parse_args(); cfg=load_config(); db=FeatureDB(args.backend); snapshot=db.snapshot()
    kwargs={'exclude_self':not args.include_self,'exclude_source':args.exclude_source,'query_name':args.audio.name}
    if args.metric: kwargs['metric']=args.metric
    if args.scale: kwargs['scale']=args.scale
    trace=search(extract_all(load_audio(args.audio,cfg),cfg),snapshot,cfg,**kwargs)
    db.log_query(trace)
    print(json.dumps(trace.top5,ensure_ascii=False,indent=2))
    if not args.no_export:
        out,archive=export_all(trace,snapshot,cfg); print(f'Kết quả: {out}\nZIP: {archive}')


if __name__=='__main__': main()
