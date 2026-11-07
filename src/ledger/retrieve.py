"""Retrieval primitives: BM25 (SQLite FTS5), dense cosine search, and reciprocal
rank fusion."""

from __future__ import annotations

import numpy as np

from .store import Store


def rrf(lists: list[list[str]], k: int = 60, weights: list[float] | None = None) -> dict[str, float]:
    """Reciprocal rank fusion: score(d) = sum_i w_i / (k + rank_i(d))."""
    scores: dict[str, float] = {}
    for li, lst in enumerate(lists):
        w = weights[li] if weights else 1.0
        for rank, doc in enumerate(lst):
            scores[doc] = scores.get(doc, 0.0) + w / (k + rank + 1)
    return scores


def bm25_lists(store: Store, ns: str, table: str, queries: list[str], k: int) -> list[list[str]]:
    return [[i for i, _ in store.fts(ns, table, q, k)] for q in queries]


def dense_lists(store: Store, ns: str, item_type: str, model: str, qvecs: np.ndarray,
                k: int) -> list[list[str]]:
    ids, mat = store.vectors(ns, item_type, model)
    if not ids or qvecs.size == 0:
        return [[] for _ in range(len(qvecs))]
    sims = qvecs @ mat.T                    # vectors are L2-normalised
    out = []
    for row in sims:
        top = np.argsort(-row)[:k]
        out.append([ids[i] for i in top])
    return out


def dense_scores(store: Store, ns: str, item_type: str, model: str,
                 qvec: np.ndarray) -> dict[str, float]:
    ids, mat = store.vectors(ns, item_type, model)
    if not ids:
        return {}
    return dict(zip(ids, (mat @ qvec).tolist()))
