"""이웃 구성 방법. KG-Neighbor(WSDM 2027) 논문의 식을 이 과제에 맞게 다시 쓴 것이다.
공식 저장소(CC BY-NC-ND 4.0)의 코드는 복사하지 않았다.

- knn          임베딩 코사인 거리 top-k
- snn          공유 최근접 이웃 수(|N_k(i) ∩ N_k(j)| / k)로 후보를 다시 순위화
- kgn          D = D_emb · (1 − α · S_kg). S_kg 는 문장별 트리플 집합의 유사도(글자까지 같은 트리플만 공유로 침)
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np

Triple = tuple[str, str, str]


# ── 트리플 유사도 S_kg (논문 식 1~3) ─────────────────────────────────────
def _binary(triples: list[set[Triple]]):
    vocab = {t: j for j, t in enumerate(sorted(set().union(*triples)))} if triples else {}
    X = np.zeros((len(triples), len(vocab)), dtype=np.float32)
    for i, T in enumerate(triples):
        for t in T:
            X[i, vocab[t]] = 1.0
    return X


def kg_similarity(triples: list[set[Triple]], measure: str = "overlap") -> np.ndarray:
    X = _binary(triples)
    n = len(triples)
    if X.shape[1] == 0:
        return np.zeros((n, n), dtype=np.float32)
    inter = X @ X.T
    size = X.sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        if measure == "overlap":
            S = inter / np.minimum(size[:, None], size[None, :])
        elif measure == "jaccard":
            S = inter / (size[:, None] + size[None, :] - inter)
        elif measure == "idf_cosine":
            df = X.sum(0)
            W = X * np.log(n / np.maximum(df, 1))[None, :]
            nr = np.linalg.norm(W, axis=1)
            S = (W @ W.T) / (nr[:, None] * nr[None, :])
        elif measure == "adamic_adar":
            df = X.sum(0)
            w = np.where(df > 1, 1.0 / np.log(np.maximum(df, 2)), 0.0)
            S = (X * w[None, :]) @ X.T
            S = S / S.max() if S.max() > 0 else S
        else:
            raise ValueError(f"모르는 유사도 {measure}")
    S = np.nan_to_num(S, nan=0.0, posinf=0.0).astype(np.float32)
    np.fill_diagonal(S, 0.0)
    return np.clip(S, 0.0, 1.0)


# ── 거리와 이웃 ─────────────────────────────────────────────────────────
def cosine_distance(Z: np.ndarray) -> np.ndarray:
    Zn = Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)
    D = 1.0 - Zn @ Zn.T
    np.fill_diagonal(D, 0.0)
    return np.maximum(D, 0.0).astype(np.float32)


def kgn_distance(D_emb: np.ndarray, S_kg: np.ndarray, alpha: float) -> np.ndarray:
    D = D_emb * (1.0 - alpha * S_kg)
    D = (D + D.T) / 2
    np.fill_diagonal(D, 0.0)
    return D


def topk(D: np.ndarray, k: int) -> np.ndarray:
    Dq = D.copy()
    np.fill_diagonal(Dq, np.inf)
    idx = np.argpartition(Dq, kth=k - 1, axis=1)[:, :k]
    rows = np.arange(len(D))[:, None]
    return idx[rows, np.argsort(Dq[rows, idx], axis=1)]


def snn_neighbors(D_emb: np.ndarray, k: int, pool: int = 50) -> np.ndarray:
    """코사인 top-pool 후보 안에서 공유 이웃 수가 많은 순(같으면 거리 순)으로 k개."""
    base = topk(D_emb, k)
    sets = [set(r) for r in base]
    cand = topk(D_emb, min(pool, len(D_emb) - 1))
    out = []
    for i, row in enumerate(cand):
        scored = sorted(row, key=lambda j: (-len(sets[i] & sets[j]), D_emb[i, j]))
        out.append(scored[:k])
    return np.array(out)


def retention(idx: np.ndarray, base: np.ndarray) -> float:
    k = idx.shape[1]
    return float(np.mean([len(set(a) & set(b)) / k for a, b in zip(idx, base)]))


# ── 클러스터 (이웃 그래프의 Louvain 커뮤니티) ────────────────────────────
def communities(idx: np.ndarray, seed: int = 0, resolution: float = 1.0) -> np.ndarray:
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(range(len(idx)))
    for i, row in enumerate(idx):
        for j in row:
            if G.has_edge(i, int(j)):
                G[i][int(j)]["weight"] += 1.0
            else:
                G.add_edge(i, int(j), weight=1.0)
    lab = np.zeros(len(idx), dtype=int)
    for c, nodes in enumerate(nx.community.louvain_communities(G, weight="weight", seed=seed, resolution=resolution)):
        lab[list(nodes)] = c
    return lab


def js_similarity(a: Counter, b: Counter) -> float | None:
    """1 − JS 거리(밑 2). 두 분포가 같으면 1."""
    if not a or not b:
        return None
    ks = set(a) | set(b)
    pa = {x: a.get(x, 0) / sum(a.values()) for x in ks}
    pb = {x: b.get(x, 0) / sum(b.values()) for x in ks}
    m = {x: (pa[x] + pb[x]) / 2 for x in ks}
    kl = lambda p: sum(p[x] * math.log2(p[x] / m[x]) for x in ks if p[x] > 0)
    return 1.0 - (kl(pa) + kl(pb)) / 2
