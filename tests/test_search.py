import numpy as np
import pytest
from src.config import GROUP_DIMS,validate_weights
from src.normalizer import ZScore
from src.similarity import group_distance,prepare_query,rank_prepared


def test_zscore_population_and_constant_dimension():
    data={'x':np.array([[2,9],[4,9],[6,9]],dtype=np.float32)}
    scaler=ZScore.fit(data); got=scaler.transform(data)['x']
    np.testing.assert_allclose(got[:,0],[-1.2247449,0,1.2247449],rtol=1e-6)
    assert not got[:,1].any()
    before=scaler.mean['x'].copy(); scaler.transform({'x':np.array([100,999])})
    np.testing.assert_array_equal(scaler.mean['x'],before)
    assert scaler.transform({'x':np.array([100,999])})['x'][1]==0


@pytest.mark.parametrize('weights',[{},dict(timbre=.5,pitch=.05,spectral=.35,energy=.2),
    dict(timbre=float('nan'),pitch=0,spectral=0,energy=1),dict(timbre=-1,pitch=0,spectral=1,energy=1)])
def test_invalid_weights(weights):
    with pytest.raises(ValueError): validate_weights(weights)


@pytest.mark.parametrize('metric,expected',[('manhattan',7.0),('euclidean',5.0),('cosine',1.0)])
def test_distance_known_geometry(metric,expected):
    d,_=group_distance(np.array([0.,0.]),np.array([[3.,4.]]),metric)
    assert float(d[0])==pytest.approx(expected)


def test_cosine_zero_vectors_are_finite():
    d,_=group_distance(np.zeros(3),np.array([[0,0,0],[1,0,0]]),'cosine')
    np.testing.assert_array_equal(d,[0,1])


@pytest.mark.parametrize('metric',['manhattan','euclidean','cosine'])
@pytest.mark.parametrize('scale',['dimension','median','none'])
def test_self_match_and_sum_of_contributions(sqlite_index,cfg,metric,scale):
    _,snap,extraction=sqlite_index
    prepared=prepare_query(extraction,snap,metric)
    trace=rank_prepared(prepared,snap,weights=cfg['search']['weights'],scale=scale,exclude_self=False)
    assert trace.top5[0]['clip_id']=='clip_000'
    assert trace.top5[0]['D_total']==pytest.approx(0,abs=1e-6)
    assert trace.top5[0]['similarity']==pytest.approx(1,abs=1e-6)
    for row in trace.top5:
        parts=trace.breakdown[trace.breakdown.clip_id==row['clip_id']]
        assert parts.contribution.sum()==pytest.approx(row['D_total'])
    assert all(trace.top5[i]['similarity']>=trace.top5[i+1]['similarity'] for i in range(4))


def test_exclude_self_and_entire_recording(sqlite_index,cfg):
    _,snap,extraction=sqlite_index; q=prepare_query(extraction,snap,'manhattan')
    trace=rank_prepared(q,snap,weights=cfg['search']['weights'],exclude_source=True)
    assert len(trace.top5)==5
    assert not any(r['source_key']=='youtube::recording_0' for r in trace.top10)
    assert trace.settings['eligible_count']==10


def test_reweight_reuses_prepared_and_recomputes_exactly(sqlite_index,cfg):
    _,snap,extraction=sqlite_index; q=prepare_query(extraction,snap,'manhattan')
    weights={g:float(g=='pitch') for g in GROUP_DIMS}
    trace=rank_prepared(q,snap,weights=weights,exclude_self=False)
    np.testing.assert_allclose(trace.distances.D_total,q.raw_distances['pitch']/12)
    assert trace.extraction is extraction


def test_wrong_index_prepared_rejected(sqlite_index,cfg):
    _,snap,extraction=sqlite_index; q=prepare_query(extraction,snap,'manhattan'); q.index_version='stale'
    with pytest.raises(ValueError,match='phiên bản'): rank_prepared(q,snap,weights=cfg['search']['weights'])
