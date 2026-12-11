"""의미 클러스터 기반 요약/본문 구분 (실험).

보고서 전체 문장을 임베딩 → 이웃 그래프(kNN / SNN) → Louvain 클러스터로 묶고,
쪽마다 '요약다움' 특징을 계산한 뒤 규칙(가중합 − 기준값이 최대인 앞쪽 연속 구간)으로 요약 구간을 고른다.

  reappear  쪽 문장 중, 같은 클러스터 문장이 뒤쪽 다른 쪽에도 있는 비율 (요약은 본문에서 다시 풀린다)
  breadth   쪽 문장이 걸친 클러스터 수 / 문장 수 (요약은 여러 주제를 한 번씩 건드린다)
  numrep    쪽의 수치 중 뒤쪽에 다시 나오는 비율
  early     앞쪽일수록 1

가중치와 기준값은 개발용 보고서(분리 규칙 v0.3을 만들 때 본 검수분)에서만 고르고,
그 뒤에 검수한 보고서(test)에서 정답률을 잰다. 규칙 v0.3·위치 기준선과 같은 보고서로 비교한다.
"""
from __future__ import annotations

import itertools
import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from kbsum.core.config_file import ConfigError
from kbsum.modules.m2_eval.topic.compare import embed
from kbsum.modules.m2_eval.topic.neighbors import communities, cosine_distance, snn_neighbors, topk

log = logging.getLogger(__name__)

FEATS = ["reappear", "breadth", "numrep", "early"]
MAX_START, MAX_LEN = 5, 6
_SENT = re.compile(r"(?<=[다음함임됨요])\.\s+|(?<=[.?!])\s+(?=[가-힣A-Z□■○●▶◦•\-])|\s*[□■○●▶◦•]\s*")
_NUM = re.compile(r"\d+(?:\.\d+)?%?")


def page_sentences(pdf: Path) -> list[list[str]]:
    import pymupdf
    with pymupdf.open(pdf) as d:
        raw = [[ln.strip() for ln in pg.get_text().splitlines() if ln.strip()] for pg in d]
    cnt = Counter(ln for pg in raw for ln in set(pg))
    rep = {ln for ln, c in cnt.items() if len(raw) >= 4 and c >= max(3, 0.4 * len(raw))}   # 머리말·꼬리말
    out = []
    for pg in raw:
        text = " ".join(ln for ln in pg if ln not in rep)
        sents = [s.strip() for s in _SENT.split(text) if s and len(s.strip()) >= 12 and re.search(r"[가-힣]", s)]
        out.append(sents)
    return out


def page_features(pages: list[list[str]], lab: np.ndarray) -> np.ndarray:
    n = len(pages)
    pid = np.concatenate([[p] * len(s) for p, s in enumerate(pages)]).astype(int) if lab.size else np.array([], int)
    nums = [set(_NUM.findall(" ".join(s))) - {str(i) for i in range(32)} for s in pages]
    F = np.zeros((n, len(FEATS)))
    for p in range(n):
        idx = np.where(pid == p)[0]
        if not idx.size:
            continue
        later = set(lab[pid > p])
        F[p, 0] = np.mean([lab[i] in later for i in idx])
        F[p, 1] = len(set(lab[idx])) / len(idx)
        if nums[p]:
            rest = set().union(*nums[p + 1:]) if p + 1 < n else set()
            F[p, 2] = len(nums[p] & rest) / len(nums[p])
        F[p, 3] = 1 - p / max(1, n - 1)
    return F


def choose_block(score: np.ndarray, ok: np.ndarray, tau: float) -> tuple[int, int] | None:
    """앞쪽(시작 ≤ MAX_START) 연속 구간 중 Σ(score − τ)가 최대인 [s, e] (0부터). 모두 음수면 None."""
    best, arg = 0.0, None
    for s in range(min(MAX_START, len(score))):
        if not ok[s]:
            continue
        acc = 0.0
        for e in range(s, min(s + MAX_LEN, len(score))):
            if not ok[e]:
                break
            acc += score[e] - tau
            if acc > best:
                best, arg = acc, (s, e)
    return arg


def page_metrics(gold: dict, pred: tuple[int, int] | None, n: int) -> dict[str, Any]:
    """정답 요약·본문 쪽(1부터)만 놓고 쪽 단위 요약/본문 판정 정확도, 요약 구간 완전 일치."""
    gs, ge, bs, be = gold["summary_start"], gold["summary_end"], gold["body_start"], gold["body_end"] or n
    content = [p for p in range(1, n + 1) if gs <= p <= ge or (bs or 10**9) <= p <= be]
    ps = set(range(pred[0] + 1, pred[1] + 2)) if pred else set()
    gsum = set(range(gs, ge + 1))
    tp = len(ps & gsum)
    return {"exact": bool(pred) and (pred[0] + 1, pred[1] + 1) == (gs, ge),
            "page_acc": float(np.mean([(p in ps) == (p in gsum) for p in content])) if content else None,
            "tp": tp, "fp": len(ps - gsum), "fn": len(gsum - ps)}


def summarize(rows: list[dict]) -> dict[str, Any]:
    if not rows:
        return {}
    tp, fp, fn = (sum(r[k] for r in rows) for k in ("tp", "fp", "fn"))
    pr, rc = tp / max(1, tp + fp), tp / max(1, tp + fn)
    acc = [r["page_acc"] for r in rows if r["page_acc"] is not None]
    return {"n": len(rows), "exact": round(float(np.mean([r["exact"] for r in rows])), 3),
            "page_acc": round(float(np.mean(acc)), 3), "sum_P": round(pr, 3), "sum_R": round(rc, 3),
            "sum_F1": round(2 * pr * rc / max(1e-9, pr + rc), 3)}


def run(cfg: dict, base: Path) -> int:
    rp = lambda x: (base / x).resolve()
    recs = {r["report_id"]: r for r in json.loads(rp(cfg["dataset"]).read_text(encoding="utf-8"))}
    ann = rp(cfg["annotations"])
    bnd = json.loads((ann / "boundary.json").read_text(encoding="utf-8"))
    frm = json.loads((ann / "forms.json").read_text(encoding="utf-8")) if (ann / "forms.json").exists() else {}
    typ = json.loads((ann / "types.json").read_text(encoding="utf-8")) if (ann / "types.json").exists() else {}
    dev = set(json.loads((ann / "rule_dev_ids.json").read_text(encoding="utf-8"))["ids"])
    out = rp(cfg["out"]); out.mkdir(parents=True, exist_ok=True)
    cache = out / "cache"
    k, encs = int(cfg.get("k", 10)), cfg.get("encoders", ["jhgan/ko-sroberta-multitask"])

    gold = {rid: b for rid, b in bnd.items() if rid in recs and b.get("status") in ("확인", "수정")
            and frm.get(rid, {}).get("has_summary", b.get("has_summary")) and b.get("has_summary") and b.get("summary_start")}
    ids = sorted(gold)
    log.info("정답 %d건 (개발 %d / test %d)", len(ids), sum(i in dev for i in ids), sum(i not in dev for i in ids))

    # 쪽별 특징: 방법(인코더 × 이웃) 마다
    feats: dict[str, dict[str, tuple[np.ndarray, np.ndarray]]] = {}
    for rid in ids:
        pages = page_sentences(rp(cfg["pdf_root"]) / recs[rid]["pdf_path"])
        sents = [s for pg in pages for s in pg]
        ok = np.array([len(s) >= 2 for s in pages])
        for enc in encs:
            Z = embed(sents, enc, cache) if len(sents) > k + 1 else None
            for nb in ("knn", "snn"):
                m = f"{enc.split('/')[-1]}·{nb}"
                if Z is None:
                    lab = np.arange(len(sents))
                else:
                    D = cosine_distance(Z)
                    idx = topk(D, k) if nb == "knn" else snn_neighbors(D, k, pool=min(50, len(sents) - 1))
                    lab = communities(idx)
                feats.setdefault(m, {})[rid] = (page_features(pages, lab), ok)
        # 클러스터 없이 쪽 위치만 쓰는 기준선 (같은 선택 규칙, early 특징만)
        feats.setdefault("위치만", {})[rid] = (page_features(pages, np.arange(len(sents))) * [0, 0, 0, 1], ok)

    grid_w = [w for w in itertools.product([0, 0.5, 1], repeat=len(FEATS)) if any(w)]
    taus = np.round(np.arange(0.2, 1.81, 0.05), 2)
    results: dict[str, Any] = {}
    per_rep: list[dict] = []
    grid_c = [w for w in grid_w if w[2] == 0 and w[3] == 0]          # 클러스터 특징(재등장·폭)만
    variants = [(m, fr, [(0, 0, 0, 1)]) if m == "위치만" else (m, fr, grid_w) for m, fr in feats.items()]
    variants += [(f"{m}·클러스터 특징만", fr, grid_c) for m, fr in feats.items() if m != "위치만"]
    for m, fr, grid in variants:
        best = None
        for w in grid:
            S = {rid: fr[rid][0] @ np.array(w) for rid in ids}
            for tau in taus:
                rows = [page_metrics(gold[rid], choose_block(S[rid], fr[rid][1], tau), len(S[rid])) for rid in ids if rid in dev]
                sc = summarize(rows)
                key = (sc["exact"], sc["page_acc"])
                if best is None or key > best[0]:
                    best = (key, w, float(tau))
        _, w, tau = best
        split_rows: dict[str, list] = {"dev": [], "test": []}
        for rid in ids:
            sc = fr[rid][0] @ np.array(w)
            pred = choose_block(sc, fr[rid][1], tau)
            r = page_metrics(gold[rid], pred, len(sc))
            split_rows["dev" if rid in dev else "test"].append(r)
            per_rep.append({"report_id": rid, "method": m, "split": "dev" if rid in dev else "test",
                            "type": typ.get(rid, {}).get("type", ""), "gold": f"{gold[rid]['summary_start']}-{gold[rid]['summary_end']}",
                            "pred": f"{pred[0] + 1}-{pred[1] + 1}" if pred else "없음", "exact": r["exact"]})
        results[m] = {"weights": dict(zip(FEATS, w)), "tau": tau,
                      **{s: summarize(v) for s, v in split_rows.items()},
                      **{f"test·{t}": summarize([r for rid, r in zip([i for i in ids if i not in dev], split_rows["test"])
                                                 if typ.get(rid, {}).get("type") == t]) for t in ("정기 시황", "이슈")}}

    # 규칙 v0.3 (dataset의 auto_boundary)
    rule: dict[str, list] = {"dev": [], "test": [], "정기 시황": [], "이슈": []}
    for rid in ids:
        a = recs[rid].get("auto_boundary") or {}
        pred = (a["summary_start"] - 1, a["summary_end"] - 1) if a.get("has_summary") and a.get("summary_start") else None
        r = page_metrics(gold[rid], pred, recs[rid].get("n_pages") or 0)
        s = "dev" if rid in dev else "test"
        rule[s].append(r)
        if s == "test" and typ.get(rid, {}).get("type") in rule:
            rule[typ[rid]["type"]].append(r)
        per_rep.append({"report_id": rid, "method": "규칙 v0.3", "split": s, "type": typ.get(rid, {}).get("type", ""),
                        "gold": f"{gold[rid]['summary_start']}-{gold[rid]['summary_end']}",
                        "pred": f"{pred[0] + 1}-{pred[1] + 1}" if pred else "없음", "exact": r["exact"]})
    results["규칙 v0.3"] = {"dev": summarize(rule["dev"]), "test": summarize(rule["test"]),
                          "test·정기 시황": summarize(rule["정기 시황"]), "test·이슈": summarize(rule["이슈"])}

    (out / "semantic_split.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    import csv
    with (out / "per_report.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w_ = csv.DictWriter(f, fieldnames=list(per_rep[0]))
        w_.writeheader(); w_.writerows(per_rep)
    lines = ["| 방법 | test 완전일치 | test 쪽 정확도 | test 요약 F1 | 정기 시황 완전일치 | 이슈 완전일치 | dev 완전일치 |", "|---|---|---|---|---|---|---|"]
    for m, r in results.items():
        g = lambda s, x: r.get(s, {}).get(x, "")
        lines.append(f"| {m} | {g('test','exact')} | {g('test','page_acc')} | {g('test','sum_F1')} | {g('test·정기 시황','exact')} | {g('test·이슈','exact')} | {g('dev','exact')} |")
    (out / "semantic_split.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def semantic_from_config(path: Path) -> int:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for key in ("dataset", "pdf_root", "annotations", "out"):
        if key not in cfg:
            raise ConfigError(f"{path}: '{key}' 필요")
    return run(cfg, path.parent)
