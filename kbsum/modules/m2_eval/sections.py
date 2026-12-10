"""본문을 절로 나눈다. 절 제목이 있으면 절 단위, 없으면 앞·중·뒤 3구간."""

from __future__ import annotations

import re
from dataclasses import dataclass

from kbsum.modules.m1_dataset.split.boundary import CHAPTER_RE

HEAD_RE = re.compile(r"^\s*(?:[\[【][^\]】]{2,25}[\]】]\s*\S|◼\s*\S|■\s*\S{2,}.{0,40}$)")
MIN_SECTION_CHARS = 300
MAX_SECTIONS = 12


@dataclass
class Section:
    sid: str
    title: str
    text: str
    start: int          # 본문에서 시작 글자 위치 (위치 비율 계산용)


def _is_head(p: str) -> bool:
    return 4 <= len(p) <= 60 and bool(CHAPTER_RE.match(p) or HEAD_RE.match(p))


def split_sections(body: str) -> tuple[list[Section], str]:
    """(절 목록, 방식). 방식은 'heading' 또는 'thirds'."""
    paras = [p for p in body.split("\n") if p.strip()]
    chunks: list[list[str]] = []
    titles: list[str] = []
    for p in paras:
        if _is_head(p.strip()) or not chunks:
            chunks.append([p]); titles.append(p.strip()[:60] if _is_head(p.strip()) else "(서두)")
        else:
            chunks[-1].append(p)
    # 너무 짧은 절은 앞 절에 붙인다
    merged_t, merged_c = [], []
    for t, c in zip(titles, chunks):
        if merged_c and sum(len(x) for x in c) < MIN_SECTION_CHARS:
            merged_c[-1].extend(c)
        else:
            merged_t.append(t); merged_c.append(list(c))
    if 2 <= len(merged_c) <= MAX_SECTIONS:
        out, pos = [], 0
        for i, (t, c) in enumerate(zip(merged_t, merged_c)):
            txt = "\n".join(c)
            out.append(Section(f"S{i + 1}", t, txt, pos)); pos += len(txt) + 1
        return out, "heading"
    # 절이 하나뿐이거나 너무 잘게 나뉘면 글자수로 3등분 (문단 경계에서 자른다)
    total = sum(len(p) + 1 for p in paras) or 1
    out, cur, pos, start = [], [], 0, 0
    names = ["앞", "중간", "뒤"]
    for p in paras:
        cur.append(p); pos += len(p) + 1
        if len(out) < 2 and pos >= total * (len(out) + 1) / 3:
            out.append(Section(f"S{len(out) + 1}", f"({names[len(out)]} 1/3)", "\n".join(cur), start)); start = pos; cur = []
    if cur or len(out) < 3:
        out.append(Section(f"S{len(out) + 1}", f"({names[min(len(out), 2)]} 1/3)", "\n".join(cur), start))
    return out, "thirds"


def render_body(sections: list[Section]) -> str:
    return "\n\n".join(f"[{s.sid}] {s.title}\n{s.text}" for s in sections)
