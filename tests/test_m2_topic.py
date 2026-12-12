import numpy as np
from collections import Counter

from kbsum.modules.m2_eval.topic import neighbors as nb
from kbsum.modules.m2_eval.topic.triples import norm, to_set


def test_kg_similarity_overlap_exact_match():
    T = [{("a", "추세", "상승"), ("b", "지역", "서울")}, {("a", "추세", "상승")}, {("c", "추세", "하락")}]
    S = nb.kg_similarity(T, "overlap")
    assert S[0, 1] == 1.0 and S[0, 2] == 0.0 and S[0, 0] == 0.0
    assert abs(nb.kg_similarity(T, "jaccard")[0, 1] - 0.5) < 1e-6


def test_kgn_alpha_zero_is_knn_and_shrinks_shared():
    rng = np.random.default_rng(0)
    Z = rng.normal(size=(20, 8))
    D = nb.cosine_distance(Z)
    S = np.zeros_like(D); S[0, 5] = S[5, 0] = 1.0
    assert np.allclose(nb.kgn_distance(Z, S, 0.0), D, atol=1e-5)
    assert nb.kgn_distance(Z, S, 1.0)[0, 5] == 0.0
    assert nb.retention(nb.topk(D, 5), nb.topk(D, 5)) == 1.0


def test_snn_and_communities_shapes():
    rng = np.random.default_rng(1)
    Z = np.vstack([rng.normal(0, .1, (15, 4)) + 3, rng.normal(0, .1, (15, 4)) - 3])
    D = nb.cosine_distance(Z)
    idx = nb.snn_neighbors(D, 5)
    assert idx.shape == (30, 5)
    lab = nb.communities(nb.topk(D, 5))
    assert len(set(lab[:15]) & set(lab[15:])) == 0


def test_js_similarity_and_norm():
    assert nb.js_similarity(Counter({1: 2}), Counter({1: 5})) == 1.0
    assert nb.js_similarity(Counter({1: 1}), Counter({2: 1})) == 0.0
    assert norm("주택 매매가격 0.13%") == "주택_매매가격"
    assert to_set([{"s": "a", "p": "유형", "o": "지표"}, {"s": "a", "p": "없는술어", "o": "x"}], drop_type=True) == set()
