from pathlib import Path
import numpy as np
import pytest
from src.config import load_config,GROUP_DIMS,fingerprint
from src.database import FeatureDB
from src.normalizer import ZScore
from src.preprocess import AudioData
from src.extract_all import Extraction


@pytest.fixture
def cfg(): return load_config()


@pytest.fixture
def sqlite_index(tmp_path,cfg):
    db=FeatureDB(settings={'backend':'sqlite','path':tmp_path/'test.sqlite3'}); db.initialize()
    rng=np.random.default_rng(10); n=12
    raw={g:rng.normal(size=(n,d)).astype(np.float32) for g,d in GROUP_DIMS.items()}
    clips=[{'clip_id':f'clip_{i:03d}','filename':f'violin/clip_{i:03d}.wav',
        'instrument':'violin' if i<6 else 'cello','group_type':'bowed','playing_technique':'arco',
        'duration_sec':8.0,'sample_rate':22050,'sha256':f'{i:064x}',
        'source_key':f'youtube::recording_{i//2}',
        'metadata':{'source_title':f'Recording {i//2}','performer':'Fixture'}} for i in range(n)]
    state={'version':'fixture-v1','fingerprint':fingerprint(cfg),'clip_count':n}
    summaries=[tuple(float(v) for v in np.r_[raw['spectral'][i,[0,2,4]],raw['energy'][i,[0,2]],.01]) for i in range(n)]
    db.publish(clips,raw,ZScore.fit(raw),state,summaries)
    snap=db.snapshot()
    audio=AudioData(np.zeros(22050,dtype=np.float32),22050,clips[0]['sha256'],{'duration_sec':1.0})
    extraction=Extraction(audio,{g:v[0].copy() for g,v in raw.items()},{},1.0)
    return db,snap,extraction
