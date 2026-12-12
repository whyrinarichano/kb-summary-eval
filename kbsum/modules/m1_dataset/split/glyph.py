"""한글 글자 깨짐 자동 교정 (정답 없이 학습).

일부 Word 2010 PDF 는 글꼴 문자 대응표 문제로 받침이 바뀐 글자가 나온다 (한→핚, 전→젂, 일→읷).
깨진 글자는 일반 한글 코드(KS X 1001 2,350자) 밖의 음절이라 자동으로 찾을 수 있다.

교정 방법:
1. 깨지지 않은 보고서 글에서 글자 1-gram, 2-gram 빈도를 센다.
2. 깨진 글자마다 같은 초성·중성에 받침만 바꾼 후보 중 앞뒤 문맥 점수가 가장 높은 것을 고른다.
3. 위 선택을 깨진 받침별로 모아 다수결로 '받침 대응표'를 만든다 (예: ㄲ→ㄴ, ㄳ→ㄹ).
4. 대응표를 모든 깨진 글자에 일괄 적용한다. 대응 결과가 일반 한글이 아니면 문맥 점수로 고른다.

사람 정정본은 학습에 쓰지 않는다. 사람 정정본은 교정 정확도 측정에만 쓴다.
한계: 깨진 결과가 우연히 정상 글자가 되는 경우(첨→천)는 찾지 못한다.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

JONG = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"
MIN_BAD = 10          # 이 개수 이상 깨진 글자가 있는 보고서를 '깨짐 보고서'로 본다


def is_ks(c: str) -> bool:
    try:
        return len(c.encode("euc_kr")) == 2
    except UnicodeEncodeError:
        return False


def is_bad(c: str) -> bool:
    return "가" <= c <= "힣" and not is_ks(c)


def _jong(c: str) -> int:
    return (ord(c) - 0xAC00) % 28


def _with_jong(c: str, j: int) -> str:
    o = ord(c) - 0xAC00
    return chr(0xAC00 + o - o % 28 + j)


def _text(r: dict) -> str:
    return (r.get("summary_text") or "") + "\n" + (r.get("body_text") or "")


def n_bad(s: str | None) -> int:
    return sum(map(is_bad, s or ""))


class GlyphFixer:
    def __init__(self, records: list[dict]):
        self.broken = {r["report_id"] for r in records if n_bad(_text(r)) >= MIN_BAD or n_bad(r.get("summary_text")) >= 3}
        self.uni: Counter = Counter()
        self.bi: Counter = Counter()
        for r in records:
            if r["report_id"] not in self.broken:
                t = _text(r)
                self.uni.update(t)
                self.bi.update(zip(t, t[1:]))
        votes: dict[int, Counter] = defaultdict(Counter)
        for r in records:
            if r["report_id"] in self.broken:
                t = _text(r)
                for i, c in enumerate(t):
                    if is_bad(c):
                        b = self._best(c, t[i - 1] if i else " ", t[i + 1] if i + 1 < len(t) else " ")
                        if b:
                            votes[_jong(c)][_jong(b)] += 1
        self.jong_map = {j: v.most_common(1)[0][0] for j, v in votes.items()}
        self.votes = {JONG[j]: {JONG[k]: n for k, n in v.most_common(3)} for j, v in votes.items()}

    def _best(self, c: str, p: str, n: str) -> str | None:
        cs = [_with_jong(c, j) for j in range(1, 28) if is_ks(_with_jong(c, j))]
        if not cs:
            return None
        return max(cs, key=lambda x: math.log(self.bi[(p, x)] + 1) + math.log(self.bi[(x, n)] + 1)
                   + 0.3 * math.log(self.uni[x] + 1))

    def fix(self, t: str | None) -> tuple[str | None, int]:
        if not t:
            return t, 0
        out, k = list(t), 0
        for i, c in enumerate(t):
            if is_bad(c):
                m = _with_jong(c, self.jong_map.get(_jong(c), _jong(c)))
                if not is_ks(m):
                    m = self._best(c, out[i - 1] if i else " ", t[i + 1] if i + 1 < len(t) else " ") or c
                if m != c:
                    out[i], k = m, k + 1
        return "".join(out), k

    def summary(self) -> dict[str, Any]:
        return {"broken_reports": sorted(self.broken), "jong_map": {JONG[a]: JONG[b] for a, b in self.jong_map.items()},
                "votes": self.votes}


def fix_records(records: list[dict]) -> dict[str, Any]:
    """깨짐 보고서의 요약·본문·자동 요약을 교정한다. 교정 글자 수를 플래그와 함께 남긴다."""
    gf = GlyphFixer(records)
    fixed = {}
    for r in records:
        if r["report_id"] not in gf.broken:
            continue
        tot = 0
        for key in ("summary_text", "summary_text_auto", "body_text"):
            if r.get(key):
                r[key], k = gf.fix(r[key])
                tot += k
        if tot:
            r.setdefault("quality_flags", []).append("glyph_fixed")
            r["glyph_fixed_chars"] = tot
            fixed[r["report_id"]] = tot
    out = gf.summary()
    out["fixed_chars"] = fixed
    return out
