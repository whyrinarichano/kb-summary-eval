"""행동 기반 정보 중요도 결과 집계. 점수 계산은 공식 노트북 31-salience-scores 와 같다(문서×질문 주장 평균 → 질문별 문서 평균).

  python -m kbsum.modules.m2_eval.salience.report --out module2_evaluation/results/salience [--eval module2_evaluation/results/layout/per_report.json]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

L = [10, 20, 50, 100, 200]
MIN_DOCS = 3      # 답이 있는 문서가 이보다 적은 질문은 표에서 뺀다
NAME = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}


def doc_q(index, labels):
    """문서 하나의 질문별 함의 비율."""
    acc = defaultdict(list)
    for (q, _), v in zip(index, labels):
        if v is not None:
            acc[q].append(v)
    return {q: float(np.mean(v)) for q, v in acc.items()}


def run(out: Path, types: dict[str, str]) -> dict:
    Q = json.loads((out / "questions.json").read_text(encoding="utf-8"))
    E = json.loads((out / "entail.json").read_text(encoding="utf-8"))
    R = json.loads((out / "ratings.json").read_text(encoding="utf-8")) if (out / "ratings.json").exists() else {}
    S = json.loads((out / "summaries.json").read_text(encoding="utf-8"))
    res, md = {}, ["# 행동 기반 정보 중요도 (Content Salience Map)\n"]
    lens = {n: [len(v[str(n)].split()) for k, v in S.items() if k.endswith("|0") and v.get(str(n))] for n in L}
    md += ["## 길이 준수\n", "| 목표 어절 | " + " | ".join(map(str, L)) + " |", "|---|" + "---|" * len(L),
           "| 실제 평균 어절 | " + " | ".join(f"{np.mean(lens[n]):.1f}" for n in L) + " |\n"]
    for t, qs in Q.items():
        ids = [i for i in E["labels"] if types.get(i) == t]
        cols = [f"r0_{n}" for n in L] + ["human"]
        per = {c: {i: doc_q(E["index"][i], E["labels"][i][c]) for i in ids if c in E["labels"][i]} for c in cols + [f"r1_{n}" for n in L]}
        rows = []
        for q in qs:
            docs = [i for i in ids if q["id"] in per["r0_200"].get(i, {})]
            r = {"id": q["id"], "question": q["question"], "prevalence": len(docs) / max(1, len(ids)), "n_docs": len(docs),
                 "claims": float(np.mean([sum(1 for a, _ in E["index"][i] if a == q["id"]) for i in docs])) if docs else 0.0}
            for c in cols:
                v = [per[c][i][q["id"]] for i in docs if q["id"] in per[c].get(i, {})]
                r[c] = float(np.mean(v)) if v else float("nan")
            v = np.array([r[f"r0_{n}"] for n in L])
            r["uniform"] = float(v.mean())
            r["reciprocal"] = float(np.average(v, weights=1 / np.array(L)))
            r["log"] = float(np.average(v, weights=1 / np.log1p(L)))
            rate = [R.get(t, {}).get(k, {}).get(q["id"]) for k in sorted(R.get(t, {}))]
            r["perceived"] = float(np.mean([x for x in rate if x is not None])) if any(x is not None for x in rate) else float("nan")
            rows.append(r)
        rows = [r for r in rows if r["n_docs"] >= MIN_DOCS]
        rows.sort(key=lambda r: -r["uniform"])
        # 사람 요약의 길이 위치: 사람 요약 평균 답변 가능성과 가장 가까운 길이
        hum = float(np.nanmean([r["human"] for r in rows]))
        avg = {n: float(np.nanmean([r[f"r0_{n}"] for r in rows])) for n in L}
        stat = {"n_docs": len(ids), "n_questions": len(rows), "human_mean": hum, "model_mean": avg}
        # 사람 요약이 모델 중요도 순서를 따르는가
        if len(rows) >= 4:
            for key in ["uniform", "r0_200", "perceived"]:
                x, y = [r[key] for r in rows], [r["human"] for r in rows]
                ok = [j for j in range(len(rows)) if not (np.isnan(x[j]) or np.isnan(y[j]))]
                rho, p = spearmanr([x[j] for j in ok], [y[j] for j in ok]) if len(ok) >= 4 else (float("nan"), float("nan"))
                stat[f"human_vs_{key}"] = {"rho": float(rho), "p": float(p), "n": len(ok)}
            x, y = [r["perceived"] for r in rows], [r["r0_200"] for r in rows]
            ok = [j for j in range(len(rows)) if not np.isnan(x[j])]
            if len(ok) >= 4:
                rho, p = spearmanr([x[j] for j in ok], [y[j] for j in ok])
                stat["perceived_vs_observed200"] = {"rho": float(rho), "p": float(p), "n": len(ok)}
                rho, p = spearmanr([x[j] for j in ok], [rows[j]["uniform"] for j in ok])
                stat["perceived_vs_observed_uniform"] = {"rho": float(rho), "p": float(p), "n": len(ok)}
            # 직접 평정 자기 일관성: 반복 간 쌍별 Spearman 평균
            reps = [R.get(t, {}).get(k, {}) for k in sorted(R.get(t, {}))]
            cs = []
            for a in range(len(reps)):
                for b in range(a + 1, len(reps)):
                    k = [r["id"] for r in rows if r["id"] in reps[a] and r["id"] in reps[b]]
                    if len(k) >= 4:
                        cs.append(spearmanr([reps[a][x] for x in k], [reps[b][x] for x in k])[0])
            stat["perceived_consistency"] = float(np.mean(cs)) if cs else float("nan")
            # 행동 관찰 자기 일관성: 요약을 2회 만든 문서만으로 질문 중요도를 각각 계산해 상관
            rep_ids = [i for i in ids if "r1_200" in E["labels"][i]]
            if rep_ids:
                def obs(prefix):
                    o = {}
                    for r in rows:
                        v = [np.mean([per[f"{prefix}_{n}"][i][r["id"]] for n in L]) for i in rep_ids
                             if all(r["id"] in per[f"{prefix}_{n}"].get(i, {}) for n in L)]
                        if v:
                            o[r["id"]] = float(np.mean(v))
                    return o
                a, b = obs("r0"), obs("r1")
                k = [x for x in a if x in b]
                if len(k) >= 4:
                    rho, p = spearmanr([a[x] for x in k], [b[x] for x in k])
                    stat["observed_consistency"] = {"rho": float(rho), "p": float(p), "n_q": len(k), "n_docs": len(rep_ids)}
                # 주장 단위 일치율(같은 주장을 두 번 모두 담거나 모두 뺀 비율)
                agree = {}
                for n in L:
                    x = [(u, v) for i in rep_ids for u, v in zip(E["labels"][i][f"r0_{n}"], E["labels"][i][f"r1_{n}"]) if u is not None and v is not None]
                    agree[n] = float(np.mean([u == v for u, v in x])) if x else float("nan")
                stat["claim_agreement"] = agree
        res[t] = {"stat": stat, "rows": rows}
        md += [f"\n## {NAME[t]} (문서 {len(ids)}건, 질문 {len(rows)}개)\n",
               "| 질문 | 답 있는 문서 | 10 | 20 | 50 | 100 | 200 | 작성자 요약 | 직접 평정 |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            md.append(f"| {r['question']} | {r['prevalence']:.0%} | " + " | ".join(f"{r[f'r0_{n}']:.2f}" for n in L) + f" | **{r['human']:.2f}** | {r['perceived']:.1f} |")
        md.append("| 평균 | | " + " | ".join(f"{avg[n]:.2f}" for n in L) + f" | **{hum:.2f}** | |")
        md.append("\n```json\n" + json.dumps(stat, ensure_ascii=False, indent=1) + "\n```")
    (out / "salience.md").write_text("\n".join(md), encoding="utf-8")
    (out / "salience.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def plot(out: Path, res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(1, len(res), figsize=(7.2 * len(res), 6.5))
    for ax, (t, d) in zip(np.atleast_1d(axes), res.items()):
        rows = d["rows"]
        M = np.array([[r[f"r0_{n}"] for n in L] + [r["human"]] for r in rows])
        im = ax.imshow(M, cmap="Blues", vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(range(6), [str(n) for n in L] + ["작성자\n요약"])
        ax.set_yticks(range(len(rows)), [(r["question"][:26] + "…") if len(r["question"]) > 27 else r["question"] for r in rows], fontsize=8)
        ax.axvline(4.5, color="k", lw=1.5)
        for a in range(M.shape[0]):
            for b in range(M.shape[1]):
                ax.text(b, a, f"{M[a, b]:.2f}", ha="center", va="center", fontsize=7, color="white" if M[a, b] > 0.55 else "black")
        ax.set_title(f"{NAME[t]} (문서 {d['stat']['n_docs']}건)")
        ax.set_xlabel("요약 길이(어절)")
    fig.colorbar(im, ax=axes, shrink=0.6, label="답변 가능성 (함의된 주장 비율)")
    fig.savefig(out / "salience_map.png", dpi=140, bbox_inches="tight")


def main() -> None:
    import csv
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--profile", type=Path, required=True)
    a = ap.parse_args()
    types = {r["report_id"]: r["summary_type"] for r in csv.DictReader(a.profile.open(encoding="utf-8-sig"))}
    res = run(a.out, types)
    plot(a.out, res)
    for t, d in res.items():
        print(NAME[t], json.dumps(d["stat"], ensure_ascii=False))


if __name__ == "__main__":
    main()
