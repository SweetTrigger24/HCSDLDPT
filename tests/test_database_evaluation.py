import copy
import os
import json
import sqlite3
import numpy as np
import pytest
from src.config import GROUP_DIMS,project_path
from src.database import FeatureDB
from src.evaluation import score_rankings,distance_matrix,strict_source_folds
from src.normalizer import ZScore
from src.similarity import prepare_query,rank_prepared


def test_sqlite_roundtrip_and_constraints(sqlite_index):
    db,snap,_=sqlite_index
    assert db.counts()['features']==48
    assert db.counts()['norm_stats']==55
    for g in GROUP_DIMS:
        np.testing.assert_array_equal(snap.scaler.transform(snap.raw)[g],snap.normalized[g])
    with pytest.raises(sqlite3.IntegrityError):
        with db.connection() as con: con.execute("UPDATE features SET vector=? WHERE clip_pk=1 AND group_name='timbre'",(b'bad',))
    assert db.snapshot().state['version']=='fixture-v1'


def test_failed_publish_rolls_back_old_index(sqlite_index):
    db,snap,_=sqlite_index
    clips=copy.deepcopy(snap.clips)
    clips[1]['clip_id']=clips[0]['clip_id']
    with pytest.raises(sqlite3.IntegrityError):
        db.publish(clips,snap.raw,snap.scaler,{'version':'bad','fingerprint':'bad','clip_count':12},[(1,2,3,.1,.2,.01)]*12,rebuild=True)
    assert db.snapshot().state['version']=='fixture-v1'
    assert db.counts()['audio_clips']==12


def test_evaluation_matrix_matches_online(sqlite_index,cfg):
    _,snap,extraction=sqlite_index
    trace=rank_prepared(prepare_query(extraction,snap,'manhattan'),snap,weights=cfg['search']['weights'],exclude_self=False)
    matrix=distance_matrix(snap.normalized,snap.normalized,cfg['search']['weights'])
    np.testing.assert_allclose(matrix[0],trace.distances.D_total,atol=1e-7)


def test_metrics_use_only_eligible_candidates():
    distances=np.array([[np.inf,1,2,3,4,5,6]],dtype=float)
    labels=np.array(['A','A','B','A','B','B','A'])
    score,rows,_=score_rankings(distances,np.array(['A']),labels,cutoffs=(1,10))
    assert score['p5']==pytest.approx(2/5)
    assert score['r5']==pytest.approx(2/3)
    assert rows.iloc[0]['hits5']==2
    assert rows.iloc[0]['relevant_candidates']==3
    assert rows.iloc[0]['p10']==pytest.approx(3/6)
    assert rows.iloc[0]['r10']==1
    assert score['map5']==pytest.approx((1+2/3)/3)
    assert score['mrr10']==1


def test_strict_group_folds_are_disjoint(sqlite_index,cfg):
    _,snap,_=sqlite_index
    cfg=copy.deepcopy(cfg); cfg['evaluation']['folds']=3
    summary,rows=strict_source_folds(snap,cfg,cfg['search']['weights'])
    assert len(rows)==12
    assert rows.clip_id.nunique()==12
    at_five=next(point for point in summary['precision_recall_at_k'] if point['k']==5)
    assert at_five['precision']==pytest.approx(summary['p5'])
    assert at_five['recall']==pytest.approx((rows.hits5/rows.relevant_candidates).mean())
    for fold in summary['folds']:
        assert not set(fold['train_source_keys']) & set(fold['test_source_keys'])
        assert fold['scaler_fit']=='train_only'


@pytest.mark.integration
@pytest.mark.skipif(os.getenv('CBAR_INTEGRATION')!='1',reason='Set CBAR_INTEGRATION=1 for real MySQL and export checks')
@pytest.mark.parametrize('gain',[1.0,8.0])
@pytest.mark.parametrize('clip_id',['violin_001','violin_081'])
def test_mysql_index_and_export_reconstruct_ranking(cfg,tmp_path,gain,clip_id):
    from src.preprocess import load_audio,prepare_samples
    from src.extract_all import extract_all
    from src.similarity import search
    from src.viz.intermediate import export_all
    from scripts.verify_index import verify
    db=FeatureDB(); snap=db.snapshot(); assert verify(db,cfg,files=True)['passed']
    clip=next(c for c in snap.clips if c['clip_id']==clip_id)
    audio=load_audio(project_path(cfg['dataset']['audio_dir'])/clip['filename'],cfg)
    if gain!=1:
        audio=prepare_samples(audio.samples*gain,audio.sample_rate,cfg)
        assert audio.info['peak']>1
    known_source=clip['source_key']
    trace=search(extract_all(audio,cfg),snap,cfg,exclude_source=True,query_source_key=known_source,query_name='integration.wav')
    out,archive=export_all(trace,snap,cfg,tmp_path/'trace')
    payload=json.loads((out/'12_trace.json').read_text(encoding='utf-8'))
    total=np.zeros(len(snap.clips))
    for g,d in GROUP_DIMS.items():
        q=np.array(payload['query_normalized'][g]); x=np.array(payload['candidate_normalized'][g])
        total+=cfg['search']['weights'][g]*np.abs(x-q).sum(axis=1)/d
    eligible=np.array([r['eligible'] for r in payload['distances']]); indices=np.flatnonzero(eligible)
    order=indices[np.argsort(total[indices],kind='stable')][:5]
    assert [payload['distances'][i]['clip_id'] for i in order]==[r['clip_id'] for r in payload['top5']]
    np.testing.assert_allclose(total,[r['D_total'] for r in payload['distances']],atol=1e-7)
    assert archive.exists() and len(list(out.glob('*.png')))==8
    import soundfile as sf
    saved,sr=sf.read(out/'query_processed.wav',dtype='float32')
    np.testing.assert_array_equal(saved,trace.extraction.audio.samples)
    assert sf.info(out/'query_processed.wav').subtype=='FLOAT'


def test_snapshot_rejects_inconsistent_state(sqlite_index):
    db,_,_=sqlite_index
    with db.connection() as con:
        con.execute("UPDATE index_state SET version='changed-outside-transaction'")
    with pytest.raises(ValueError,match='index_state'):
        db.snapshot()


def test_snapshot_rejects_nonfinite_scaler(sqlite_index):
    db,_,_=sqlite_index
    with db.connection() as con:
        con.execute("UPDATE norm_stats SET mean_val=NULL WHERE group_name='timbre' AND dim_index=0")
    with pytest.raises(ValueError,match='Z-score'):
        db.snapshot()


def test_verifier_detects_changed_feature_metadata(sqlite_index,cfg):
    from scripts.verify_index import verify
    db,_,_=sqlite_index
    cfg=copy.deepcopy(cfg);cfg['dataset']['expected_files']=12
    assert verify(db,cfg,files=False)['passed']
    with db.connection() as con:
        con.execute("UPDATE feature_meta SET feature_name='incorrect' WHERE group_name='timbre' AND dim_index=0")
    result=verify(db,cfg,files=False)
    assert not result['passed'] and any('feature_meta' in e for e in result['errors'])


def test_verifier_detects_summary_vector_disagreement(sqlite_index,cfg):
    from scripts.verify_index import verify
    db,_,_=sqlite_index
    cfg=copy.deepcopy(cfg);cfg['dataset']['expected_files']=12
    assert verify(db,cfg,files=False)['passed']
    with db.connection() as con:
        con.execute('UPDATE acoustic_summary SET centroid_mean=99999 WHERE clip_pk=1')
    result=verify(db,cfg,files=False)
    assert not result['passed'] and any('không khớp vector' in e for e in result['errors'])


def test_invalid_publish_is_rejected_before_replacing_index(sqlite_index):
    db,snap,_=sqlite_index;raw={g:x.copy() for g,x in snap.raw.items()}
    raw['energy'][0,0]=np.nan
    with pytest.raises(ValueError,match='raw energy'):
        db.publish(snap.clips,raw,snap.scaler,snap.state,[(1,2,3,.1,.2,.01)]*12,rebuild=True)
    assert db.snapshot().state['version']=='fixture-v1'
