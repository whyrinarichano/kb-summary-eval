"""PDF 한 건 → 정제 레코드(dict)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Optional

from kbsum.modules.m1_dataset.split.boundary import APPLY_STATUSES, SUMMARY_HEAD_RE, Boundary, apply_override, find_boundary
from kbsum.modules.m1_dataset.split.clean import (
    Classified, body_font_size, classify, fix_pua, join_lines, strip_margins,
)
from kbsum.modules.m1_dataset.split.extract import Line, extract

SPLIT_VERSION = "0.3"


def series_of(title: str, file_name: str = "") -> str:
    t = f"{title} {file_name}"
    if "지식비타민" in t:
        return "지식비타민"
    if "상업용" in t and "리뷰" in t:
        return "상업용부동산리뷰"
    if re.search(r"(주택|부동산)\s*시장\s*리뷰", t):
        return "주택·부동산시장리뷰"
    if "FOCUS ISSUE" in t.upper():
        return "FOCUS ISSUE"
    if "CEO" in t.upper() and "MEMO" in t.upper():
        return "CEO MEMO"
    if "경영메모" in t:
        return "KB경영메모"
    return "일반"


def _chars(s: Optional[str]) -> int:
    return len(re.sub(r"\s", "", s or ""))


def _select(pages: list[list[Line]], start: tuple[int, float], end: tuple[int, float]) -> list[Line]:
    """(쪽, y) 구간 [start, end) 의 줄."""
    out = []
    for p in range(start[0], min(end[0], len(pages)) + 1):
        for L in pages[p - 1]:
            if (p, L.y0) >= start and (p, L.y0) < end:
                out.append(L)
    return out


def _section(lines: list[Line], base: float, height: float) -> tuple[str, Classified, int]:
    c = classify(lines, base, height)
    text = join_lines(c.text, base)
    text, n_pua = fix_pua(text)
    return text, c, n_pua


_BULLET_START = re.compile(r"^\s*[■□◼❑▪●○◦∙•◆◇▶·\-–ㅇ\[【(<]")


def _drop_trailing_chart_titles(text: str, cls: Classified) -> str:
    """요약 쪽 맨 아래 차트 제목(불릿·문장 끝 없음, 짧음)을 떼어 캡션으로 옮긴다."""
    paras = text.split("\n")
    while paras:
        last = paras[-1].strip()
        if last and len(last) <= 80 and not _BULLET_START.match(last) and not re.search(r"[다음함됨임\.]\s*$", last):
            cls.captions.append(last)
            paras.pop()
        else:
            break
    return "\n".join(paras)


def _spacing_lost(text: str) -> bool:
    hangul = len(re.findall(r"[가-힣]", text))
    spaces = text.count(" ")
    return hangul > 200 and spaces / hangul < 0.08


def _reorder_label_layout(lines: list[Line], width: float) -> tuple[list[Line], int]:
    """요약 쪽 '왼쪽 소제목 상자 + 오른쪽 항목' 구조를 '【소제목】 → 항목' 순서로 다시 묶는다.

    PDF 글자층은 y 좌표 순이라 왼쪽 소제목 글자가 오른쪽 문장 사이에 끼어든다.
    쪽마다 왼쪽 짧은 줄(소제목)과 오른쪽 줄(항목)을 나누고, 오른쪽 줄 사이의 큰 간격(소제목 수 - 1개)을
    구역 경계로 본다. 소제목 중심이 구역 밖이면 가장 가까운 구역에 붙인다.
    """
    out: list[Line] = []
    n_lab = 0
    for pno in sorted({L.page for L in lines}):
        pg = [L for L in lines if L.page == pno]
        left = [L for L in pg if L.x1 < 0.30 * width and len(L.text) <= 25 and not _BULLET_START.match(L.text)]
        right = [L for L in pg if L.x0 > 0.22 * width and L not in left]
        if len(left) < 2 or len(right) < 2 or len(left) > len(right):
            out += pg
            continue
        labels: list[list[Line]] = []
        for L in sorted(left, key=lambda x: x.y0):
            if labels and L.y0 - labels[-1][-1].y1 < max(L.y1 - L.y0, 6) * 1.5:
                labels[-1].append(L)
            else:
                labels.append([L])
        right.sort(key=lambda x: x.y0)
        gaps = sorted(range(1, len(right)), key=lambda i: right[i].y0 - right[i - 1].y1, reverse=True)
        cuts = sorted(gaps[:len(labels) - 1])
        groups = [right[a:b] for a, b in zip([0] + cuts, cuts + [len(right)])]
        # 오탐 방지: 소제목 2~8개, 소제목이 문장으로 끝나지 않음, 구역 대부분이 불릿으로 시작
        if not (2 <= len(labels) <= 8) \
                or any(re.search(r"(다|음|함|됨|임|\.|자료)\s*$", " ".join(x.text for x in lab)) for lab in labels) \
                or sum(bool(_BULLET_START.match(g[0].text)) for g in groups) < 0.6 * len(groups):
            out += pg
            continue
        assign: dict[int, list[str]] = {}
        for lab in labels:
            cy = (lab[0].y0 + lab[-1].y1) / 2
            gi = min(range(len(groups)), key=lambda i: 0 if groups[i][0].y0 - 4 <= cy <= groups[i][-1].y1 + 4
                     else min(abs(cy - groups[i][0].y0), abs(cy - groups[i][-1].y1)))
            t = lab[0].text
            for prev, x in zip(lab, lab[1:]):       # 한글-한글 줄바꿈에 원문 공백이 없으면 단어 중간으로 본다
                t += ("" if not prev.raw_end_space and re.match(r"[가-힣]", t[-1:]) and re.match(r"[가-힣]", x.text[:1]) else " ") + x.text
            assign.setdefault(gi, []).append(t)
        rest = [L for L in pg if L not in left and L not in right]
        out += rest
        for i, g in enumerate(groups):
            if i in assign:
                h = g[0]
                out.append(Line(pno, h.y0 - 0.01, h.y0 - 0.005, h.x0, h.x1, h.size, True,
                                "【" + " · ".join(assign[i]) + "】", False))
                n_lab += len(assign[i])
            out += g
    return out, n_lab


def process_pdf(path: Path, meta: dict[str, Any], override: Optional[dict] = None) -> dict[str, Any]:
    doc = extract(path)
    pages, n_margin = strip_margins(doc)
    base = body_font_size([L for pg in pages[1:] for L in pg]) if len(pages) > 1 else 10.0
    b: Boundary = find_boundary(pages, base)
    n = doc.n_pages
    auto = {"method": b.method, "has_summary": b.has_summary, "summary_start": b.summary_start, "summary_end": b.summary_end,
            "body_start": b.pre_body_start or b.body_start,
            "body_end": (b.ref_start[0] if b.ref_start else n)}
    if override and override.get("status") in APPLY_STATUSES:
        b = apply_override(b, override, n)
    END = (n + 1, 0.0)
    ref = b.ref_start or END
    flags = list(b.flags)

    cover_text = "\n".join(L.text for L in pages[0]) if (pages and b.has_cover) else ""
    summary_text = None
    s_cls = None
    n_pua = 0
    if b.has_summary:
        s_start = (b.summary_start, b.summary_start_y if b.summary_start_y is not None else -1.0)
        s_end = (b.summary_end, b.summary_end_y) if b.summary_end_y is not None else (b.summary_end + 1, -1.0)
        s_lines = [L for L in _select(pages, s_start, s_end) if L.text != b.summary_heading]
        if b.method == "manual":       # 사람이 쪽만 지정한 경우, 첫머리의 요약 제목 줄을 뺀다
            s_lines = [L for i, L in enumerate(s_lines) if not (i < 3 and len(L.text) <= 40 and SUMMARY_HEAD_RE.search(L.text))]
        r_lines, n_lab = _reorder_label_layout(s_lines, doc.width)
        summary_text, s_cls, k = _section(r_lines if n_lab else s_lines, base, doc.height)
        if n_lab and summary_text.count("【") >= 2:
            flags.append("summary_label_layout")
        elif n_lab:                     # 소제목이 2개 미만으로 남으면 원래 순서로 되돌린다
            summary_text, s_cls, k = _section(s_lines, base, doc.height)
        n_pua += k
        summary_text = _drop_trailing_chart_titles(summary_text, s_cls)
    body_start = (b.body_start, b.body_start_y if b.body_start_y is not None else -1.0)
    body_lines = [L for L in _select(pages, body_start, ref) if L.page not in b.toc_pages]
    if b.method == "manual" and b.has_summary and b.body_start_y is None:   # 본문 범위가 요약 쪽과 겹치면 요약 쪽은 뺀다
        body_lines = [L for L in body_lines if not (b.summary_start <= L.page <= b.summary_end)]
    if b.pre_body_start and b.summary_start and b.pre_body_start < b.summary_start:
        pre = [L for L in _select(pages, (b.pre_body_start, -1.0), (b.summary_start, -1.0))
               if L.page not in b.toc_pages]
        body_lines = pre + body_lines
    body_text, b_cls, k = _section(body_lines, base, doc.height)
    n_pua += k
    references_text = None
    if b.ref_start:
        references_text = "\n".join(L.text for L in _select(pages, b.ref_start, END))

    sc, bc = _chars(summary_text), _chars(body_text)
    ratio = round(sc / bc, 4) if (sc and bc) else None
    if not b.has_summary:
        flags.append("no_summary")
    if b.has_summary and sc < 200:
        flags.append("short_summary")
    if ratio is not None and (ratio < 0.03 or ratio > 0.5):
        flags.append("ratio_outlier")
    if _spacing_lost(body_text):
        flags.append("spacing_lost")
    if n and _chars(body_text) / n < 150:
        flags.append("low_text")
    # 구버전 PDF의 글꼴 매핑 오류로 한글이 다른 음절로 찍히는 경우 (예: 불거짂, 원활핚, 갂)
    if len(re.findall(r"[짂핚갂읶굮젂앆겫룏쳒]", (summary_text or "") + body_text)) >= 5:
        flags.append("broken_glyphs")
    if "PowerPoint" in doc.creator:
        flags.append("from_powerpoint")
    if (meta.get("n_pdf_attachments") or 0) > 1:
        flags.append("multi_pdf_attachment")
    if meta.get("separate_summary_pdf"):
        flags.append("separate_summary_pdf")

    data = path.read_bytes()
    return {
        "report_id": meta.get("report_id"),
        "title": meta.get("title"),
        "category": meta.get("category"),
        "series": series_of(meta.get("title", ""), meta.get("file_name", "") + " " + "\n".join(
            L.text for L in pages[0][:3]) if pages else ""),
        "pub_date": meta.get("date"),
        "author": meta.get("author"),
        "url": meta.get("url"),
        "pdf_path": meta.get("pdf_rel") or path.name,
        "pdf_md5": hashlib.md5(data).hexdigest(),
        "separate_summary_pdf": meta.get("separate_summary_pdf"),
        "n_pages": n,
        "pdf_creator": doc.creator,
        "body_font_size": base,
        "web_toc": meta.get("web_toc"),
        "cover_text": cover_text,
        "toc_pages": b.toc_pages,
        "toc_items": b.toc_items,
        "has_summary": b.has_summary,
        "summary_heading": b.summary_heading,
        "summary_page_start": b.summary_start,
        "summary_page_end": b.summary_end,
        "summary_text": summary_text,
        "summary_chars": sc,
        "body_page_start": b.pre_body_start or b.body_start,
        "body_page_end": ((b.ref_start[0] - 1 if b.ref_start[1] < 0 else b.ref_start[0]) if b.ref_start else n),
        "body_text": body_text,
        "body_chars": bc,
        "compression_ratio": ratio,
        "captions": (s_cls.captions if s_cls else []) + b_cls.captions,
        "sources": b_cls.sources,
        "footnotes": b_cls.footnotes,
        "references_text": references_text,
        "n_figures": sum(1 for c in b_cls.captions if re.search(r"그림|Figure|Fig|차트|그래프|Chart", c)),
        "n_tables": sum(1 for c in b_cls.captions if re.search(r"표|Table", c)),
        "n_removed": {"margin": n_margin, "chart_lines": len(b_cls.chart) + (len(s_cls.chart) if s_cls else 0),
                      "pua_replaced": n_pua},
        "split_method": b.method,
        "auto_boundary": auto,
        "split_version": SPLIT_VERSION,
        "quality_flags": sorted(set(flags)),
    }
