"""보고서 유형을 더 잘게 나눠 평가 지표를 비교한다. LLM 호출 없음(제목·시리즈·분야 규칙).

  python -m kbsum.modules.m2_eval.type_analysis --dataset data_kb_reports/kb_dataset/all/dataset.json --profile data_kb_reports/kb_dataset/all/profile.csv \
      --scores module2_evaluation/results/layout/scores.csv --skew module2_evaluation/results/skew_map/per_report.json --out module2_evaluation/results/type_analysis

세부 유형 (규칙)
  정기 시황   A1 부동산시장 리뷰(2015~2023 초, 특집 포함)  A2 주택시장 리뷰(2023~, 월간)  A3 상업용부동산 리뷰
  이슈       시리즈(일반 / 지식비타민) × 요약 성격(정리형 / 제언형)
  제목 목적   제목 낱말로 판별: 전망 / 동향·현황 / 정책·제도 / 시사점·제언 / 사례·기업 / 조사·통계 / 개념 해설 / 기타
그룹 간 차이는 Kruskal-Wallis 검정(3건 이상인 그룹만).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import kruskal

METRICS = [("faithfulness", "정합성"), ("coverage", "커버리지"), ("conciseness", "간결성"), ("last_section_coverage", "마지막 절 커버"),
           ("front_share", "앞쪽 비중"), ("topic_cov", "주제 영역 커버"), ("back", "뒤 1/3 질량 차"), ("compression_ratio", "압축률")]
PURPOSE = [("전망", r"전망|outlook|향방|미래|어디로"), ("시사점·제언", r"시사점|제언|과제|대응|전략|방안|해법|생각해보다"),
           ("정책·제도", r"정책|제도|규제|법|대책|개편|로드맵|FOMC|금리 인상|양적완화"), ("동향·현황", r"동향|현황|추이|점검|리뷰|review|분기보고서|진단|특징"),
           ("사례·기업", r"사례|이야기|변신|인수|진출|성공|비결|혁신"), ("조사·통계", r"조사|설문|보고서|통계|분석"), ("개념 해설", r"이해|의미|란|무엇|개념|A to Z|알아보")]


def purpose(title: str) -> str:
    t = re.sub(r"\[.*?\]", "", title)
    for name, pat in PURPOSE:
        if re.search(pat, t, re.I):
            return name
    return "기타"


def subtype(p: dict) -> str:
    if p["summary_type"] == "periodic_brief":
        if "상업용" in p["series"] or "상업용" in p["title"]:
            return "A3 상업용부동산 리뷰"
        return "A2 주택시장 리뷰(월간)" if "주택시장" in p["title"] else "A1 부동산시장 리뷰(특집 포함)"
    s = "지식비타민" if "지식비타민" in p["series"] or "지식비타민" in p["title"] else "일반"
    return f"B {s} · {'정리형' if p['summary_type'] == 'issue_digest' else '제언형'}"


def era(y: str) -> str:
    y = int(y)
    return "2015~2018" if y <= 2018 else "2019~2022" if y <= 2022 else "2023~2026"


def table(rows: list[dict], key, title: str, min_n: int = 3) -> tuple[list[str], dict]:
    G = defaultdict(list)
    for r in rows:
        G[key(r)].append(r)
    G = {k: v for k, v in G.items() if len(v) >= min_n}
    md = [f"\n## {title}\n", "| 구분 | 건수 | " + " | ".join(n for _, n in METRICS) + " |", "|---|---|" + "---|" * len(METRICS)]
    for k in sorted(G, key=lambda k: (-len(G[k]) if not str(k)[:1].isalnum() else 0, str(k))):
        cells = []
        for m, _ in METRICS:
            v = [r[m] for r in G[k] if r.get(m) is not None]
            cells.append(f"{np.mean(v):.3f}" if v else "-")
        md.append(f"| {k} | {len(G[k])} | " + " | ".join(cells) + " |")
    ps = {}
    cells = []
    for m, _ in METRICS:
        gs = [[r[m] for r in v if r.get(m) is not None] for v in G.values()]
        gs = [g for g in gs if len(g) >= 3]
        p = float(kruskal(*gs).pvalue) if len(gs) >= 2 and len({x for g in gs for x in g}) > 1 else float("nan")
        ps[m] = p
        cells.append(f"{p:.3f}" + ("*" if p < 0.05 else ""))
    md.append("| Kruskal-Wallis p | | " + " | ".join(cells) + " |")
    return md, ps


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("dataset", "profile", "scores", "skew", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    D = {r["report_id"]: r for r in json.loads(a.dataset.read_text(encoding="utf-8"))}
    P = {r["report_id"]: r for r in csv.DictReader(a.profile.open(encoding="utf-8-sig"))}
    SK = {r["report_id"]: r for r in json.loads(a.skew.read_text(encoding="utf-8"))}
    rows = []
    for s in csv.DictReader(a.scores.open(encoding="utf-8-sig")):
        i = s["report_id"]
        p = P[i]
        r = {"report_id": i, "title": p["title"], "summary_type": p["summary_type"], "category": p["category"], "year": p["year"],
             "author": re.sub(r"\s*(연구위원|선임연구위원|책임연구원|연구원|수석연구위원|팀장|센터장)$", "", (D[i].get("author") or "").strip()) or "미상",
             "subtype": subtype(p), "purpose": purpose(p["title"]), "era": era(p["year"]), "format": p["format_type"], "relation": p["relation_type"],
             "body_len": "본문 1만 자 미만" if int(p["body_chars"]) < 10000 else "1만~2만 자" if int(p["body_chars"]) < 20000 else "2만 자 이상"}
        for m, _ in METRICS:
            v = s.get(m) if m in s else SK.get(i, {}).get(m)
            r[m] = float(v) if v not in (None, "") else None
        rows.append(r)
    issue = [r for r in rows if r["summary_type"] != "periodic_brief"]
    peri = [r for r in rows if r["summary_type"] == "periodic_brief"]
    md = [f"# 보고서 세부 유형별 평가 지표 ({len(rows)}건, DLA 정제본 평가)\n",
          "- 뒤 1/3 질량 차: 요약이 본문 뒤 1/3에 둔 비중에서 본문 비중을 뺀 값. 음수면 뒤쪽을 덜 담음.", "- p 뒤의 *는 0.05 미만."]
    res = {}
    for title, sub, key in [("세부 유형 (전체)", rows, lambda r: r["subtype"]), ("정기 시황 × 시기", peri, lambda r: f"{r['subtype'][:2]} {r['era']}"),
                            ("이슈 보고서 × 분야", issue, lambda r: r["category"]), ("이슈 보고서 × 제목 목적", issue, lambda r: r["purpose"]),
                            ("이슈 보고서 × 시기", issue, lambda r: r["era"]), ("이슈 보고서 × 본문 길이", issue, lambda r: r["body_len"]),
                            ("이슈 보고서 × 요약 형식", issue, lambda r: r["format"]), ("이슈 보고서 × 본문과의 관계", issue, lambda r: r["relation"]),
                            ("이슈 보고서 × 작성자 (5건 이상)", issue, lambda r: r["author"])]:
        t, ps = table(sub, key, title, min_n=5 if "작성자" in title else 3)
        md += t
        res[title] = ps
    # 분야 × 제목 목적: 커버리지 평균(3건 이상인 칸만)
    cats, purs = sorted({r["category"] for r in issue}), [n for n, _ in PURPOSE] + ["기타"]
    md += ["\n## 이슈 보고서: 분야 × 제목 목적별 커버리지 (건수)\n", "| 분야 | " + " | ".join(purs) + " |", "|---|" + "---|" * len(purs)]
    for c in cats:
        cells = []
        for q in purs:
            v = [r["coverage"] for r in issue if r["category"] == c and r["purpose"] == q and r["coverage"] is not None]
            cells.append(f"{np.mean(v):.2f} ({len(v)})" if len(v) >= 3 else f"- ({len(v)})")
        md.append(f"| {c} | " + " | ".join(cells) + " |")
    (a.out / "type_analysis.md").write_text("\n".join(md), encoding="utf-8")
    (a.out / "type_analysis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    with (a.out / "subtypes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "title"])
        w.writeheader()
        w.writerows([{k: v for k, v in r.items() if k != "title"} for r in rows])
    print("\n".join(md))


if __name__ == "__main__":
    main()
