"""Retrieval evaluation; strict source folds fit every scaler on training data only."""
from __future__ import annotations
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.model_selection import StratifiedGroupKFold

from src.config import GROUP_DIMS
from src.normalizer import ZScore
from src.similarity import dimension_divisor, group_distance

RETRIEVAL_METRICS = ('top1', 'p5', 'r5', 'map5', 'mrr10')
PR_CUTOFFS = (1, 5, 10, 20, 50, 100, 160)


def precision_recall_at_k(frame: pd.DataFrame, cutoffs: tuple[int, ...]) -> list[dict]:
    """Average per-query precision and recall, giving each query equal weight."""
    return [{'k': k, 'precision': float(frame[f'p{k}'].mean()),
             'recall': float(frame[f'r{k}'].mean())} for k in cutoffs]


def distance_matrix(q: dict, x: dict, weights: dict, metric: str = 'manhattan',
                    scale: str = 'dimension') -> np.ndarray:
    """Use same metric/group divisor as online ranking; rows queries, columns candidates."""
    metric_name={'manhattan':'cityblock','euclidean':'euclidean','cosine':'cosine'}[metric]
    n,m=len(next(iter(q.values()))),len(next(iter(x.values())))
    total=np.zeros((n,m),dtype=np.float64)
    for g,d in GROUP_DIMS.items():
        if weights[g]==0: continue
        if metric=='cosine':
            distances=np.stack([group_distance(v,x[g],metric)[0] for v in q[g]])
        else:
            distances=cdist(q[g],x[g],metric=metric_name)
        divisor=dimension_divisor(metric,d) if scale=='dimension' else 1.0
        total+=weights[g]*distances/divisor
    return total


def score_rankings(distances: np.ndarray, query_labels: np.ndarray, candidate_labels: np.ndarray,
                   query_ids: list[str] | None = None, *, cutoffs: tuple[int, ...] = ()) -> tuple[dict,pd.DataFrame,np.ndarray]:
    """Use only eligible candidates. Recall is zero when no eligible item matches."""
    if any(k < 1 for k in cutoffs):
        raise ValueError('K phải lớn hơn 0.')
    k_values = tuple(sorted({5, *cutoffs}))
    labels=sorted(set(query_labels)|set(candidate_labels)); label_index={v:i for i,v in enumerate(labels)}
    confusion=np.zeros((len(labels),len(labels)),dtype=int); rows=[]
    for i,d in enumerate(distances):
        order=np.flatnonzero(np.isfinite(d)); order=order[np.argsort(d[order],kind='stable')]
        if len(order)<5: raise ValueError('Cần ít nhất 5 ứng viên hợp lệ mỗi query khi đánh giá.')
        rel=(candidate_labels[order]==query_labels[i]); top=rel[:5]
        total_relevant=int(np.count_nonzero(rel))
        cumulative_hits = np.cumsum(rel[:k_values[-1]])
        ap=float(np.sum(np.cumsum(top)/np.arange(1,6)*top)/min(5,total_relevant)) if total_relevant else 0.0
        hits=np.flatnonzero(rel[:10]); rr=1/(int(hits[0])+1) if len(hits) else 0.0
        row = {'clip_id':query_ids[i] if query_ids else str(i),'instrument':query_labels[i],
            'top1':float(top[0]),'map5':ap,'mrr10':rr,'hits5':int(cumulative_hits[4]),
            'eligible_candidates':len(order),'relevant_candidates':total_relevant}
        for k in k_values:
            returned = min(k, len(order))
            matching = int(cumulative_hits[returned-1])
            row[f'p{k}'] = matching / returned
            row[f'r{k}'] = matching / total_relevant if total_relevant else 0.0
        rows.append(row)
        for j in order[:5]: confusion[label_index[query_labels[i]],label_index[candidate_labels[j]]]+=1
    frame=pd.DataFrame(rows)
    summary={k:float(frame[k].mean()) for k in RETRIEVAL_METRICS}
    summary.update(n_queries=len(frame),per_class=frame.groupby('instrument')[list(RETRIEVAL_METRICS)].mean().to_dict(orient='index'),
                   confusion_labels=labels,confusion_top5=confusion.tolist())
    return summary,frame,confusion


def corpus_evaluation(snapshot,weights: dict,metric: str='manhattan',*,use_zscore=True):
    x=snapshot.normalized if use_zscore else snapshot.raw
    d=distance_matrix(x,x,weights,metric)
    labels=np.array([c['instrument'] for c in snapshot.clips]); sources=np.array([c['source_key'] for c in snapshot.clips])
    ids=[c['clip_id'] for c in snapshot.clips]; results={}; details={}
    for mode in ['loo','exclude_same_recording']:
        masked=d.copy()
        if mode=='loo': np.fill_diagonal(masked,np.inf)
        else: masked[sources[:,None]==sources[None,:]]=np.inf
        results[mode],details[mode],_=score_rankings(masked,labels,labels,ids)
    return results,details


def strict_source_folds(snapshot,cfg: dict,weights: dict):
    """Five folds of entirely unseen source recordings; no query-fitted normalization."""
    clips=snapshot.clips; y=np.array([c['instrument'] for c in clips]); source=np.array([c['source_key'] for c in clips])
    splitter=StratifiedGroupKFold(n_splits=cfg['evaluation']['folds'],shuffle=True,random_state=cfg['evaluation']['seed'])
    frames=[]; fold_info=[]; total_confusion=None
    for fold,(train,test) in enumerate(splitter.split(np.zeros(len(y)),y,source),1):
        if set(source[train]) & set(source[test]): raise AssertionError('Source leakage')
        train_raw={g:x[train] for g,x in snapshot.raw.items()}; scaler=ZScore.fit(train_raw)
        x=scaler.transform(train_raw); q=scaler.transform({g:v[test] for g,v in snapshot.raw.items()})
        d=distance_matrix(q,x,weights)
        summary,frame,confusion=score_rankings(d,y[test],y[train],[clips[i]['clip_id'] for i in test],cutoffs=PR_CUTOFFS)
        frame['fold']=fold; frames.append(frame)
        total_confusion=confusion if total_confusion is None else total_confusion+confusion
        fold_info.append({'fold':fold,'train_clips':len(train),'test_clips':len(test),
            'train_sources':len(set(source[train])),'test_sources':len(set(source[test])),
            'train_source_keys':sorted(set(source[train])),'test_source_keys':sorted(set(source[test])),
            'scaler_fit':'train_only','top1':summary['top1'],'p5':summary['p5'],'r5':summary['r5']})
    all_rows=pd.concat(frames,ignore_index=True)
    summary={k:float(all_rows[k].mean()) for k in RETRIEVAL_METRICS}
    summary.update(n_queries=len(all_rows),folds=fold_info,
        per_class=all_rows.groupby('instrument')[list(RETRIEVAL_METRICS)].mean().to_dict(orient='index'),
        precision_recall_at_k=precision_recall_at_k(all_rows,PR_CUTOFFS),
        confusion_labels=sorted(set(y)),confusion_top5=total_confusion.tolist(),
        interpretation='Test recordings absent from candidate index; scaler fitted on training recordings only. Fixed weights inherited from supplied report, not an independently tuned benchmark.')
    return summary,all_rows
