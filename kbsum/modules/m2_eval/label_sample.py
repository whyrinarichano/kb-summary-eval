"""Judge 신뢰도 검증용 사람 라벨 표본 (검수 화면 /labels 용).

자동 판정(LLM Judge)을 사람이 가린 채(blind) 다시 판정해 일치도(kappa)를 낸다.
- 정합성: 요약 원자 사실 1개가 본문에 근거가 있는가 (O/X)
- 커버리지: 본문 핵심 사실 1개가 요약에 담겼는가 (O/X)
유형(정기 시황/이슈 정리형/이슈 제언형) × Judge 판정(예/아니오)로 층을 나눠 같은 수를 뽑는다.
'근거 없음' 판정은 전체의 약 10%뿐이라 그대로 뽑으면 부정 사례가 너무 적다. 그래서 층별 동수로 뽑고,
전체 정확도를 말할 때는 층 비율로 가중한다. 항목 순서는 층을 번갈아 섞어 중간에 멈춰도 균형이 유지된다.

  python -m kbsum.modules.m2_eval.label_sample --results module2_evaluation/results/all/results.jsonl \\
      --out data_kb_reports/kb_dataset/annotations/label_sample.json
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def build(results: Path, n_faith: int = 15, n_cover: int = 10, seed: int = 42) -> dict:
    rows = [json.loads(x) for x in results.read_text(encoding="utf-8").splitlines() if x.strip()]
    rng = random.Random(seed)
    strata: dict[tuple, list[dict]] = defaultdict(list)
    pop: dict[str, int] = defaultdict(int)
    for r in rows:
        t = r.get("summary_type") or "unknown"
        for i, fa in enumerate(r.get("facts", [])):
            ui = int(fa["unit"][1:]) - 1 if fa["unit"][1:].isdigit() else -1
            strata[("faith", t, bool(fa["supported"]))].append({
                "id": f"F_{r['report_id']}_{i}", "kind": "faith", "report_id": r["report_id"], "summary_type": t, "title": r["title"],
                "text": fa["fact"], "unit": fa["unit"], "unit_text": r["units"][ui] if 0 <= ui < len(r["units"]) else "",
                "judge": bool(fa["supported"]), "judge_error_type": fa.get("error_type"), "judge_evidence": fa.get("evidence"),
                "chart_backed": bool(fa.get("chart_backed"))})
        cov = {c["id"]: c for c in r.get("cover", [])}
        for k in r.get("keyfacts", []):
            c = cov.get(k["id"], {})
            strata[("cover", t, bool(c.get("covered")))].append({
                "id": f"C_{r['report_id']}_{k['id']}", "kind": "cover", "report_id": r["report_id"], "summary_type": t, "title": r["title"],
                "text": k["text"], "importance": k.get("importance"), "judge": bool(c.get("covered")),
                "judge_units": c.get("units", []), "judge_detail_missing": bool(c.get("detail_missing"))})
    picked: dict[tuple, list[dict]] = {}
    for key, pool in sorted(strata.items()):
        pop["|".join(map(str, key))] = len(pool)
        picked[key] = rng.sample(pool, min(n_faith if key[0] == "faith" else n_cover, len(pool)))
    items = []
    for i in range(max(map(len, picked.values()))):       # 층을 번갈아
        for key in sorted(picked):
            if i < len(picked[key]):
                items.append(picked[key][i])
    return {"seed": seed, "n_faith_per_stratum": n_faith, "n_cover_per_stratum": n_cover, "population": dict(pop), "items": items}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n-faith", type=int, default=15)
    ap.add_argument("--n-cover", type=int, default=10)
    a = ap.parse_args()
    d = build(a.results, a.n_faith, a.n_cover)
    a.out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(d["items"]), "항목 →", a.out, d["population"])
