"""PDF에서 쪽별 줄을 뽑는다. 줄마다 좌표·글자 크기·굵기를 남긴다."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class Line:
    page: int          # 1부터
    y0: float
    y1: float
    x0: float
    x1: float
    size: float        # 줄에서 가장 긴 span 의 글자 크기
    bold: bool
    text: str          # 원문 (NFC)
    raw_end_space: bool  # 원문 줄이 공백으로 끝났는가 (줄 잇기 판단용)


@dataclass
class Doc:
    path: Path
    n_pages: int
    width: float
    height: float
    creator: str
    pages: list[list[Line]]


def _line_from(spans: list[dict], page: int) -> Line | None:
    main0 = max(spans, key=lambda s: len(s["text"].strip()))
    # 각주 위첨자: 본 글자보다 25% 이상 작은 숫자만 있는 span 은 버린다 (예: "활용 중1")
    spans = [s for s in spans if not (s["text"].strip().isdigit() and s["size"] < main0["size"] * 0.75
                                       and s is not main0)]
    raw = "".join(s["text"] for s in spans)
    from kbsum.modules.m1_dataset.split.clean import fix_pua
    text, _ = fix_pua(unicodedata.normalize("NFC", raw))
    text = text.strip()
    if not text:
        return None
    main = max(spans, key=lambda s: len(s["text"].strip()))
    x0 = min(s["bbox"][0] for s in spans)
    x1 = max(s["bbox"][2] for s in spans)
    y0 = min(s["bbox"][1] for s in spans)
    y1 = max(s["bbox"][3] for s in spans)
    bold = bool(main["flags"] & 16) or "Bold" in main.get("font", "")
    return Line(page, y0, y1, x0, x1, round(main["size"], 1), bold, text, raw.endswith((" ", "　")))


def extract(path: Path) -> Doc:
    d = pymupdf.open(path)
    pages: list[list[Line]] = []
    for i, pg in enumerate(d):
        lines: list[Line] = []
        for b in pg.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                spans = [s for s in ln["spans"] if s["text"]]
                if spans:
                    L = _line_from(spans, i + 1)
                    if L:
                        lines.append(L)
        # 읽기 순서: y(3pt 단위로 묶음) → x
        lines.sort(key=lambda L: (round(L.y0 / 3), L.x0))
        pages.append(lines)
    r = d[0].rect if len(d) else pymupdf.Rect(0, 0, 595, 842)
    return Doc(path, len(d), r.width, r.height, (d.metadata or {}).get("creator", "") or "", pages)
