"""줄 단위 정제.

  1) 머리글·바닥글: 쪽 위아래 띠 안의 짧은 줄, 여러 쪽에 반복되는 줄을 지운다.
  2) 줄 분류: 본문 / 캡션 / 출처·주석 / 각주 / 차트 내부 텍스트.
     차트가 벡터라 축 눈금과 범례가 텍스트로 쏟아진다. 본문보다 작은 글자이거나
     숫자·기호가 대부분인 짧은 줄은 차트로 본다.
  3) 사설 영역 문자(Wingdings 불릿 등)를 표준 기호로 바꾼다.
  4) 줄을 문단으로 잇는다. 불릿·번호로 시작하는 줄, 제목 줄, 큰 세로 간격에서 끊는다.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from kbsum.modules.m1_dataset.split.extract import Doc, Line

MARGIN_RATIO = 0.075          # 위아래 7.5% 띠
REPEAT_MIN_RATIO = 0.4        # 이 비율 이상의 쪽에 같은 줄이 나오면 머리글로 본다

PUA_MAP = {
    "": "•", "": "•", "": "•", "": "•", "": "•",
    "": "•", "": "■", "": "◆", "": "▶", "": "→",
    "": "·", "": "·",
}
_PUA_RE = re.compile("[-]")

CAPTION_RE = re.compile(
    r"^[\[【<〈(]?\s*(참고\s*)?(그림|표|차트|도표|그래프|Figure|Fig\.|Table|Chart|박스|Box)\s*[\dⅠ-Ⅹ][\d\-\.]*\s*[\]】>〉)|:．.]?")
SOURCE_RE = re.compile(r"^\s*[\*※]?\s*(자료|출처|주|Source|Sources|Note|Notes)\s*\d*\s*[:：)]")
BULLET_RE = re.compile(
    r"^([■□◼◻▪▫❑❏◆◇●○◦∙•▶▷►※➢➤✓√]|[·\-–—ㅇ]\s|[①-⑳]|\d{1,2}[\.\)]\s|\(\d{1,2}\)|[가-하][\.\)]\s|"
    r"[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+[\.\s]|[\[【<〈(])")
SENT_END_RE = re.compile(r"([다음함됨임음요]|[\.!?…])\s*$")
_HANGUL = re.compile(r"[가-힣]")
_DIGITSYM = re.compile(r"[\d\s\.,%\-+()/~:年月p△▲▽▼]")


def norm(s: str) -> str:
    """비교용 문자열. 한글·영문·숫자만 남긴다."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s)


def fix_pua(text: str) -> tuple[str, int]:
    n = 0
    out = []
    for ch in text:
        if ch in PUA_MAP:
            out.append(PUA_MAP[ch]); n += 1
        elif _PUA_RE.match(ch):
            out.append("•"); n += 1
        else:
            out.append(ch)
    return "".join(out), n


def body_font_size(lines: list[Line]) -> float:
    c: Counter = Counter()
    for L in lines:
        c[L.size] += len(L.text)
    return c.most_common(1)[0][0] if c else 10.0


def strip_margins(doc: Doc) -> tuple[list[list[Line]], int]:
    """머리글·바닥글 제거. 지운 줄 수를 함께 돌려준다."""
    top = doc.height * MARGIN_RATIO
    bot = doc.height * (1 - MARGIN_RATIO)
    band_top, band_bot = doc.height * 0.15, doc.height * 0.85
    # 반복 줄: 숫자를 지운 정규화 문자열이 여러 쪽의 위/아래 띠에 반복
    rep: Counter = Counter()
    for lines in doc.pages[1:]:
        seen = set()
        for L in lines:
            if L.y0 < band_top or L.y1 > band_bot:
                k = re.sub(r"\d", "", norm(L.text))
                if k and k not in seen:
                    rep[k] += 1; seen.add(k)
    n_body = max(1, doc.n_pages - 1)
    repeated = {k for k, v in rep.items() if v >= max(3, REPEAT_MIN_RATIO * n_body)}
    out, removed = [], 0
    for i, lines in enumerate(doc.pages):
        keep = []
        for L in lines:
            in_margin = L.y1 < top or L.y0 > bot
            if i > 0 and in_margin and len(L.text) <= 60:
                removed += 1; continue
            if i > 0 and (L.y0 < band_top or L.y1 > band_bot) and re.sub(r"\d", "", norm(L.text)) in repeated:
                removed += 1; continue
            if re.fullmatch(r"[-–\s]*\d{1,3}[-–\s]*", L.text) and (L.y0 > band_bot or L.y1 < band_top):
                removed += 1; continue
            keep.append(L)
        out.append(keep)
    return out, removed


@dataclass
class Classified:
    text: list[Line] = field(default_factory=list)
    captions: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    footnotes: list[str] = field(default_factory=list)
    chart: list[str] = field(default_factory=list)


def is_chart_line(L: Line, base: float) -> bool:
    t = L.text
    if t.startswith("※") and len(_HANGUL.findall(t)) >= 4:
        return False                                 # ※ 참고 문장은 본문이다
    if len(_HANGUL.findall(t)) <= 1 and len(t) <= 60 and not re.search(r"[A-Za-z]{4,}", t):
        return True                                  # 숫자·기호·단위만 있는 줄
    ds = len(_DIGITSYM.findall(t)) / max(1, len(t))
    if ds >= 0.6 and len(t) <= 80:
        return True
    if L.size < base * 0.86 and not SENT_END_RE.search(t) and len(t) <= 40:
        return True                                  # 본문보다 작은 짧은 조각(범례·축 이름)
    return False


def classify(lines: list[Line], base: float, page_height: float, force_text: set[int] | None = None) -> Classified:
    """force_text: 레이아웃 탐지가 본문 글 영역으로 본 줄(id). 차트 조각 규칙에 걸려도 본문으로 남긴다."""
    c = Classified()
    for L in lines:
        t = L.text
        if t.startswith("[도표 ") and force_text and id(L) in force_text:
            c.text.append(L)
        elif CAPTION_RE.match(t):
            c.captions.append(t)
        elif SOURCE_RE.match(t):
            c.sources.append(t)
        elif (L.size <= base * 0.82 and L.y0 > page_height * 0.6 and re.match(r"^\s*(\d{1,2}|\*{1,3})\s*\S", t)
              and len(_HANGUL.findall(t)) + len(re.findall(r"[A-Za-z]", t)) >= 8):
            c.footnotes.append(t)
        elif L.size <= base * 0.82 and L.y0 > page_height * 0.6 and c.footnotes and c.footnotes[-1] and SENT_END_RE.search(t) is None and not BULLET_RE.match(t):
            c.footnotes[-1] += " " + t                # 각주 둘째 줄
        elif is_chart_line(L, base) and not (force_text and id(L) in force_text):
            c.chart.append(t)
        else:
            c.text.append(L)
    return c


def is_heading(L: Line, base: float) -> bool:
    return (L.size >= base + 1.5) or (L.bold and len(L.text) <= 50 and not SENT_END_RE.search(L.text))


def join_lines(lines: list[Line], base: float) -> str:
    """줄을 문단으로 잇는다."""
    paras: list[str] = []
    prev: Line | None = None
    for L in lines:
        t = L.text
        new_para = (
            prev is None
            or L.page != prev.page and BULLET_RE.match(t) is not None
            or BULLET_RE.match(t) is not None
            or prev.text.startswith("[도표 ")          # 끼워 넣은 도표 메타데이터 줄 다음은 새 문단
            or is_heading(L, base) or is_heading(prev, base)
            or (L.page == prev.page and L.y0 - prev.y1 > max(L.y1 - L.y0, 6) * 1.1)
        )
        if new_para:
            paras.append(t)
        else:
            last = paras[-1]
            if prev.raw_end_space or not (_HANGUL.match(last[-1:]) and _HANGUL.match(t[:1])):
                paras[-1] = last + " " + t
            else:
                # 한글-한글 경계에서 원문 줄에 공백이 없었다 → 단어 중간 줄바꿈으로 본다
                paras[-1] = last + t
        prev = L
    text = "\n".join(re.sub(r"[ \t]+", " ", p).strip() for p in paras)
    return text
