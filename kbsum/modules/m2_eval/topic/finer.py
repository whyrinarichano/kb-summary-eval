"""주제 묶음 방법을 더 잘게 비교한다 (LLM 호출 없음, topic-compare 가 만든 트리플·임베딩을 그대로 씀).

  python -m kbsum.modules.m2_eval.topic.finer --config module2_evaluation/configs/run_topic_official.yaml --subtypes module2_evaluation/results/type_analysis/subtypes.csv

1. 묶는 단위 3가지: 유형 전체(기존) / 세부 유형 / 보고서 1건
2. 방법: kNN, SNN, KG-Neighbor(유사도 4종 × α 5개), 투표(세 방법의 이웃 표를 합침)
3. 선택: 보고서를 개발·시험으로 반씩 나눠 개발에서 고른 설정을 시험에서만 평가한다(설정을 고른 문서로 점수를 내지 않는다)
4. 보고서 1건 단위의 주제 구역과 구역별 요약 포함 여부 → per_report_topics.json (KB 문장 포함, 저장소 제외)
지표: 같은 내용으로 판정된 (본문 핵심 사실, 요약 사실) 쌍이 같은 구역에 든 비율(agree) ÷ 우연(chance = Σp²).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from kbsum.modules.m2_eval.topic import compare as cp
from kbsum.modules.m2_eval.topic import neighbors as nb
from kbsum.modules.m2_eval.topic import triples as tr

FIXED = "kgn_overlap_a0.7"


def vote_neighbors(lists: list[np.ndarray], D: np.ndarray, k: int) -> np.ndarray:
    """세 방법의 이웃 목록을 합쳐, 표를 많이 받은 순(같으면 임베딩 거리 순)으로 k개."""
    out = []
    for i in range(len(D)):
        c = Counter(int(j) for L in lists for j in L[i])
        out.append(sorted(c, key=lambda j: (-c[j], D[i, j]))[:k] + [0] * max(0, k - len(c)))
    return np.array(out)


def group_eval(idx_g, reps_g, Z, T, cfg):
    """한 묶음에서 방법별 구역 라벨과, 보고서별 (쌍 수, 일치 수), 방법별 우연 확률."""
    loc = {g: i for i, g in enumerate(idx_g)}
    n = len(idx_g)
    if n < 6:
        return None
    k = min(cfg["k"], n - 1)
    D = nb.cosine_distance(Z[idx_g])
    Tsub = [T[g] for g in idx_g]
    meth = {m: v[0] for m, v in cp.topic_methods(D, Tsub, k, cfg["alphas"], cfg["measures"], Z[idx_g]).items()}
    meth["vote"] = vote_neighbors([meth["knn"], meth["snn"], meth[FIXED]], D, k)
    out = {}
    for m, idx in meth.items():
        lab = nb.communities(idx, resolution=cfg["resolution"])
        p = np.bincount(lab) / n
        per = {}
        for r in reps_g:
            links = [(loc[a], loc[b]) for a, b in r["links"] if a in loc and b in loc]
            per[r["report_id"]] = (len(links), int(sum(lab[a] == lab[b] for a, b in links)))
        out[m] = {"lab": lab, "chance": float((p ** 2).sum()), "n_clusters": int(lab.max() + 1), "per": per}
    return out, loc


def lift(groups_res, rids: set[str], method_of) -> dict:
    """여러 묶음의 결과를 합친다. method_of(묶음 이름) → 그 묶음에서 쓸 방법."""
    L = A = C = 0.0
    for g, res in groups_res.items():
        r = res[method_of(g)]
        l = sum(v[0] for rid, v in r["per"].items() if rid in rids)
        a = sum(v[1] for rid, v in r["per"].items() if rid in rids)
        L, A, C = L + l, A + a, C + l * r["chance"]
    if not L:
        return {"links": 0, "agree": None, "lift": None}
    return {"links": int(L), "agree": round(A / L, 4), "chance": round(C / L, 4), "lift": round((A / L) / (C / L), 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--subtypes", required=True)
    a = ap.parse_args()
    path = Path(a.config).resolve()
    d = cp.load_yaml(path)
    rp = lambda x: Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    out = rp(d["out"])
    cfg = {"k": int(d.get("k", 15)), "alphas": [float(x) for x in d["alphas"]], "measures": list(d["measures"]), "resolution": float(d.get("resolution", 1.0))}
    lab = {r["report_id"]: r["type"] for r in csv.DictReader(rp(d["labels"]).open(encoding="utf-8-sig"))}
    sub = {r["report_id"]: r["subtype"] for r in csv.DictReader(Path(a.subtypes).open(encoding="utf-8-sig"))}
    pts, reps = cp.load_points(rp(d["results"]), None, lab)
    raw = json.loads((out / "triples_local.json").read_text(encoding="utf-8"))
    T = [tr.to_set(raw.get(f"{p['rid']}/{p['id']}", [])) for p in pts]
    dev = {r["report_id"] for r in reps if int(hashlib.md5(r["report_id"].encode()).hexdigest(), 16) % 2 == 0}
    test = {r["report_id"] for r in reps} - dev
    schemes = {"유형 전체(기존)": lambda r: r["type"], "세부 유형": lambda r: sub.get(r["report_id"], "기타"), "보고서 1건": lambda r: r["report_id"]}
    res_all, summary, topics = {}, {}, {}
    for enc in d["encoders"]:
        Z = cp.embed([p["text"] for p in pts], enc, out / "emb")
        e = enc.split("/")[-1]
        for sname, key in schemes.items():
            by = defaultdict(list)
            for r in reps:
                by[key(r)].append(r)
            gres, locs = {}, {}
            for g, rg in by.items():
                got = group_eval([i for r in rg for i in r["K"] + r["F"]], rg, Z, T, cfg)
                if got:
                    gres[g], locs[g] = got
            kgn = [m for m in next(iter(gres.values())) if m.startswith("kgn_")]
            cands = ["knn", "snn", "vote"]
            report_groups = defaultdict(list)                       # 표에 보여 줄 묶음: 유형 또는 세부 유형
            for g, rg in by.items():
                if g in gres:
                    report_groups[rg[0]["type"] if sname != "세부 유형" else g].append(g)
            for label, gs in report_groups.items():
                part = {g: gres[g] for g in gs}
                rid_all = {r["report_id"] for g in gs for r in by[g]}
                # 개발에서 고른다. 보고서 1건 단위는 묶음마다 고르면 문서를 보고 고르는 것이 되므로 묶음 전체에 한 설정을 고른다.
                best_kgn = max(kgn, key=lambda m: lift(part, dev & rid_all, lambda g: m)["lift"] or 0)
                pick = max(cands + [best_kgn], key=lambda m: lift(part, dev & rid_all, lambda g: m)["lift"] or 0)
                row = {"n_reports": len(rid_all), "n_test": len(test & rid_all), "n_clusters": round(float(np.mean([part[g]["knn"]["n_clusters"] for g in gs])), 1),
                       "kgn_best_dev": best_kgn, "selected": pick}
                for m, nm in [("knn", "knn"), ("snn", "snn"), (FIXED, "kgn_fixed"), (best_kgn, "kgn_dev"), ("vote", "vote"), (pick, "select")]:
                    row[nm] = lift(part, test & rid_all, lambda g: m)
                    row[nm + "_all"] = lift(part, rid_all, lambda g: m)["lift"]
                summary[f"{e}|{sname}|{label}"] = row
            res_all[f"{e}|{sname}"] = (gres, locs, by)
        # 보고서 1건 단위의 주제 구역 (강한 인코더에서 한 번만)
        if enc == d["encoders"][-1]:
            gres, locs, by = res_all[f"{e}|보고서 1건"]
            for rid, res in gres.items():
                r = by[rid][0]
                labz, loc = res[FIXED]["lab"], locs[rid]
                zones = []
                for z in range(int(labz.max()) + 1):
                    K = [i for i in r["K"] if labz[loc[i]] == z]
                    F = [i for i in r["F"] if labz[loc[i]] == z]
                    if not K and not F:
                        continue
                    c = Counter(t for i in K + F for t in T[i] if t[1] != "유형")
                    name = " / ".join(f"{s} {o}" if p in ("추세", "전망") else f"{s} {p} {o}" for (s, p, o), _ in c.most_common(2)) or "(트리플 없음)"
                    zones.append({"name": name.replace("_", " "), "n_body_facts": len(K), "n_covered": sum(pts[i]["covered"] for i in K),
                                  "n_high": sum(pts[i]["imp"] == "상" for i in K), "n_high_covered": sum(pts[i]["imp"] == "상" and pts[i]["covered"] for i in K),
                                  "n_summary_facts": len(F), "mean_pos": round(float(np.mean([pts[i]["pos"] or 0 for i in K])), 2) if K else None,
                                  "body_facts": [pts[i]["text"] for i in K][:6]})
                zones.sort(key=lambda z: -z["n_body_facts"])
                topics[rid] = {"type": r["type"], "subtype": sub.get(rid, ""), "zones": zones}
    (out / "per_report_topics.json").write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")

    # 보고서별 주제 구역 집계
    agg = defaultdict(lambda: Counter())
    for rid, t in topics.items():
        zs = [z for z in t["zones"] if z["n_body_facts"] >= 2]
        for key in (t["type"], t["subtype"]):
            agg[key]["reports"] += 1
            agg[key]["zones"] += len(zs)
            agg[key]["zones_absent"] += sum(z["n_summary_facts"] == 0 and z["n_covered"] == 0 for z in zs)
            agg[key]["zones_full"] += sum(z["n_covered"] / z["n_body_facts"] >= 0.5 for z in zs)
    (out / "finer.json").write_text(json.dumps({"summary": summary, "per_report_zone_stats": {k: dict(v) for k, v in agg.items()},
                                                "n_dev": len(dev), "n_test": len(test)}, ensure_ascii=False, indent=1), encoding="utf-8")
    f = lambda x: "-" if x is None or x.get("lift") is None else f"{x['lift']:.2f}"
    L = ["# 주제 묶음 방법 세부 비교 (검수 확정 135건, 호출 없음)", "",
         f"- 값은 우연 대비 배수(lift). 설정은 개발 {len(dev)}건에서 고르고 시험 {len(test)}건에서만 점수를 냄.",
         "- 묶는 단위가 작을수록 구역 수가 적어 우연 확률이 커지고 배수의 상한이 낮아진다. 배수는 같은 단위 안에서 방법끼리만 비교한다.",
         f"- KG-Neighbor(고정)은 {FIXED}. 투표는 kNN, SNN, KG-Neighbor(고정)의 이웃 표를 합친 것. 선택은 개발에서 가장 높은 방법.", ""]
    for enc in d["encoders"]:
        e = enc.split("/")[-1]
        for sname in schemes:
            L += [f"## {e} · 묶는 단위: {sname}", "", "| 묶음 | 보고서(시험) | 평균 구역 수 | kNN | SNN | KG-Neighbor(고정) | KG-Neighbor(개발 선택) | 투표 | 선택 결과 | 선택된 방법 |", "|---|---|---|---|---|---|---|---|---|---|"]
            for key, row in sorted(summary.items()):
                if key.startswith(f"{e}|{sname}|"):
                    L.append(f"| {key.split('|')[2]} | {row['n_reports']} ({row['n_test']}) | {row['n_clusters']} | {f(row['knn'])} | {f(row['snn'])} | {f(row['kgn_fixed'])} | {f(row['kgn_dev'])} | {f(row['vote'])} | {f(row['select'])} | {row['selected']} |")
            L.append("")
    L += ["## 보고서 1건 단위의 주제 구역 (본문 핵심 사실 2개 이상인 구역)", "", "| 묶음 | 보고서 | 보고서당 구역 수 | 요약에 전혀 없는 구역 비율 | 절반 이상 담긴 구역 비율 |", "|---|---|---|---|---|"]
    for k, v in sorted(agg.items()):
        if v["reports"] >= 3:
            L.append(f"| {k} | {v['reports']} | {v['zones'] / v['reports']:.1f} | {v['zones_absent'] / v['zones']:.0%} | {v['zones_full'] / v['zones']:.0%} |")
    (out / "finer.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
