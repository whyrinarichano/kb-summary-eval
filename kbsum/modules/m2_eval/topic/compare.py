"""요약 포함량 측정 방법 비교.

입력은 평가 결과(results.jsonl): 보고서마다 본문 핵심 사실(K, nugget)과 요약 원자 사실(F), 판정기의 포함 판정.

비교하는 방법 (보고서마다 0~1 점수)
  주장  nugget_v_strict   AutoNuggetizer 주 지표. 중요도 상 nugget 중 세부까지 담긴 비율 (LLM 판정)
        nugget_a          전체 nugget, 부분 포함 0.5
  문장  emb_match@τ       본문 nugget 이 요약 사실 중 하나와 코사인 유사도 τ 이상이면 포함 (판정 없음)
        lexical_match     글자 2-gram 자카드 0.3 이상이면 포함 (판정 없음)
  사실  triple_recall     본문 트리플 중 요약 트리플과 글자까지 같은 비율
  주제  topic_cov[방법]   같은 유형 보고서 전체의 K+F 를 이웃 그래프로 묶은 클러스터(주제) 중
                          그 보고서 본문 nugget 이 있는 주제를 요약 사실이 몇 개나 건드렸나
        topic_js[방법]    본문 nugget 의 주제 분포와 요약 사실의 주제 분포의 1 − JS 거리
  이웃 그래프 방법: knn, snn, kgn(유사도 4종 × α)

방법이 맞는지 보는 기준 (라벨 없이)
  link_lift      판정기가 '이 nugget 을 이 요약 단위가 담았다'고 짝지은 (K, F) 쌍이 같은 주제에 들어간 비율 ÷ 우연 기댓값
  retention      kNN 이웃이 얼마나 남았나 (논문의 neighbor retention)
  spearman       보고서별 점수가 nugget_v_strict(판정기), 사람 라벨(있으면)과 얼마나 같은 순서인가
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.logging import get_logger
from kbsum.modules.m2_eval.topic import neighbors as nb
from kbsum.modules.m2_eval.topic import triples as tr

log = get_logger("m2.topic")
KEYS = {"extractor", "results", "out", "model", "concurrency", "timeout_s", "encoders", "k", "alphas", "measures",
        "tau", "ids", "human", "plots", "resolution", "plot_reports", "labels"}
TYPE_KO = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리", "issue_insight": "이슈 제언"}


# ── 데이터 ─────────────────────────────────────────────────────────────
def load_points(results: Path, ids: list[str] | None, labels: dict[str, str] | None = None) -> tuple[list[dict], list[dict]]:
    """points: K·F 문장 하나가 점 하나. reports: 보고서별 판정 정보."""
    pts, reps = [], []
    for line in results.open(encoding="utf-8"):
        r = json.loads(line)
        if ids and r["report_id"] not in ids:
            continue
        cv = {c["id"]: c for c in r["cover"]}
        pos = {s["sid"]: s["pos"] for s in r["sections"]}
        typ = (labels or {}).get(r["report_id"]) or TYPE_KO.get(r.get("summary_type"), r.get("summary_type"))
        rep = {"report_id": r["report_id"], "type": typ,
               "K": [], "F": [], "links": []}
        for k in r["keyfacts"]:
            if k["id"] not in cv:
                continue
            c = cv[k["id"]]
            rep["K"].append(len(pts))
            pts.append({"rid": r["report_id"], "kind": "K", "id": k["id"], "text": k["text"], "imp": k["importance"],
                        "covered": bool(c["covered"]), "strict": bool(c["covered"] and not c["detail_missing"]),
                        "units": c.get("units", []), "pos": pos.get(k["section"])})
        for i, f in enumerate(r["facts"]):
            rep["F"].append(len(pts))
            pts.append({"rid": r["report_id"], "kind": "F", "id": f"F{i + 1}", "text": f["fact"], "unit": f["unit"],
                        "supported": bool(f["supported"])})
        unit_f = defaultdict(list)
        for j in rep["F"]:
            unit_f[pts[j]["unit"]].append(j)
        for j in rep["K"]:
            for u in pts[j]["units"]:
                rep["links"] += [(j, f) for f in unit_f.get(u, [])]
        if rep["K"] and rep["F"]:
            reps.append(rep)
    return pts, reps


# ── 트리플 ─────────────────────────────────────────────────────────────
async def _extract(pts: list[dict], reps: list[dict], llm, conc: int, extractor: str = "inline") -> dict[str, list[dict]]:
    sem = asyncio.Semaphore(conc)
    out: dict[str, list[dict]] = {}
    cost = [0.0]
    system = tr.official_system() if extractor == "official" else tr.SYSTEM
    mk = tr.official_prompt if extractor == "official" else tr.prompt

    async def one(rep):
        idx = rep["K"] + rep["F"]
        items = [(pts[i]["id"], pts[i]["text"]) for i in idx]
        async with sem:
            res = await llm.call(system, mk(items), tr.SCHEMA, tag=f"{rep['report_id']}_kg")
        cost[0] += res.cost_usd
        got = {x["id"]: x["triples"] for x in res.data.get("items", [])}
        for i in idx:
            out[f"{pts[i]['rid']}/{pts[i]['id']}"] = got.get(pts[i]["id"], [])

    rs = await asyncio.gather(*(one(r) for r in reps), return_exceptions=True)
    fails = [r["report_id"] for r, e in zip(reps, rs) if isinstance(e, Exception)]
    if fails:
        log.warning("트리플 추출 실패 %d건: %s", len(fails), fails[:10])
    log.info("트리플 추출 비용 $%.2f (캐시 제외)", cost[0])
    return out


# ── 임베딩 ─────────────────────────────────────────────────────────────
def embed(texts: list[str], encoder: str, cache: Path) -> np.ndarray:
    h = hashlib.sha1(("\n".join(texts) + encoder).encode()).hexdigest()[:16]
    p = cache / f"emb_{encoder.replace('/', '_')}_{h}.npy"
    if p.exists():
        return np.load(p)
    from sentence_transformers import SentenceTransformer
    log.info("임베딩 %s: %d문장 (추론만)", encoder, len(texts))
    m = SentenceTransformer(encoder, device="cpu")
    Z = m.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)
    cache.mkdir(parents=True, exist_ok=True)
    np.save(p, Z)
    return Z


# ── 문장 단위 기준선 ───────────────────────────────────────────────────
def _bigrams(s: str) -> set[str]:
    s = "".join(s.split())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def sentence_scores(pts, reps, Z_by_enc: dict[str, np.ndarray], taus: list[float], T: list[set]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for rep in reps:
        K, F = rep["K"], rep["F"]
        vital = [k for k in K if pts[k]["imp"] == "상"]
        s: dict[str, Any] = {
            "nugget_v_strict": (sum(pts[k]["strict"] for k in vital) / len(vital)) if vital else None,
            "nugget_a": sum(1 if pts[k]["strict"] else 0.5 if pts[k]["covered"] else 0 for k in K) / len(K),
            "nugget_cover": sum(pts[k]["covered"] for k in K) / len(K),
        }
        for enc, Z in Z_by_enc.items():
            sim = Z[K] @ Z[F].T
            best = sim.max(1)
            for t in taus:
                s[f"emb_match@{t}|{enc.split('/')[-1]}"] = float((best >= t).mean())
        bf = [_bigrams(pts[f]["text"]) for f in F]
        def lex(k):
            a = _bigrams(pts[k]["text"])
            return max((len(a & b) / len(a | b) if a | b else 0) for b in bf)
        s["lexical_match"] = sum(lex(k) >= 0.3 for k in K) / len(K)
        tb = set().union(*(T[k] for k in K)) if K else set()
        ts = set().union(*(T[f] for f in F)) if F else set()
        tb = {t for t in tb if t[1] != "유형"}
        ts = {t for t in ts if t[1] != "유형"}
        s["triple_recall"] = len(tb & ts) / len(tb) if tb else None
        out[rep["report_id"]] = s
    return out


# ── 주제(클러스터) 단위 ────────────────────────────────────────────────
def topic_methods(D_emb: np.ndarray, Tsub: list[set], k: int, alphas: list[float], measures: list[str], Z: np.ndarray):
    """{방법 이름: 이웃 idx}. 같은 거리 행렬로 지도도 그리도록 거리도 돌려준다.
    kgn_* 은 공식 kg_neighbor 패키지(S_kg, D_kgn, 이웃 선택)로 계산한다."""
    out = {"knn": (nb.topk(D_emb, k), D_emb), "snn": (nb.snn_neighbors(D_emb, k), None)}
    for m in measures:
        S = nb.kg_similarity(Tsub, m)
        for a in alphas:
            D = nb.kgn_distance(Z, S, a)
            out[f"kgn_{m}_a{a}"] = (nb.topk(D, k), D)
    return out


def evaluate_group(pts, reps, idx_g: list[int], Z: np.ndarray, T: list[set], cfg: dict) -> tuple[dict, dict, dict]:
    """한 유형의 점들로 방법마다 클러스터를 만들고 품질 지표와 보고서별 주제 점수를 낸다."""
    loc = {g: i for i, g in enumerate(idx_g)}
    D_emb = nb.cosine_distance(Z[idx_g])
    Tsub = [T[g] for g in idx_g]
    k = min(cfg["k"], len(idx_g) - 1)
    methods = topic_methods(D_emb, Tsub, k, cfg["alphas"], cfg["measures"], Z[idx_g])
    base = methods["knn"][0]
    quality, per_rep, labels_all = {}, defaultdict(dict), {}
    links = [(loc[a], loc[b]) for r in reps for a, b in r["links"] if a in loc and b in loc]
    for name, (idx, _) in methods.items():
        lab = nb.communities(idx, resolution=cfg["resolution"])
        labels_all[name] = lab
        n = len(lab)
        p = np.bincount(lab) / n
        chance = float((p ** 2).sum())
        agree = float(np.mean([lab[a] == lab[b] for a, b in links])) if links else None
        quality[name] = {"n_clusters": int(lab.max() + 1), "retention": round(nb.retention(idx, base), 4),
                         "link_agree": round(agree, 4) if agree is not None else None,
                         "chance": round(chance, 4),
                         "link_lift": round(agree / chance, 2) if agree is not None and chance else None}
        for r in reps:
            ck = Counter(lab[loc[x]] for x in r["K"] if x in loc)
            cf = Counter(lab[loc[x]] for x in r["F"] if x in loc)
            if not ck:
                continue
            per_rep[r["report_id"]][f"topic_cov|{name}"] = round(len(set(ck) & set(cf)) / len(ck), 4)
            js = nb.js_similarity(ck, cf)
            per_rep[r["report_id"]][f"topic_js|{name}"] = round(js, 4) if js is not None else None
    return quality, per_rep, {"labels": labels_all, "methods": methods, "loc": loc}


# ── 비교 ───────────────────────────────────────────────────────────────
def spearman(a: list, b: list) -> tuple[float | None, int]:
    from scipy.stats import spearmanr
    xy = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(xy) < 5:
        return None, len(xy)
    r = spearmanr([x for x, _ in xy], [y for _, y in xy]).statistic
    return (None if np.isnan(r) else round(float(r), 3)), len(xy)


def plots(out: Path, name: str, pts, idx_g, info, reps, plot_reports: list[str], k: int):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import umap
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    q = info["quality"]
    kgn = [m for m in q if m.startswith("kgn") and q[m]["link_lift"] is not None]
    best = max(kgn, key=lambda m: q[m]["link_lift"]) if kgn else None
    show = [m for m in ("knn", best) if m]
    emb = {}
    for m in show:
        D = info["methods"][m][1]
        emb[m] = umap.UMAP(n_neighbors=k, metric="precomputed", min_dist=0.1, random_state=0).fit_transform(D)
    kinds = np.array([pts[g]["kind"] for g in idx_g])
    fig, axes = plt.subplots(1, len(show), figsize=(6.2 * len(show), 5.6))
    axes = np.atleast_1d(axes)
    for ax, m in zip(axes, show):
        Y, lab = emb[m], info["labels"][m]
        ax.scatter(Y[kinds == "K", 0], Y[kinds == "K", 1], c=lab[kinds == "K"], cmap="tab20", s=9, alpha=.8, label="본문 nugget")
        ax.scatter(Y[kinds == "F", 0], Y[kinds == "F", 1], c="k", marker="x", s=7, alpha=.35, label="요약 사실")
        ax.set_title(f"{m}  주제 {q[m]['n_clusters']}개 · link lift {q[m]['link_lift']}", fontsize=10)
        ax.set_xticks([]); ax.set_yticks([])
    axes[0].legend(loc="lower left", fontsize=8)
    fig.suptitle(f"{name}: 본문 nugget(색 = 주제)과 요약 사실(x)", fontsize=12)
    fig.tight_layout()
    fig.savefig(out / f"map_{name}.png", dpi=130)
    plt.close(fig)
    loc = info["loc"]
    for rid in plot_reports:
        r = next((x for x in reps if x["report_id"] == rid), None)
        if not r or not best:
            continue
        Y = emb[best]
        fig, ax = plt.subplots(figsize=(6.4, 5.6))
        ax.scatter(Y[:, 0], Y[:, 1], c="#dddddd", s=6)
        K = [loc[x] for x in r["K"] if x in loc]
        cov = np.array([pts[idx_g[i]]["covered"] for i in K])
        Kc, Ku = np.array(K)[cov], np.array(K)[~cov]
        ax.scatter(Y[Kc, 0], Y[Kc, 1], c="#1F5C99", s=36, label="본문 nugget: 요약에 있음")
        ax.scatter(Y[Ku, 0], Y[Ku, 1], facecolors="none", edgecolors="#C0392B", s=36, label="본문 nugget: 빠짐")
        F = [loc[x] for x in r["F"] if x in loc]
        ax.scatter(Y[F, 0], Y[F, 1], c="k", marker="x", s=22, label="요약 사실")
        ax.set_xticks([]); ax.set_yticks([])
        ax.legend(fontsize=8, loc="lower left")
        ax.set_title(f"{rid} ({best})", fontsize=10)
        fig.tight_layout()
        fig.savefig(out / f"map_report_{rid}.png", dpi=130)
        plt.close(fig)


def run_compare(cfg: dict, results: Path, out: Path, human: Path | None, ids: list[str] | None,
                labels: Path | None = None) -> dict:
    """labels: 사람이 확정한 유형(labels.csv 의 type 열). 주면 이 유형끼리 묶는다."""
    import csv
    from kbsum.modules.m2_eval.llm import ClaudeCLI
    out.mkdir(parents=True, exist_ok=True)
    lab = {r["report_id"]: r["type"] for r in csv.DictReader(labels.open(encoding="utf-8-sig"))} if labels else None
    pts, reps = load_points(results, ids, lab)
    log.info("보고서 %d건, 문장 %d개 (nugget %d, 요약 사실 %d)", len(reps), len(pts),
             sum(p["kind"] == "K" for p in pts), sum(p["kind"] == "F" for p in pts))
    llm = ClaudeCLI(model=cfg["model"], cache_dir=out / "cache", timeout_s=cfg["timeout_s"])
    raw = asyncio.run(_extract(pts, reps, llm, cfg["concurrency"], cfg.get("extractor", "inline")))
    (out / "triples_local.json").write_text(json.dumps(raw, ensure_ascii=False, indent=0), encoding="utf-8")
    T = [tr.to_set(raw.get(f"{p['rid']}/{p['id']}", [])) for p in pts]
    texts = [p["text"] for p in pts]
    Z_by = {e: embed(texts, e, out / "emb") for e in cfg["encoders"]}

    per_rep = sentence_scores(pts, reps, Z_by, cfg["tau"], T)
    groups = defaultdict(list)
    for r in reps:
        groups[r["type"]] += r["K"] + r["F"]
    quality: dict[str, dict] = {}
    for enc, Z in Z_by.items():
        e = enc.split("/")[-1]
        for g, idx_g in groups.items():
            rg = [r for r in reps if r["type"] == g]
            q, pr, info = evaluate_group(pts, rg, idx_g, Z, T, cfg)
            quality[f"{g}|{e}"] = q
            for rid, d in pr.items():
                per_rep[rid].update({f"{k2}|{e}": v for k2, v in d.items()})
            if cfg["plots"] and enc == cfg["encoders"][0]:
                info["quality"] = q
                plots(out, f"{g}_{e}", pts, idx_g, info, rg, [x for x in cfg["plot_reports"] if x in {r['report_id'] for r in rg}],
                      min(cfg["k"], len(idx_g) - 1))

    hum = json.loads(human.read_text(encoding="utf-8")) if human and human.exists() else {}
    rids = list(per_rep)
    metrics = sorted({m for d in per_rep.values() for m in d})
    agree = {}
    for m in metrics:
        v = [per_rep[r].get(m) for r in rids]
        rj, n = spearman(v, [per_rep[r]["nugget_v_strict"] for r in rids])
        row = {"mean": round(float(np.mean([x for x in v if x is not None])), 4) if any(x is not None for x in v) else None,
               "spearman_vs_nugget_v_strict": rj, "n": n}
        if hum:
            rh, nh = spearman(v, [hum.get(r) for r in rids])
            row.update({"spearman_vs_human": rh, "n_human": nh})
        agree[m] = row
    n_tr = [len(t) for t in T]
    summary = {"n_reports": len(reps), "n_points": len(pts), "triples_per_sentence": round(float(np.mean(n_tr)), 2),
               "sentences_without_triples": int(sum(x == 0 for x in n_tr)),
               "config": {k: cfg[k] for k in ("encoders", "k", "alphas", "measures", "tau", "resolution", "model", "extractor")},
               "prompt_version": tr.OFFICIAL_VERSION if cfg.get("extractor") == "official" else tr.PROMPT_VERSION, "cluster_quality": quality, "method_agreement": agree}
    (out / "compare.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    with (out / "per_report.csv").open("w", encoding="utf-8-sig") as f:
        f.write("report_id,type," + ",".join(metrics) + "\n")
        tmap = {r["report_id"]: r["type"] for r in reps}
        for r in rids:
            f.write(f"{r},{tmap[r]}," + ",".join("" if per_rep[r].get(m) is None else str(per_rep[r][m]) for m in metrics) + "\n")
    write_md(out, summary)
    return summary


def write_md(out: Path, s: dict) -> None:
    L = [f"# 요약 포함량 측정 방법 비교 (보고서 {s['n_reports']}건, 문장 {s['n_points']}개)", "",
         f"트리플: 문장당 평균 {s['triples_per_sentence']}개, 트리플 없는 문장 {s['sentences_without_triples']}개", "",
         "## 주제 클러스터 품질 (유형 | 인코더)", "",
         "| 그룹 | 방법 | 주제 수 | kNN 이웃 유지 | 판정 짝 같은 주제 | 우연 | lift |", "|---|---|---|---|---|---|---|"]
    for g, q in s["cluster_quality"].items():
        for m, v in sorted(q.items(), key=lambda x: -(x[1]["link_lift"] or 0)):
            L.append(f"| {g} | {m} | {v['n_clusters']} | {v['retention']} | {v['link_agree']} | {v['chance']} | {v['link_lift']} |")
    L += ["", "## 보고서별 점수: 평균과 순위 일치", "", "| 방법 | 평균 | ρ vs nugget V_strict | ρ vs 사람 |", "|---|---|---|---|"]
    for m, v in s["method_agreement"].items():
        L.append(f"| {m} | {v['mean']} | {v['spearman_vs_nugget_v_strict']} | {v.get('spearman_vs_human', '')} |")
    (out / "compare.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def topic_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("results", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    cfg = {"extractor": d.get("extractor", "inline"), "model": d.get("model", "sonnet"), "concurrency": int(d.get("concurrency", 6)),
           "timeout_s": int(d.get("timeout_s", 600)),
           "encoders": list(d.get("encoders", ["jhgan/ko-sroberta-multitask"])),
           "k": int(d.get("k", 15)), "alphas": [float(x) for x in d.get("alphas", [0.1, 0.3, 0.5, 0.7, 1.0])],
           "measures": list(d.get("measures", ["overlap", "jaccard", "idf_cosine", "adamic_adar"])),
           "tau": [float(x) for x in d.get("tau", [0.6, 0.7, 0.8])], "resolution": float(d.get("resolution", 1.0)),
           "plots": bool(d.get("plots", True)), "plot_reports": [str(x) for x in d.get("plot_reports", [])]}
    ids = d.get("ids")
    run_compare(cfg, rp(d["results"]), rp(d["out"]), rp(d["human"]) if d.get("human") else None,
                None if ids in (None, "all") else [str(x) for x in ids], rp(d["labels"]) if d.get("labels") else None)
    return 0
