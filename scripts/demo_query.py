"""Produce one in-dataset cross-recording query and three genuinely external OOD queries."""
from pathlib import Path
from src.config import load_config,project_path
from src.database import FeatureDB
from src.extract_all import extract_all
from src.preprocess import load_audio
from src.similarity import search
from src.viz.intermediate import export_all


def main():
    cfg=load_config(); db=FeatureDB(); snapshot=db.snapshot()
    root=project_path(cfg['dataset']['audio_dir'])
    samples=[(root/'violin/violin_001.wav',True)]
    samples += [(p,False) for p in sorted(project_path(cfg['dataset']['external_dir']).glob('*.wav'))]
    for path,exclude_source in samples:
        trace=search(extract_all(load_audio(path,cfg),cfg),snapshot,cfg,
                     exclude_source=exclude_source,query_name=path.name)
        db.log_query(trace); out,archive=export_all(trace,snapshot,cfg)
        print(path.name,[(r['clip_id'],round(r['similarity'],4)) for r in trace.top5],archive,flush=True)


if __name__=='__main__': main()
