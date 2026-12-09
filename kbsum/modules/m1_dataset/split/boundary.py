"""요약 파트의 시작·끝 쪽을 찾는다. 규칙 기반이다.

사전조사(8건)와 개발 샘플(10건)에서 본 양식:
  - 요약은 표지(와 목차 쪽) 바로 뒤에서 시작하고, 쪽 경계에서 본문과 갈린다.
  - 요약 제목: `< 요 약 >`, `[Executive Summary]`, `【요 약】`, `요 약`, `부동산시장 동향 <Summary>`
  - 제목이 없는 요약: 표지 목차 항목이 요약에 한 번, 본문 절 제목으로 또 한 번 나온다.
  - 제목이 "개요"인 요약: `상업용 부동산시장 개요`
  - 요약이 없는 보고서: CEO MEMO, KB경영메모 등. 버리지 않고 has_summary=false 로 남긴다.

판정 순서:
  R1 heading     p2~p5 에서 요약 제목 줄
  R2 toc_repeat  표지 목차 항목이 p2~p4 와 그 뒤에 두 번 나옴
  R3 overview    p2~p4 의 "~개요" 제목 줄 (플래그)
  없음           has_summary=false
끝: 시작 뒤 첫 "장 제목"(본문보다 큰 글자, 번호 또는 목차 항목과 일치)이 나오는 쪽의 앞 쪽.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from kbsum.modules.m1_dataset.split.clean import norm
from kbsum.modules.m1_dataset.split.extract import Line

SUMMARY_HEAD_RE = re.compile(
    r"([<\[【(〈]\s*(요\s*약|Executive\s*Summary|Summary|핵심\s*요약|요\s*지)\s*[>\]】)〉])"
    r"|^\s*(요\s*약|Executive\s*Summary|Summary|핵심\s*요약|요\s*지)\s*$"
    r"|^[^\s].{0,24}\s(요\s*약|Summary)\s*$", re.I)      # "상업용부동산 시장 요약"
OVERVIEW_RE = re.compile(r"^.{0,25}개\s*요\s*$")
TOC_TITLE_RE = re.compile(r"^\s*(목\s*차|Contents|CONTENTS)\s*$")
LEADER_RE = re.compile(r"(…{2,}|\.{4,}|·{4,}|‥{2,}|-{4,})\s*\d{1,3}\s*$")
CHAPTER_RE = re.compile(r"^\s*(\d{1,2}\s*[\.\)]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\s*[\.\s]|제\s*\d+\s*장|[IVX]{1,4}\.)\s*\S")
REF_RE = re.compile(r"^\s*[<\[【]?\s*(참고\s*문헌|References|Reference|(국내|해외)\s*(문헌|자료))\s*[>\]】]?\s*$", re.I)
COVER_ITEM_RE = re.compile(r"^\s*([□■◼❑▪●○◦·ㅇ\-]|\d{1,2}\.|[ⅠⅡⅢⅣⅤ]+\.|\[|\()\s*")


@dataclass
class Boundary:
    has_summary: bool
    method: str                        # heading | toc_repeat | overview | none
    summary_heading: Optional[str] = None
    summary_start: Optional[int] = None   # PDF 쪽(1부터)
    summary_end: Optional[int] = None
    summary_end_y: Optional[float] = None  # 같은 쪽에서 본문이 시작하면 그 y
    body_start: Optional[int] = None
    body_start_y: Optional[float] = None
    toc_pages: list[int] = field(default_factory=list)
    toc_items: list[str] = field(default_factory=list)
    cover_items: list[str] = field(default_factory=list)
    ref_start: Optional[tuple[int, float]] = None
    has_cover: bool = True
    flags: list[str] = field(default_factory=list)


COVER_MAX_CHARS = 800   # 표지는 제목·날짜·목차뿐이라 글이 적다. FOCUS ISSUE 처럼 1쪽부터 본문인 경우를 가른다


def is_cover(lines: list[Line], base: float) -> bool:
    chars = sum(len(L.text) for L in lines)
    has_chapter = any(CHAPTER_RE.match(L.text) and L.size >= base for L in lines)
    return chars < COVER_MAX_CHARS or not has_chapter


def find_toc_pages(pages: list[list[Line]]) -> tuple[list[int], list[str]]:
    toc_pages, items = [], []
    for i in range(1, min(4, len(pages))):
        lines = pages[i]
        n_leader = sum(1 for L in lines if LEADER_RE.search(L.text))
        has_title = any(TOC_TITLE_RE.match(L.text) for L in lines[:5])
        if n_leader >= 3 or (has_title and n_leader >= 1):
            toc_pages.append(i + 1)
            for L in lines:
                if LEADER_RE.search(L.text):
                    t = LEADER_RE.sub("", L.text)
                    t = COVER_ITEM_RE.sub("", t).strip(" -·")
                    if t:
                        items.append(t)
    return toc_pages, items


def cover_items(cover: list[Line], base: float) -> list[str]:
    """표지에서 목차 성격의 줄(불릿·번호로 시작하거나 본문 크기 근처의 짧은 줄)을 뽑는다."""
    out = []
    for L in cover:
        t = L.text.strip()
        if COVER_ITEM_RE.match(t):
            t2 = COVER_ITEM_RE.sub("", t).strip()
            if len(norm(t2)) >= 4:
                out.append(t2)
    return out


def _matches_item(text: str, items: list[str]) -> bool:
    n = norm(CHAPTER_RE.sub("", text) if CHAPTER_RE.match(text) else text)
    n = norm(re.sub(r"^\s*[□■◼❑▪●○◦·ㅇ\[\]【】<>]+", "", text)) if not n else n
    if len(n) < 4:
        return False
    for it in items:
        m = norm(it)
        if len(m) < 4:
            continue
        if n == m or (len(m) >= 6 and (n.startswith(m) or m.startswith(n)) and abs(len(n) - len(m)) <= 6):
            return True
    return False


BRACKET_HEAD_RE = re.compile(r"^\s*[\[【<〈]\s*[^\]】>〉]{1,20}[\]】>〉]\s*\S")


def _is_chapter(L: Line, base: float, items: list[str], seen: Optional[set] = None) -> bool:
    """본문 장 제목인가.

    - 번호 붙은 큰 제목(1. / Ⅰ. / 제1장)
    - 본문보다 3pt 이상 큰 대괄호 제목([오피스] ...)
    - 목차 항목과 같은 큰 제목. 단 seen 을 주면, 요약에서 이미 한 번 나온 항목만 인정한다
      (제목 없는 요약은 목차 항목을 소제목으로 쓰기 때문에, 첫 번째 등장은 요약이다)
    """
    if L.size < base + 1.5:
        return False
    if CHAPTER_RE.match(L.text):
        return True
    if L.size >= base + 3 and BRACKET_HEAD_RE.match(L.text):
        return True
    if _matches_item(L.text, items):
        if seen is None:
            return True
        return norm(L.text) in seen or any(_matches_item(L.text, [x]) for x in seen)
    return False


def find_boundary(pages: list[list[Line]], base: float) -> Boundary:
    n = len(pages)
    toc_pages, toc_items = find_toc_pages(pages)
    citems = cover_items(pages[0], base) if pages else []
    items = toc_items or citems
    b = Boundary(False, "none", toc_pages=toc_pages, toc_items=toc_items, cover_items=citems)
    b.has_cover = is_cover(pages[0], base) if pages else False
    if not b.has_cover:
        # 표지 없이 1쪽부터 본문 (예: FOCUS ISSUE). 요약 파트가 없는 형식이다
        b.body_start = 1
        b.cover_items = []
        b.flags.append("no_cover")
        for p in range(1, n + 1):
            for L in pages[p - 1]:
                if REF_RE.match(L.text):
                    b.ref_start = (p, L.y0)
                    break
            if b.ref_start:
                break
        return b
    first_content = next((p for p in range(2, n + 1) if p not in toc_pages), None)
    if first_content is None:
        b.flags.append("no_content_page")
        return b

    # R1 heading: p2~p5 의 요약 제목. 글이 거의 없는 쪽(그림 요약 쪽)의 제목은 뒤 후보에 양보한다
    cands = []
    for p in range(2, min(5, n) + 1):
        if p in toc_pages:
            continue
        for L in pages[p - 1][:12]:
            if len(L.text) <= 40 and SUMMARY_HEAD_RE.search(L.text):
                n_bul = sum(1 for x in pages[p - 1] if re.match(r"^\s*[■□◼❑▪●○◦∙•◆◇▶]", x.text))
                cands.append((p, L.text, n_bul))
                break
    if cands:
        pick = max(cands, key=lambda c: c[2])    # 불릿이 가장 많은 쪽 = 실제 요약 쪽
        b.has_summary, b.method, b.summary_heading, b.summary_start = True, "heading", pick[1], pick[0]
        if pick is not cands[0]:
            b.flags.append("skipped_sparse_summary_page")

    # R2 toc_repeat: 목차 항목이 시작 쪽 근처와 그 뒤에 두 번
    if not b.has_summary and items:
        early = [p for p in range(first_content, min(first_content + 2, n) + 1)
                 if sum(_matches_item(L.text, items) for L in pages[p - 1]) >= 2]
        if early:
            seen0 = {norm(L.text) for L in pages[early[0] - 1] if _matches_item(L.text, items)}
            later = [p for p in range(early[0] + 1, n + 1)
                     if any(CHAPTER_RE.match(L.text) and _is_chapter(L, base, items) for L in pages[p - 1])]
            if later:
                b.has_summary, b.method, b.summary_start = True, "toc_repeat", early[0]
                b.flags.append("no_heading")

    # R3 overview
    if not b.has_summary:
        for p in range(first_content, min(first_content + 1, n) + 1):
            for L in pages[p - 1][:5]:
                if OVERVIEW_RE.match(L.text) and L.size >= base:
                    b.has_summary, b.method, b.summary_heading, b.summary_start = True, "overview", L.text, p
                    b.flags.append("heading_variant")
                    break
            if b.has_summary:
                break

    # 끝 찾기
    if b.has_summary:
        s = b.summary_start
        end_found = False
        # 같은 쪽 안에서 장 제목이 나오면 쪽 안 분할
        head_y = None
        if b.summary_heading:
            head_y = next((L.y0 for L in pages[s - 1] if L.text == b.summary_heading), None)
        for L in pages[s - 1]:
            if head_y is not None and L.y0 <= head_y:
                continue
            if b.method != "toc_repeat" and _is_chapter(L, base, items) and CHAPTER_RE.match(L.text):
                b.summary_end, b.summary_end_y = s, L.y0
                b.body_start, b.body_start_y = s, L.y0
                b.flags.append("in_page_split")
                end_found = True
                break
        if not end_found:
            # 요약에 나온 목차 항목을 모은다. 제목 없는 요약이면 두 번째 등장부터 본문이다
            seen = set() if b.method == "toc_repeat" else None
            for p in range(s, min(s + 5, n) + 1):
                if p > s and any(_is_chapter(L, base, items, seen) for L in pages[p - 1]):
                    b.summary_end, b.body_start = p - 1, p
                    end_found = True
                    break
                if seen is not None:
                    seen |= {norm(L.text) for L in pages[p - 1] if _matches_item(L.text, items)}
        if not end_found:
            b.summary_end, b.body_start = s, min(s + 1, n)
            b.flags.append("end_guessed")
        if b.summary_end - b.summary_start + 1 > 4:
            b.flags.append("long_summary_pages")
    else:
        b.body_start = first_content

    # 참고문헌
    for p in range(max(b.body_start or 2, 2), n + 1):
        for L in pages[p - 1]:
            if REF_RE.match(L.text):
                b.ref_start = (p, L.y0)
                break
        if b.ref_start:
            break
    return b
