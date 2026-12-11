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
    r"|^[^\s].{0,24}\s(요\s*약|Summary)\s*$"
    r"|^\s*(요\s*약|Executive\s*Summary|Summary)\s*[\]】>〉)]\s*$", re.I)   # 여는 괄호가 앞 줄로 떨어진 경우      # "상업용부동산 시장 요약"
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
    summary_start_y: Optional[float] = None   # 같은 쪽에서 요약이 중간부터 시작하면 그 y (리드 박스)
    summary_end_y: Optional[float] = None  # 같은 쪽에서 본문이 시작하면 그 y
    body_start: Optional[int] = None
    body_start_y: Optional[float] = None
    toc_pages: list[int] = field(default_factory=list)
    toc_items: list[str] = field(default_factory=list)
    cover_items: list[str] = field(default_factory=list)
    ref_start: Optional[tuple[int, float]] = None
    has_cover: bool = True
    pre_body_start: Optional[int] = None   # 요약 앞에 실린 기사(FOCUS ISSUE)의 시작 쪽. 본문에 넣는다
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


def _is_chapter(L: Line, base: float, items: list[str], seen: Optional[set] = None,
                first_on_page: bool = False) -> bool:
    """본문 장 제목인가.

    - 번호 붙은 큰 제목(1. / Ⅰ. / 제1장)
    - 본문보다 3pt 이상 큰 대괄호 제목([오피스] ...)
    - 목차 항목과 같은 큰 제목. 단 seen 을 주면, 요약에서 이미 한 번 나온 항목만 인정한다
      (제목 없는 요약은 목차 항목을 소제목으로 쓰기 때문에, 첫 번째 등장은 요약이다)
    """
    if CHAPTER_RE.match(L.text) and L.size >= base + 1.0:
        return True                      # 번호 제목은 1pt 만 커도 인정 (Ⅰ. 13pt / 본문 11.8pt)
    if L.size < base + 1.5:
        return False
    if first_on_page and L.bold and seen is None:
        return True                      # 쪽 첫 줄의 굵은 큰 제목 (◼ 13.8pt bold)
    if L.size >= base + 3 and BRACKET_HEAD_RE.match(L.text):
        return True
    if _matches_item(L.text, items):
        if seen is None:
            return True
        return norm(L.text) in seen or any(_matches_item(L.text, [x]) for x in seen)
    return False


BRACKET_ONLY_RE = re.compile(r"^\s*[\[【<〈][^\]】>〉]{1,30}[\]】>〉]\s*$")
SMALL_BULLET_RE = re.compile(r"^\s*[•∙]")   # ○ 로 시작하는 안내문(1003846 조사 개요)은 제외
BULLET_LINE_RE = re.compile(r"^\s*[■□◼❑▪●○◦∙•◆◇▶]")
SECTION_HEAD_RE = re.compile(r"^\s*[◼■]\s*\S")


def find_lead_box(lines: list[Line], base: float) -> Optional[tuple[float, float]]:
    """쪽 첫 장 제목(번호, 큰 글씨) 앞에 본문보다 작은 글씨의 불릿이 3개 이상이면 (요약 시작 y, 장 제목 y)."""
    ch = next((L for L in lines if CHAPTER_RE.match(L.text) and L.size >= base + 1.0), None)
    if ch is None:
        return None
    before = [L for L in lines if L.y0 < ch.y0]
    bullets = [L for L in before if BULLET_LINE_RE.match(L.text)]
    if len(bullets) < 3:
        return None
    box = [L for L in before if L.y0 >= bullets[0].y0]
    if sum(L.size for L in box) / len(box) >= base - 0.3:
        return None
    # 불릿 바로 앞의 대괄호 제목은 용어 정리 같은 별도 상자다 (2000124 [경매용어 정리], test 검수)
    pre = [L for L in before if L.y0 < bullets[0].y0 and len(L.text.strip()) > 1]
    if pre and BRACKET_ONLY_RE.match(pre[-1].text) and not SUMMARY_HEAD_RE.search(pre[-1].text):
        return None
    return bullets[0].y0 - 0.1, ch.y0


def _is_break(L: Line, base: float, items: list[str], prev_marks: list) -> bool:
    """요약이 끝나고 본문이 시작되는 줄인가: 번호 장 제목, 또는 요약 항목과 기호·크기가 다른 ◼/■ 큰 제목.
    ◼ 제목은 본문보다 0.8pt 이상 크면 인정한다 (요약 • 12pt / 본문 ■ 13pt, test 검수 4건)"""
    if _is_chapter(L, base, items) and CHAPTER_RE.match(L.text):
        return True
    mark = L.text.strip()[:1]
    return bool(SECTION_HEAD_RE.match(L.text) and L.size >= base + 0.8 and prev_marks
                and not any(m == mark and abs(sz - L.size) < 0.5 for m, sz in prev_marks))


def _shape_in(L: Line, prev_marks: list) -> bool:
    mark = L.text.strip()[:1]
    return any(m == mark and abs(sz - L.size) < 0.5 for m, sz in prev_marks)


def _item_size(lines: list[Line], base: float, head_y: Optional[float]) -> Optional[float]:
    """요약 쪽의 항목 제목 글자 크기. 본문보다 0.8pt 이상 크면 그 크기(요약이 여러 쪽에 걸친 양식의 표지)."""
    for L in lines:
        if head_y is not None and L.y0 <= head_y:
            continue
        if len(L.text) > 3:
            return L.size if L.size >= base + 0.8 else None
    return None


def find_boundary(pages: list[list[Line]], base: float) -> Boundary:
    n = len(pages)
    toc_pages, toc_items = find_toc_pages(pages)
    citems = cover_items(pages[0], base) if pages else []
    items = toc_items or citems
    b = Boundary(False, "none", toc_pages=toc_pages, toc_items=toc_items, cover_items=citems)
    b.has_cover = is_cover(pages[0], base) if pages else False
    # FOCUS ISSUE 는 1쪽 머리에 시리즈명·제목·필자가 있고 바로 본문이 시작한다. 표지가 아니다 (검수 11건)
    if pages and "FOCUSISSUE" in norm(" ".join(L.text for L in pages[0][:4])).upper():
        b.has_cover = False
    if not b.has_cover:
        # 표지 없이 1쪽부터 본문 (예: FOCUS ISSUE). 요약 파트가 없는 형식이다
        b.body_start = 1
        b.cover_items = []
        b.flags.append("no_cover")
        lead = find_lead_box(pages[0], base) if pages else None
        if lead:
            # 1쪽 첫 장 제목 앞의 작은 글씨 불릿 묶음 = 제목 없는 요약 상자 (2016 FOCUS ISSUE, 검수 4건)
            b.has_summary, b.method = True, "lead_box"
            b.summary_start, b.summary_start_y = 1, lead[0]
            b.summary_end, b.summary_end_y = 1, lead[1]
            b.body_start, b.body_start_y = 1, lead[1]
            b.flags.append("lead_box")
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
                short_items = sum(1 for x in pages[p - 1] if CHAPTER_RE.match(x.text) and len(x.text) <= 40)
                long_lines = sum(1 for x in pages[p - 1] if len(x.text) > 40)
                if short_items >= 4 and long_lines <= 2:
                    break                        # 번호 항목이 줄줄이 있는 쪽은 목차다 ([Summary] 가 목차 항목)
                n_bul = sum(1 for x in pages[p - 1] if re.match(r"^\s*[■□◼❑▪●○◦∙•◆◇▶]", x.text))
                cands.append((p, L.text, n_bul, L.y0, L.size))
                break
    if cands:
        pick = max(cands, key=lambda c: c[2])    # 불릿이 가장 많은 쪽 = 실제 요약 쪽
        # 머리글: 같은 글자, 같은 위치·크기 (2000414 는 목차 쪽 '[Summary]' 와 요약 쪽 '【Summary】' 가 달라서 제외)
        run = [c for c in cands if c[1] == cands[0][1] and abs(c[3] - cands[0][3]) < 5 and abs(c[4] - cands[0][4]) < 0.5]
        if len(run) >= 2 and all(run[i + 1][0] == run[i][0] + 1 for i in range(len(run) - 1)) and pick in run:
            pick = run[0]                        # 'Executive Summary' 머리글이 매 쪽 반복 (2000192)
        b.has_summary, b.method, b.summary_heading, b.summary_start = True, "heading", pick[1], pick[0]
        if pick is not cands[0]:
            b.flags.append("skipped_sparse_summary_page")

    # R1b 늦은 요약: 앞에 FOCUS ISSUE 기사가 실린 월간 리뷰(2016)는 요약이 10쪽 뒤에 온다.
    # 괄호가 붙은 명확한 제목만 본다
    if not b.has_summary:
        for p in range(6, n + 1):
            hit = next((L for L in pages[p - 1][:6]
                        if len(L.text) <= 40 and re.search(r"[<\[【]\s*(요\s*약|Executive\s*Summary|Summary)\s*[>\]】]", L.text, re.I)), None)
            if hit:
                b.has_summary, b.method, b.summary_heading, b.summary_start = True, "heading", hit.text, p
                b.pre_body_start = first_content
                b.flags.append("late_summary")
                break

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
            for L in pages[p - 1][:1]:          # 쪽 첫 줄의 "~개요" 제목만 (번호·불릿 없는 것)
                if (OVERVIEW_RE.match(L.text) and L.size >= base and not CHAPTER_RE.match(L.text)
                        and not COVER_ITEM_RE.match(L.text) and not re.match(r"^\s*[■□◼❑▪●○◦·]", L.text)):
                    b.has_summary, b.method, b.summary_heading, b.summary_start = True, "overview", L.text, p
                    b.flags.append("heading_variant")
                    break
            if b.has_summary:
                break

    # R4 unheaded_lead: 제목 없이 첫 내용 쪽이 작은 불릿(•) 본문 크기 문단으로 시작하고,
    # 같은 쪽 아래나 다음 쪽 머리에 모양이 다른 ■ 큰 제목·장 제목이 나오면 그 앞까지 요약 (test 검수 2000348, 2000390)
    if not b.has_summary and first_content:
        lines = [L for L in pages[first_content - 1] if len(L.text.strip()) > 1]
        if len(lines) >= 3 and all(SMALL_BULLET_RE.match(L.text) or not BULLET_LINE_RE.match(L.text) for L in lines[:1]) \
                and SMALL_BULLET_RE.match(lines[0].text) and abs(lines[0].size - base) <= 0.5:
            marks = [(L.text.strip()[:1], L.size) for L in lines[:3]]
            hit = next((L for L in lines[1:] if _is_break(L, base, items, marks)), None)
            nxt = [L for L in pages[first_content]] if first_content < n else []
            nxt = [L for L in nxt if len(L.text.strip()) > 1]
            if hit is not None or (nxt and _is_break(nxt[0], base, items, marks)):
                b.has_summary, b.method, b.summary_start = True, "unheaded_lead", first_content
                b.flags.append("unheaded_lead")

    # 요약 제목만 있는 간지 쪽이면 다음 쪽부터 요약이다 (2016 월간 리뷰)
    if b.has_summary and b.summary_start < n:
        rest = sum(len(L.text) for L in pages[b.summary_start - 1] if L.text != b.summary_heading)
        if rest < 10:
            b.summary_start += 1
            b.flags.append("heading_divider_page")

    # 끝 찾기
    if b.has_summary:
        s = b.summary_start
        end_found = False
        # 같은 쪽 안에서 장 제목이 나오면 쪽 안 분할
        head_y = None
        if b.summary_heading:
            head_y = next((L.y0 for L in pages[s - 1] if L.text == b.summary_heading), None)
        prev_marks = []          # 요약 쪽에서 앞서 나온 (기호, 크기). 같은 모양의 제목은 요약 항목이다
        for L in pages[s - 1]:
            # 요약 제목이 그림자 글자로 두 번 찍힌 PDF가 있다 (2000427)
            if head_y is not None and (L.y0 <= head_y + 2 or norm(L.text) == norm(b.summary_heading)):
                continue
            # ◼ 큰 제목은 요약 항목과 모양이 다를 때만 본문 시작이다 (2000104 는 요약 ❑ 11pt / 본문 ◼ 13.8pt,
            # 2000028·2000427 은 요약 항목 자체가 ■ 13.8~14pt)
            brk = b.method != "toc_repeat" and _is_break(L, base, items, prev_marks)
            if len(L.text.strip()) > 3:
                prev_marks.append((L.text.strip()[:1], L.size))
            if brk:
                b.summary_end, b.summary_end_y = s, L.y0
                b.body_start, b.body_start_y = s, L.y0
                b.flags.append("in_page_split")
                end_found = True
                break
        if not end_found:
            # 여러 쪽 요약: 요약 항목 제목이 본문보다 큰 양식이면, 다음 쪽 첫 줄이 같은 크기(또는 빈 쪽)인 동안 요약으로 본다.
            # 장 제목이 나오는 쪽 앞에서 끝낸다. 못 찾으면 늘리지 않는다 (워킹맘 보고서, 검수 2건)
            isz = _item_size(pages[s - 1], base, head_y)
            if isz is not None:
                for p in range(s + 1, min(s + 15, n) + 1):
                    first = next((L for L in pages[p - 1] if len(L.text) > 3), None)
                    if first is None:
                        continue
                    if any(_is_chapter(L, base, items, None, first_on_page=(j == 0)) for j, L in enumerate(pages[p - 1][:3])):
                        b.summary_end, b.body_start = p - 1, p
                        end_found = p - 1 > s
                        if end_found:
                            b.flags.append("multi_page_summary")
                        break
                    if abs(first.size - isz) > 0.3:
                        break
        if not end_found and b.method != "toc_repeat":
            # 요약이 다음 쪽으로 이어지는 경우 (test 검수 3건):
            #  - 쪽 머리에 같은 요약 제목이 반복된다 (2000192 'Executive Summary' 머리글)
            #  - 쪽 첫 줄이 요약 항목과 같은 모양이다 (2000345, 2000436)
            # 이어지는 쪽에서 본문 시작 줄을 찾아야만 늘린다. 못 찾으면 원래 규칙으로 넘긴다
            hn = norm(b.summary_heading) if b.summary_heading else None
            marks = list(prev_marks)
            for p in range(s + 1, min(s + 5, n) + 1):
                lines = [L for L in pages[p - 1] if len(L.text.strip()) > 1]
                if not lines:
                    break
                rep_head = hn is not None and any(norm(L.text) == hn for L in lines[:3])
                body = [L for L in lines if not (hn is not None and norm(L.text) == hn)]
                first = body[0] if body else None
                if first is None:
                    break
                if not rep_head and (not _shape_in(first, marks) or _is_break(first, base, items, marks)):
                    # 쪽 첫 줄이 본문 제목일 때만 앞 쪽까지 요약으로 본다. 모양만 다른 줄(그림 설명 등)로는 늘리지 않는다 (2000451)
                    if p > s + 1 and _is_break(first, base, items, marks):
                        b.summary_end, b.body_start = p - 1, p
                        b.flags.append("summary_continued")
                        end_found = True
                    break
                hit = next((L for L in body[1:] if _is_break(L, base, items, marks)), None)
                if hit is not None:
                    b.summary_end, b.summary_end_y = p, hit.y0
                    b.body_start, b.body_start_y = p, hit.y0
                    b.flags += ["summary_continued", "in_page_split"]
                    end_found = True
                    break
                marks += [(L.text.strip()[:1], L.size) for L in body if len(L.text.strip()) > 3]
        if not end_found:
            # 요약에 나온 목차 항목을 모은다. 제목 없는 요약이면 두 번째 등장부터 본문이다
            seen = set() if b.method == "toc_repeat" else None
            for p in range(s, min(s + 5, n) + 1):
                if p > s and any(_is_chapter(L, base, items, seen, first_on_page=(j == 0))
                                 for j, L in enumerate(pages[p - 1])):
                    b.summary_end, b.body_start = p - 1, p
                    end_found = True
                    break
                if seen is not None:
                    seen |= {norm(L.text) for L in pages[p - 1] if _matches_item(L.text, items)}
        if not end_found:
            # 장 제목을 못 찾았다. 요약을 한 쪽으로 가정하고 사람 확인 대상으로 남긴다.
            # (다음 쪽으로 늘리는 규칙을 시험했으나 본문 제목이 본문 크기인 양식에서 본문까지 삼켜서 버렸다)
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


APPLY_STATUSES = ("확인", "수정")


def apply_override(b: Boundary, o: dict, n_pages: int) -> Boundary:
    """사람이 검수 화면에서 저장한 쪽 범위로 경계를 바꾼다. 표지·목차 판정은 자동값을 유지한다."""
    has = bool(o.get("has_summary"))
    body_start = int(o.get("body_start") or (o.get("summary_end") or 0) + 1 or 1)
    body_end = int(o.get("body_end") or n_pages)
    if b.ref_start and b.ref_start[0] <= body_end:
        ref = b.ref_start
    else:
        ref = (body_end + 1, -1.0) if body_end < n_pages else None
    nb = Boundary(has_summary=has, method="manual", toc_pages=b.toc_pages, toc_items=b.toc_items,
                  cover_items=b.cover_items, has_cover=b.has_cover, ref_start=ref,
                  body_start=body_start, body_start_y=None,
                  flags=[f for f in b.flags if f not in ("end_guessed", "late_summary", "heading_divider_page",
                                                         "skipped_sparse_summary_page", "long_summary_pages")] + ["manual_boundary"])
    if has:
        nb.summary_start, nb.summary_end = int(o["summary_start"]), int(o["summary_end"])
        nb.summary_heading = b.summary_heading if b.summary_start == nb.summary_start else None
        # 사람은 쪽 번호만 준다. 요약과 본문이 같은 쪽에서 갈리고 자동 규칙도 같은 쪽을 골랐으면
        # 규칙이 찾은 쪽 안 경계(y)를 그대로 쓴다. 안 그러면 그 쪽의 본문이 요약에 섞인다 (2000390 등 4건)
        if (nb.summary_end == nb.body_start and b.summary_end == nb.summary_end and b.body_start == nb.body_start
                and b.body_start_y is not None):
            nb.summary_end_y, nb.body_start_y = b.summary_end_y, b.body_start_y
            nb.flags.append("manual_pages_auto_y")
        if b.summary_start == nb.summary_start and b.summary_start_y is not None:
            nb.summary_start_y = b.summary_start_y
    return nb
