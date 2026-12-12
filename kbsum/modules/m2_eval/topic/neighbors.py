"""이웃 구성 방법. KG-Neighbor(WSDM 2027) 의 트리플 유사도·KG 유도 거리·이웃 선택·이웃 유지율은
셀렉트스타 공식 구현(github.com/selectstar-ai/KG_Neighbor 의 kg_neighbor 패키지)을 그대로 불러 쓴다.
이 파일이 직접 구현하는 것은 공식 저장소에 없는 비교 기준(SNN), 주제 클러스터(Louvain), 분포 비교(JS)뿐이다.

- knn          임베딩 코사인 거리 top-k
- snn          공유 최근접 이웃 수(|N_k(i) ∩ N_k(j)| / k)로 후보를 다시 순위화
- kgn          D = D_emb · (1 − α · S_kg). S_kg 는 문장별 트리플 집합의 유사도(글자까지 같은 트리플만 공유로 침)
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np

Triple = tuple[str, str, str]


# ── 공식 구현(selectstar-ai/KG_Neighbor, kg_neighbor 패키지) 호출 ─────────────
# 설치: pip install -e <KG_Neighbor 저장소>  (저장소 코드는 이 저장소에 복사하지 않고 패키지로 불러 쓴다)
def kg_similarity(triples: list[set[Triple]], measure: str = "overlap") -> np.ndarray:
    """트리플 집합 유사도 S_kg (논문 식 1~3). 공식 kg_neighbor.similarity.kg_similarity."""
    from kg_neighbor.similarity import kg_similarity as _official
    if not triples or not set().union(*triples):
        return np.zeros((len(triples), len(triples)), dtype=np.float32)
    return np.asarray(_official(triples, measure), dtype=np.float32)


def cosine_distance(Z: np.ndarray) -> np.ndarray:
    from sklearn.metrics.pairwise import cosine_distances
    D = cosine_distances(Z).astype(np.float32)
    np.fill_diagonal(D, 0.0)
    return np.maximum(D, 0.0)


def kgn_distance(Z: np.ndarray, S_kg: np.ndarray, alpha: float) -> np.ndarray:
    """D_kgn = D_emb · (1 − α · S_kg) (논문 식 4~6). 공식 kg_neighbor.neighbors.kg_guided_distance. 입력은 임베딩 Z."""
    from kg_neighbor.neighbors import kg_guided_distance
    return kg_guided_distance(Z, S_kg, alpha)


def kgn_neighbors(Z: np.ndarray, S_kg: np.ndarray, alpha: float, k: int) -> np.ndarray:
    """공식 KGNeighbors 로 top-k 이웃(자기 자신 제외)."""
    from kg_neighbor import KGNeighbors
    return KGNeighbors(n_neighbors=k, alpha=alpha, S_kg=S_kg).fit(Z).kneighbors(return_distance=False)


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
    """kNN 이웃 유지율. 공식 kg_neighbor.metrics.neighbor_retention."""
    from kg_neighbor.metrics import neighbor_retention
    return float(neighbor_retention(np.asarray(idx), np.asarray(base)))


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
