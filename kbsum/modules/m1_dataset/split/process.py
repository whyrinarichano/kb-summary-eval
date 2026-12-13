"""PDF 한 건 → 정제 레코드(dict)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Optional

from kbsum.modules.m1_dataset.split.boundary import APPLY_STATUSES, SUMMARY_HEAD_RE, Boundary, apply_override, find_boundary
from kbsum.modules.m1_dataset.split.clean import (
    Classified, body_font_size, classify, fix_pua, is_chart_line, join_lines, strip_margins,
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


def _overlap(L: Line, bb: list[float]) -> float:
    ix = max(0.0, min(L.x1, bb[2]) - max(L.x0, bb[0]))
    iy = max(0.0, min(L.y1, bb[3]) - max(L.y0, bb[1]))
    return ix * iy / max(1e-6, (L.x1 - L.x0) * (L.y1 - L.y0))


_LAYOUT_DROP = {"그림 캡션", "표 캡션", "머리말·꼬리말", "표 주석", "수식 캡션"}


def _layout_filter(lines: list[Line], layout: Optional[dict], summary: bool = False) -> tuple[list[Line], set[int], dict[str, int]]:
    """레이아웃 탐지 결과로 줄을 거른다 (DLA 기반 정제).

    - 도표 상자 안의 줄은 본문에서 뺀다. 사람이 검수한 쪽은 사람 상자, 나머지 쪽은 탐지 상자(낮은 신뢰도 표 제외).
    - 캡션·주석·머리말 영역의 줄도 뺀다.
    - 본문 글·제목 영역의 줄은 '차트 조각' 규칙에 걸려도 남기도록 표시한다(force).
    - 어느 영역에도 속하지 않는 줄은 기존 규칙에 맡긴다.
    요약 구간(summary=True)은 보수적으로 다룬다. 소제목 상자형 요약은 탐지기가 통째로 표로 보기 때문에,
    요약에서는 그래프·이미지 안의 줄만 빼고 표와 캡션·주석 영역은 건드리지 않는다.
    검수 548쪽 기준: 도표 안 글자의 본문 혼입 15.7% → 2.1%, 도표 밖 글자 유지 82.7% → 81.8%.
    """
    stat: dict[str, Any] = {"figure_chars": 0, "aux_chars": 0, "rescued_lines": 0, "figures": []}
    if not layout:
        return lines, set(), stat
    human = layout.get("human") or {}
    reviewed = set(human.get("reviewed_pages", []))
    tmin = layout.get("table_min", 0.65)
    byp: dict[int, list[dict]] = {}
    for g in layout.get("regions", []):
        byp.setdefault(g["page"], []).append(g)
    hb: dict[int, list[dict]] = {}
    for b in human.get("boxes", []):
        if not (summary and b.get("type") == "표"):
            hb.setdefault(b["page"], []).append(b)
    figs: dict[str, dict] = {}

    def _fig(fid: str, page: int, bbox: list[float], typ: str, cap: str, src: str, L: Line) -> None:
        f = figs.setdefault(fid, {"fig_id": fid, "page": page, "bbox": bbox, "type": typ, "caption": cap or "", "source": src, "lines": []})
        f["lines"].append(L)
    keep, force = [], set()
    for L in lines:
        regs = [g for g in byp.get(L.page, []) if _overlap(L, g["bbox"]) >= 0.5]
        kinds = {g["kind"] for g in regs if not (g["kind"] == "표" and g["score"] < tmin)}
        if L.page in reviewed:
            hit = next((b for b in hb.get(L.page, []) if _overlap(L, b["bbox"]) >= 0.5), None)
            in_fig = hit is not None
            if hit:
                _fig(hit["fig_id"], L.page, hit["bbox"], hit.get("type") or "그래프", hit.get("label") or "", "human", L)
        else:
            ok = [g for g in regs if (g["kind"] == "그림" and (not summary or g["score"] >= 0.5))
                  or (g["kind"] == "표" and not summary and g["score"] >= tmin)]
            in_fig = bool(ok)
            if ok:
                g = max(ok, key=lambda x: x["score"])
                _fig(g["region_id"], L.page, g["bbox"], "표" if g["kind"] == "표" else "그래프", g.get("caption") or "", "dla", L)
        n = _chars(L.text)
        if in_fig:
            stat["figure_chars"] += n
        elif not summary and kinds & _LAYOUT_DROP and not kinds & {"텍스트", "제목"}:
            stat["aux_chars"] += n
        else:
            keep.append(L)
            if kinds & {"텍스트", "제목"} and (len(re.findall(r"[가-힣]", L.text)) >= 2 or len(L.text) >= 8):
                force.add(id(L))
    # 글자층이 없는 도표(이미지 차트)도 목록에 넣는다
    pages = {L.page for L in lines}
    for pno in pages:
        if pno in reviewed:
            for b in hb.get(pno, []):
                figs.setdefault(b["fig_id"], {"fig_id": b["fig_id"], "page": pno, "bbox": b["bbox"], "type": b.get("type") or "그래프",
                                              "caption": b.get("label") or "", "source": "human", "lines": []})
        else:
            for g in byp.get(pno, []):
                if (g["kind"] == "그림" and (not summary or g["score"] >= 0.5)) or (g["kind"] == "표" and not summary and g["score"] >= tmin):
                    figs.setdefault(g["region_id"], {"fig_id": g["region_id"], "page": pno, "bbox": g["bbox"],
                                                     "type": "표" if g["kind"] == "표" else "그래프", "caption": g.get("caption") or "",
                                                     "source": "dla", "lines": []})
    for f in figs.values():
        ls = sorted(f.pop("lines"), key=lambda x: (round(x.y0), x.x0))
        f["text"] = " ".join(x.text for x in ls)[:1500]
        f["text_chars"] = sum(_chars(x.text) for x in ls)
    stat["figures"] = sorted(figs.values(), key=lambda f: (f["page"], f["bbox"][1], f["bbox"][0]))
    return keep, force, stat


def _figure_block(f: dict, desc: Optional[dict], mode: str) -> str:
    """본문에 끼워 넣는 도표 메타데이터 한 줄. mode: text(글자층) / described(해석 결과 우선)."""
    head = f"[도표 {f['type']}] {f['caption']}".strip()
    if mode == "described" and desc:
        vals = "; ".join(f"{d.get('label', '')}={d.get('value', '')}" for d in (desc.get("data") or [])[:25])
        tr = "; ".join(f"{t.get('series', '')} {t.get('period', '')} {t.get('direction', '')}({t.get('start', '')}→{t.get('end', '')})" for t in (desc.get("trend") or [])[:12])
        body = " ‖ ".join(x for x in [desc.get("title") or "", desc.get("summary") or desc.get("description") or "", ("구간: " + tr) if tr else "", ("수치: " + vals) if vals else ""] if x)
        return f"{head} ‖ {body}"[:1600 if "trend" in desc else 900]      # 촘촘한 해석(0.2-dense)은 구간 정보가 있어 더 길게 둔다
    lim = 600 if f["type"] == "표" else 300
    return (f"{head} ‖ {f['text'][:lim]}" if f["text"] else head)[:lim + 120]


def _inline_figures(lines: list[Line], figures: list[dict], descs: dict, mode: str, base: float) -> tuple[list[Line], set[int]]:
    """도표 메타데이터 줄을 도표가 있던 위치(쪽, y)에 끼워 넣는다."""
    add, force = [], set()
    for f in figures:
        t = _figure_block(f, descs.get(f["fig_id"]), mode)
        L = Line(f["page"], f["bbox"][1], f["bbox"][1] + 1.0, f["bbox"][0], f["bbox"][2], base, False, t, False)
        add.append(L)
        force.add(id(L))
    out = sorted(lines + add, key=lambda x: (x.page, x.y0)) if add else lines
    return out, force


def _section(lines: list[Line], base: float, height: float, force: Optional[set[int]] = None) -> tuple[str, Classified, int]:
    c = classify(lines, base, height, force)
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


def process_pdf(path: Path, meta: dict[str, Any], override: Optional[dict] = None,
                layout: Optional[dict] = None) -> dict[str, Any]:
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
        s_lines, s_force, s_lay = _layout_filter(s_lines, layout, summary=True)
        r_lines, n_lab = _reorder_label_layout(s_lines, doc.width)
        summary_text, s_cls, k = _section(r_lines if n_lab else s_lines, base, doc.height, s_force)
        if n_lab and summary_text.count("【") >= 2:
            flags.append("summary_label_layout")
        elif n_lab:                     # 소제목이 2개 미만으로 남으면 원래 순서로 되돌린다
            summary_text, s_cls, k = _section(s_lines, base, doc.height, s_force)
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
    body_lines, b_force, b_lay = _layout_filter(body_lines, layout)
    b_lay["rescued_lines"] = len([L for L in body_lines if id(L) in b_force and is_chart_line(L, base)])
    inline = (layout or {}).get("inline") or "none"
    if layout and inline != "none":
        body_lines, f_force = _inline_figures(body_lines, b_lay["figures"], layout.get("descriptions") or {}, inline, base)
        b_force |= f_force
    body_text, b_cls, k = _section(body_lines, base, doc.height, b_force)
    if layout:
        flags.append("layout_clean")
        if inline != "none":
            flags.append(f"figures_inline_{inline}")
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
        "layout_clean": ({"body": {k2: v for k2, v in b_lay.items() if k2 != "figures"}} if layout else None),
        "figures_final": ((s_lay["figures"] if b.has_summary else []) + b_lay["figures"]) if layout else None,
        "n_removed": {"margin": n_margin, "chart_lines": len(b_cls.chart) + (len(s_cls.chart) if s_cls else 0),
                      "pua_replaced": n_pua},
        "split_method": b.method,
        "auto_boundary": auto,
        "split_version": SPLIT_VERSION,
        "quality_flags": sorted(set(flags)),
    }
