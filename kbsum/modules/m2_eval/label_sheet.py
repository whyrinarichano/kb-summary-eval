"""사람 검증용 라벨 시트. Judge 판정을 사람이 예/아니오로 다시 달 수 있게 만든다.

유형별로 같은 수를 층화 추출해 두 시트를 만든다.
  label_faith.csv  요약 원자 사실 1행: Judge 판정, 근거 인용 / 빈 칸 human_supported(O/X), memo
  label_cover.csv  핵심 사실 1행: Judge 포함 판정, 담은 요약 단위 / 빈 칸 human_covered(O/X), memo
사람 라벨을 채운 뒤 일치도(카파, 정밀도·재현율, Wilson 구간)를 계산하는 데 쓴다.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from kbsum.core.io.jsonl import read_jsonl


def make_sheets(results: Path, out: Path, per_type: int = 6, seed: int = 42) -> list[str]:
    rows = list(read_jsonl(results))
    rng = random.Random(seed)
    picked = []
    for t in sorted({r.get("summary_type") or "unknown" for r in rows}):
        pool = [r for r in rows if (r.get("summary_type") or "unknown") == t]
        picked += rng.sample(pool, min(per_type, len(pool)))
    out.mkdir(parents=True, exist_ok=True)
    with (out / "label_faith.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["report_id", "summary_type", "title", "unit", "unit_text", "fact", "judge_supported", "judge_error_type",
                    "chart_backed", "evidence_section", "evidence", "human_supported(O/X)", "memo"])
        for r in picked:
            for fa in r["facts"]:
                ui = int(fa["unit"][1:]) - 1 if fa["unit"][1:].isdigit() else -1
                w.writerow([r["report_id"], r.get("summary_type"), r["title"], fa["unit"],
                            r["units"][ui] if 0 <= ui < len(r["units"]) else "", fa["fact"],
                            "O" if fa["supported"] else "X", fa["error_type"], "O" if fa.get("chart_backed") else "",
                            fa["evidence_section"], fa["evidence"], "", ""])
    with (out / "label_cover.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["report_id", "summary_type", "title", "keyfact_id", "keyfact", "section", "importance", "type",
                    "judge_covered", "judge_detail_missing", "units", "human_covered(O/X)", "memo"])
        for r in picked:
            cov = {c["id"]: c for c in r["cover"]}
            for k in r["keyfacts"]:
                c = cov.get(k["id"], {})
                w.writerow([r["report_id"], r.get("summary_type"), r["title"], k["id"], k["text"], k["section"],
                            k["importance"], k["type"], "O" if c.get("covered") else "X",
                            "O" if c.get("detail_missing") else "", " ".join(c.get("units", [])), "", ""])
    return [r["report_id"] for r in picked]
