"""보고서별 주제 목록과 그룹(세부 유형, 작성자)별 프로파일 (LLM 호출 없음).

  python -m kbsum.modules.m2_eval.topic.report_topics --config module2_evaluation/configs/run_topic_official.yaml \
      --subtypes module2_evaluation/results/type_analysis/subtypes.csv --finer module2_evaluation/results/reviewed/topic_official/finer.json \
      --results-all module2_evaluation/results/layout/results.jsonl --skew module2_evaluation/results/skew_map/per_report.json

1. 세부 유형 안에서 주제 구역을 만들고(개발에서 고른 방법), 구역 이름을 붙인 뒤, 보고서마다 '이 보고서에 있는 주제'와 요약 포함 여부를 낸다.
   같은 세부 유형의 보고서는 같은 구역 이름을 공유하므로 보고서끼리, 작성자끼리 비교할 수 있다.
2. 작성자별 프로파일: 본문 위치 10칸의 요약 비중(임베딩), 핵심 사실 종류별(현황·원인·전망·시사점) 포함 비율 (313건)
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from kbsum.modules.m2_eval.topic import compare as cp
from kbsum.modules.m2_eval.topic import neighbors as nb
from kbsum.modules.m2_eval.topic import triples as tr


def zone_name(c: Counter) -> str:
    return " / ".join((f"{s} {o}" if p in ("추세", "전망") else f"{s} {p} {o}").replace("_", " ") for (s, p, o), _ in c.most_common(2)) or "(트리플 없음)"


def main() -> None:
    ap = argparse.ArgumentParser()
    for x in ("config", "subtypes", "finer", "results-all", "skew"):
        ap.add_argument(f"--{x}", required=True)
    a = ap.parse_args()
    path = Path(a.config).resolve()
    d = cp.load_yaml(path)
    rp = lambda x: Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    out = rp(d["out"])
    lab = {r["report_id"]: r["type"] for r in csv.DictReader(rp(d["labels"]).open(encoding="utf-8-sig"))}
    subrows = {r["report_id"]: r for r in csv.DictReader(Path(a.subtypes).open(encoding="utf-8-sig"))}
    pts, reps = cp.load_points(rp(d["results"]), None, lab)
    raw = json.loads((out / "triples_local.json").read_text(encoding="utf-8"))
    T = [tr.to_set(raw.get(f"{p['rid']}/{p['id']}", [])) for p in pts]
    enc = d["encoders"][-1]
    e = enc.split("/")[-1]
    Z = cp.embed([p["text"] for p in pts], enc, out / "emb")
    sel = {k.split("|")[2]: v["selected"] for k, v in json.loads(Path(a.finer).read_text(encoding="utf-8"))["summary"].items() if k.startswith(f"{e}|세부 유형|")}
    by = defaultdict(list)
    for r in reps:
        by[subrows.get(r["report_id"], {}).get("subtype", "기타")].append(r)
    per_report, zone_tab = {}, {}
    for g, rg in by.items():
        if len(rg) < 5:
            continue
        idx_g = [i for r in rg for i in r["K"] + r["F"]]
        loc = {x: i for i, x in enumerate(idx_g)}
        k = min(int(d["k"]), len(idx_g) - 1)
        D = nb.cosine_distance(Z[idx_g])
        m = sel.get(g, "snn")
        if m == "snn":
            idx = nb.snn_neighbors(D, k)
        elif m == "knn":
            idx = nb.topk(D, k)
        else:
            _, meas, al = m.rsplit("_", 2)[0].split("_", 1)[0], "_".join(m.split("_")[1:-1]), float(m.split("_a")[-1])
            idx = nb.topk(nb.kgn_distance(Z[idx_g], nb.kg_similarity([T[x] for x in idx_g], meas), al), k)
        labz = nb.communities(idx, resolution=float(d.get("resolution", 1.0)))
        names = {}
        for z in range(int(labz.max()) + 1):
            names[z] = zone_name(Counter(t for x in idx_g if labz[loc[x]] == z for t in T[x] if t[1] != "유형"))
        rows = []
        for z, nm in names.items():
            K = [x for x in idx_g if labz[loc[x]] == z and pts[x]["kind"] == "K"]
            if len(K) < 8:
                continue
            docs = {pts[x]["rid"] for x in K}
            hi = [x for x in K if pts[x]["imp"] == "상"]
            rows.append({"zone": nm, "n_facts": len(K), "n_docs": len(docs), "covered": round(float(np.mean([pts[x]["covered"] for x in K])), 3),
                         "high": len(hi), "high_covered": sum(pts[x]["covered"] for x in hi),
                         "mean_pos": round(float(np.mean([pts[x]["pos"] or 0 for x in K])), 2)})
        zone_tab[g] = {"method": m, "n_reports": len(rg), "zones": sorted(rows, key=lambda r: r["covered"])}
        for r in rg:
            zs = defaultdict(lambda: {"n": 0, "cov": 0, "sum": 0})
            for x in r["K"]:
                zz = zs[names[labz[loc[x]]]]
                zz["n"] += 1
                zz["cov"] += pts[x]["covered"]
            for x in r["F"]:
                zs[names[labz[loc[x]]]]["sum"] += 1
            per_report[r["report_id"]] = {"subtype": g, "author": subrows[r["report_id"]].get("author", ""),
                                          "topics": sorted(({"zone": nm, "n_body_facts": v["n"], "n_covered": v["cov"], "n_summary_facts": v["sum"]}
                                                            for nm, v in zs.items()), key=lambda t: -t["n_body_facts"])}
    (out / "per_report_topics_shared.json").write_text(json.dumps(per_report, ensure_ascii=False, indent=1), encoding="utf-8")

    # ── 작성자 프로파일 (313건) ──
    skew = json.loads(Path(a.skew).read_text(encoding="utf-8"))
    skew = {r["report_id"]: r for r in (skew if isinstance(skew, list) else skew.values())}
    kinds = ["현황", "원인", "전망", "시사점"]
    prof = defaultdict(lambda: {"n": 0, "hist": [], "kind": {k: [0, 0] for k in kinds}})
    for line in Path(a.results_all).open(encoding="utf-8"):
        r = json.loads(line)
        s = subrows.get(r["report_id"])
        if not s:
            continue
        keys = [("세부 유형", s["subtype"])]
        if not s["subtype"].startswith("A"):
            keys.append(("작성자", s["author"]))
        cv = {c["id"]: c["covered"] for c in r["cover"]}
        for key in keys:
            p = prof[key]
            p["n"] += 1
            if r["report_id"] in skew:
                h = skew[r["report_id"]]["pos_hist"]
                p["hist"].append(json.loads(h) if isinstance(h, str) else h)
            for kf in r["keyfacts"]:
                if kf["type"] in p["kind"] and kf["id"] in cv:
                    p["kind"][kf["type"]][0] += 1
                    p["kind"][kf["type"]][1] += bool(cv[kf["id"]])
    L = ["# 보고서별 주제와 그룹 프로파일 (호출 없음)", "",
         "## 1. 세부 유형별 주제 구역과 요약 포함 비율 (검수 확정 135건, 본문 핵심 사실 8개 이상인 구역)", ""]
    for g, t in sorted(zone_tab.items()):
        L += [f"### {g} (보고서 {t['n_reports']}건, 방법 {t['method']})", "", "| 요약에 담긴 비율 | 본문 핵심 사실 | 보고서 수 | 중요도 상 중 담긴 것 | 본문 위치 | 주제 구역 |", "|---|---|---|---|---|---|"]
        L += [f"| {z['covered']:.0%} | {z['n_facts']} | {z['n_docs']} | {z['high_covered']} / {z['high']} | {z['mean_pos']:.2f} | {z['zone']} |" for z in t["zones"]] + [""]
    L += ["## 2. 그룹별 프로파일 (313건): 요약 비중이 놓인 본문 위치 10칸(%)과 핵심 사실 종류별 포함 비율", "",
          "| 구분 | 그룹 | 건수 | " + " | ".join(str(i) for i in range(1, 11)) + " | 현황 | 원인 | 전망 | 시사점 |", "|---|---|---|" + "---|" * 14]
    prof_out = {}
    for (kind, name), p in sorted(prof.items(), key=lambda kv: (kv[0][0], -kv[1]["n"])):
        if p["n"] < 5 or not p["hist"]:
            continue
        h = np.mean(np.array(p["hist"]), axis=0) * 100
        kv = [f"{b / a_:.0%}" if a_ >= 10 else "-" for a_, b in (p["kind"][k] for k in kinds)]
        L.append(f"| {kind} | {name} | {p['n']} | " + " | ".join(f"{x:.0f}" for x in h) + " | " + " | ".join(kv) + " |")
        prof_out[f"{kind}|{name}"] = {"n": p["n"], "pos_hist": [round(float(x), 4) for x in h / 100], "kind_cov": {k: (round(p["kind"][k][1] / p["kind"][k][0], 3) if p["kind"][k][0] else None) for k in kinds}}
    # 작성자 사이의 위치 분포 차이: 같은 작성자 문서끼리의 JS 와 다른 작성자 문서 사이의 JS
    from itertools import combinations
    def js(p, q):
        p, q = np.array(p) + 1e-9, np.array(q) + 1e-9
        p, q = p / p.sum(), q / q.sum()
        m_ = (p + q) / 2
        return float(np.sqrt(0.5 * np.sum(p * np.log2(p / m_)) + 0.5 * np.sum(q * np.log2(q / m_))))
    auth = {name: p["hist"] for (kind, name), p in prof.items() if kind == "작성자" and len(p["hist"]) >= 5}
    within = [js(x, y) for hs in auth.values() for x, y in combinations(hs, 2)]
    rng = np.random.default_rng(0)
    names = list(auth)
    between = []
    for _ in range(4000):
        i, j = rng.choice(len(names), 2, replace=False)
        between.append(js(auth[names[i]][rng.integers(len(auth[names[i]]))], auth[names[j]][rng.integers(len(auth[names[j]]))]))
    from scipy.stats import mannwhitneyu
    pv = mannwhitneyu(within, between, alternative="less").pvalue
    L += ["", f"작성자 {len(auth)}명(이슈 보고서, 5건 이상): 같은 작성자의 두 요약 사이 위치 분포 거리(JS) 평균 {np.mean(within):.3f} (쌍 {len(within)}개), "
              f"다른 작성자 사이 {np.mean(between):.3f}. 같은 작성자가 더 가까운가(Mann-Whitney 단측) p = {pv:.3f}"]
    (out / "report_topics.md").write_text("\n".join(L), encoding="utf-8")
    (out / "report_topics.json").write_text(json.dumps({"zones": zone_tab, "profiles": prof_out, "author_js": {"within": float(np.mean(within)), "between": float(np.mean(between)), "p": float(pv)}}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(L))
    ex = next(iter(per_report.items()))
    print("\n예시", ex[0], json.dumps(ex[1], ensure_ascii=False)[:700])


if __name__ == "__main__":
    main()
