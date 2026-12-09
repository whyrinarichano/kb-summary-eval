"""요약 특징 계산. 모두 결정적 계산이고 LLM을 쓰지 않는다."""

from __future__ import annotations

import re
from typing import Any

from kbsum.modules.m1_dataset.split.boundary import CHAPTER_RE

TOP_RE = re.compile(r"^\s*([■◼❑□○◦▣❖▶]|\d{1,2}[\.\)]\s|[ⅠⅡⅢⅣⅤⅥⅦ]+\.)")
SUB_RE = re.compile(r"^\s*([•∙·\-–ㆍ]|\*)")
LABEL_RE = re.compile(r"^\s*(?:[■◼❑□○◦▣❖•∙▶]\s*)?(?:[\[【<(]\s*[^\]】>)]{1,25}\s*[\]】>)]|[가-힣A-Za-z ·/]{2,12}\s*:)")
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:%p?|조|억|만|천|호|건|명|원|달러|배|bp|년|월|분기)?")
IMPL_RE = re.compile(r"(시사|제언|필요|과제|대응|전략|방안|방향|검토|해야|요구|바람직|기회|준비|강화할|모색|유의|필수|접근법|유용|고려할|고려해)")
FORECAST_RE = re.compile(r"(전망|예상|예측|가능성|우려|기대)")
NOUN_END_RE = re.compile(r"(함|임|음|됨|전망|필요|예상|지속|확대|감소|증가|상승|하락|둔화|강화|기대|우려|중|등|수준|기록|전환|유지|가능)\s*[\)\]]?\s*$")
SENT_END_RE = re.compile(r"(다|요)\.?\s*$")
HEADING_FAMILY = [
    ("executive_summary", re.compile(r"executive\s*summary", re.I)),
    ("market_summary_box", re.compile(r"동향\s*<\s*summary\s*>", re.I)),
    ("summary_en", re.compile(r"summary", re.I)),
    ("yoyak", re.compile(r"요\s*약")),
    ("overview", re.compile(r"개\s*요")),
]


def heading_family(h: str | None) -> str:
    if not h:
        return "no_heading"
    for name, rx in HEADING_FAMILY:
        if rx.search(h):
            return name
    return "other"


def _chars(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def _bigrams(s: str) -> set[str]:
    t = re.sub(r"[^가-힣A-Za-z0-9]", "", s)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _overlap(a: set, b: set) -> float:
    """작은 쪽 기준 겹침 비율."""
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def body_headings(body: str) -> list[str]:
    out = []
    for p in body.split("\n"):
        p = p.strip()
        if 4 <= len(p) <= 60 and (CHAPTER_RE.match(p) or re.match(r"^\s*[\[【][^\]】]{2,25}[\]】]\s*\S", p)
                                  or re.match(r"^\s*◼\s*\S", p)):
            out.append(p)
    return out


def extractive_ratio(summary: str, body: str, n: int = 10) -> float:
    """요약의 글자 n-gram 중 본문에 그대로 있는 비율 (공백·기호 제거 후)."""
    s = re.sub(r"[^가-힣A-Za-z0-9]", "", summary)
    b = re.sub(r"[^가-힣A-Za-z0-9]", "", body)
    if len(s) < n or len(b) < n:
        return 0.0
    bset = {b[i:i + n] for i in range(len(b) - n + 1)}
    grams = [s[i:i + n] for i in range(0, len(s) - n + 1)]
    return round(sum(g in bset for g in grams) / len(grams), 4)


def compute(r: dict[str, Any]) -> dict[str, Any]:
    s = r.get("summary_text") or ""
    body = r.get("body_text") or ""
    paras = [p.strip() for p in s.split("\n") if p.strip()]
    # 1단계 기호 = 첫 문단의 기호. 그 기호로 시작하는 문단을 상위 항목으로 센다
    m0 = re.match(r"^\s*(\S)", paras[0]) if paras else None
    lead = m0.group(1) if (m0 and not re.match(r"[가-힣A-Za-z0-9]", m0.group(1))) else None
    top = [p for p in paras if lead and p.startswith(lead)] or [p for p in paras if TOP_RE.match(p)]
    sub = [p for p in paras if p not in top]
    labeled = [p for p in (top or paras) if LABEL_RE.match(p)]
    sc = _chars(s)
    nums = NUM_RE.findall(s)
    tail = s[int(len(s) * 0.75):]
    # 본문 대응: 요약 상위 항목이 본문 절 제목과 얼마나 겹치나
    heads = body_headings(body)
    hb = [_bigrams(h) for h in heads]
    items = top or paras
    aligned = 0
    for it in items:
        lab = re.split(r"[\]】:)]", it, maxsplit=1)[0] if LABEL_RE.match(it) else it[:40]
        ib = _bigrams(lab)
        if hb and max(_overlap(ib, h) for h in hb) >= 0.6:
            aligned += 1
    ends = [p for p in paras if len(p) > 15]
    noun_end = sum(1 for p in ends if NOUN_END_RE.search(p) and not SENT_END_RE.search(p))
    sent_end = sum(1 for p in ends if SENT_END_RE.search(p))
    return {
        "report_id": r["report_id"],
        "pub_date": r.get("pub_date"),
        "year": int((r.get("pub_date") or "0")[:4]),
        "series": r.get("series"),
        "category": r.get("category"),
        "title": r.get("title"),
        "heading_family": heading_family(r.get("summary_heading")),
        "summary_pages": (r["summary_page_end"] - r["summary_page_start"] + 1) if r.get("summary_page_start") else 0,
        "summary_chars": sc,
        "body_chars": r.get("body_chars"),
        "compression_ratio": r.get("compression_ratio"),
        "n_paras": len(paras),
        "n_top_items": len(top),
        "n_sub_items": len(sub),
        "depth": 1 + (1 if sub else 0) + (1 if any(re.match(r"^\s*[\-–]", p) for p in paras) and any(re.match(r"^\s*[•∙]", p) for p in paras) else 0),
        "label_ratio": round(len(labeled) / len(top or paras), 3) if paras else 0.0,
        "num_per_100c": round(len(nums) / sc * 100, 2) if sc else 0.0,
        "impl_in_tail": len(IMPL_RE.findall(tail)),
        "forecast_terms": len(FORECAST_RE.findall(s)),
        "n_body_headings": len(heads),
        "section_align_ratio": round(aligned / len(items), 3) if items else 0.0,
        "extractive_ratio": extractive_ratio(s, body),
        "noun_end_ratio": round(noun_end / len(ends), 3) if ends else 0.0,
        "sentence_end_ratio": round(sent_end / len(ends), 3) if ends else 0.0,
        "quality_flags": ";".join(r.get("quality_flags", [])),
    }
