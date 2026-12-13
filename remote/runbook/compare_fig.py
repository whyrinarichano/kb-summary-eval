"""도표 해석 조건별 평가 비교 (같은 문서 짝 비교).  .venv/bin/python remote/runbook/compare_fig.py"""
import csv
from pathlib import Path

import os

R = Path(os.environ.get("KB_RESULTS") or Path(__file__).resolve().parents[2] / "module2_evaluation/results")
CONDS = [("layout_opus15", "도표 해석 없음"), ("fig_opus15", "기존 해석 (Sonnet, 기본 지시문)"), ("fig_opus", "Opus, 기본 지시문"), ("fig_dense", "Opus, 구간별 추세 지시문")]
KEYS = [("faithfulness", "정합성"), ("coverage", "커버리지"), ("conciseness", "간결성")]


def load(name):
    p = R / name / "scores.csv"
    if not p.exists():
        return None
    return {r["report_id"]: r for r in csv.DictReader(open(p, encoding="utf-8-sig"))}


def main():
    data = {n: load(n) for n, _ in CONDS}
    have = [n for n in data if data[n]]
    if len(have) < 2:
        raise SystemExit(f"비교할 결과가 부족합니다: {have}")
    ids = sorted(set.intersection(*[set(data[n]) for n in have]))
    L = ["# 도표 해석 조건별 평가 비교", "", f"같은 보고서 {len(ids)}건, 판정 모델은 모든 조건에서 opus.", "",
         "| 조건 | " + " | ".join(k for _, k in KEYS) + " | 근거 없는 사실 수 |", "|---|" + "---|" * (len(KEYS) + 1)]
    base = have[0]
    for n, label in CONDS:
        if n not in have:
            L.append(f"| {label} | 결과 없음 |" + " |" * len(KEYS)); continue
        vals = [sum(float(data[n][i][k]) for i in ids) / len(ids) for k, _ in KEYS]
        unsup = sum(int(float(data[n][i]["n_summary_facts"])) - int(float(data[n][i]["n_supported"])) for i in ids)
        L.append(f"| {label} | " + " | ".join(f"{v:.3f}" for v in vals) + f" | {unsup} |")
    try:
        from scipy.stats import wilcoxon
        L += ["", f"## '{dict(CONDS)[base]}' 대비 차이 (Wilcoxon)", "", "| 조건 | 지표 | 평균 차 | p |", "|---|---|---|---|"]
        for n, label in CONDS:
            if n == base or n not in have: continue
            for k, kl in KEYS:
                d = [float(data[n][i][k]) - float(data[base][i][k]) for i in ids]
                p = wilcoxon(d).pvalue if any(x != 0 for x in d) else float("nan")
                L.append(f"| {label} | {kl} | {sum(d) / len(d):+.3f} | {p:.3f} |")
    except ImportError:
        L += ["", "scipy 가 없어 검정을 생략했습니다."]
    rows = []
    for n, label in CONDS:
        if n in have:
            rows.append({"cond": label, **{kl: sum(float(data[n][i][k]) for i in ids) / len(ids) for k, kl in KEYS},
                         "근거 없는 사실 수": sum(int(float(data[n][i]["n_summary_facts"])) - int(float(data[n][i]["n_supported"])) for i in ids)})
    out = R / "compare"; out.mkdir(exist_ok=True)
    import json
    (out / "fig_opus_compare.json").write_text(json.dumps({"n": len(ids), "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "fig_opus_compare.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
