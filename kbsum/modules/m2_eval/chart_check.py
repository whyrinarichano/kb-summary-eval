"""차트·표 근거 보정 (결정적 후처리).

정제 단계에서 차트·표 내부 글자를 지웠기 때문에, 요약의 수치가 차트에만 있으면 Judge가 '본문에 없음'으로 판정한다.
'본문에 없음' 판정 중 수치가 있는 사실은, 그 수치가 모두 PDF 본문 쪽 원문(차트·표 포함)에 있으면 chart_backed 로 표시한다.
"""

from __future__ import annotations

import re
from pathlib import Path

NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")


def fact_numbers(text: str) -> list[str]:
    return [x for x in NUM_RE.findall(text) if len(x.replace(",", "")) >= 2 and not re.fullmatch(r"(19|20)\d\d", x)]


def mark_chart_backed(facts: list[dict], rec: dict, pdf_root: Path) -> int:
    targets = [f for f in facts if not f["supported"] and f["error_type"] == "본문에 없음" and fact_numbers(f["fact"])]
    if not targets or not rec.get("pdf_path"):
        return 0
    import pymupdf
    body = rec.get("body_text") or ""
    doc = pymupdf.open(pdf_root / rec["pdf_path"])
    raw = " ".join(doc[i].get_text() for i in range(rec.get("summary_page_end") or 0, len(doc)))
    n = 0
    for f in targets:
        nums = fact_numbers(f["fact"])
        if not all(x in body for x in nums) and all(x in raw for x in nums):
            f["chart_backed"] = True
            n += 1
    return n
