"""정제 결과 자동 점검: 요약 있는 보고서에서 사람이 볼 것만 고른다.

기준값은 313건 분포의 꼬리(대략 상·하위 5%)와 분리 단계의 품질 플래그에서 정했다.
"""
from __future__ import annotations

import re
from typing import Any

_NOISE = re.compile(r"^(\d{1,3}|-\s*\d+\s*-|[ivx]+)$|KB\s*금융지주\s*경영연구소|www\.|https?://|^자료\s*:|^출처\s*:|^\(?단위", re.I)
_NUM = re.compile(r"\d+\.\d+|\d{2,}")


def _lines(t: str | None) -> list[str]:
    return [ln.strip() for ln in (t or "").splitlines() if ln.strip()]


def _nows(s: str) -> str:
    return re.sub(r"\s+", "", s)


def metrics(rec: dict) -> dict[str, Any]:
    S, B = _lines(rec.get("summary_text")), _lines(rec.get("body_text"))
    body = _nows(rec.get("body_text") or "")
    long_s = [ln for ln in S if len(ln) >= 20]
    sn = set(_NUM.findall(rec.get("summary_text") or ""))
    return {"dup": sum(_nows(ln) in body for ln in long_s) / max(1, len(long_s)),
            "numrep": len(sn & set(_NUM.findall(rec.get("body_text") or ""))) / len(sn) if sn else None,
            "noise_body": sum(bool(_NOISE.search(ln)) for ln in B) / max(1, len(B)),
            "summary_chars": rec.get("summary_chars") or 0, "compression_ratio": rec.get("compression_ratio") or 0}


def reasons(rec: dict) -> list[str]:
    m, f, out = metrics(rec), rec.get("quality_flags") or [], []
    if m["dup"] >= 0.2:
        out.append(f"요약 문장 본문 중복 {m['dup']:.0%}")
    if m["numrep"] is not None and m["numrep"] < 0.5:
        out.append(f"요약 수치 본문 재등장 {m['numrep']:.0%}")
    if m["summary_chars"] < 300:
        out.append(f"요약 짧음 {m['summary_chars']}자")
    if m["compression_ratio"] >= 0.45:
        out.append(f"압축률 높음 {m['compression_ratio']:.2f}")
    if "broken_glyphs" in f:
        out.append("글자 깨짐")
    if "spacing_lost" in f:
        out.append("띄어쓰기 소실")
    if m["noise_body"] >= 0.01:
        out.append(f"본문 잡음 줄 {m['noise_body']:.1%}")
    return out


# ── 보고서 한 건의 문제 위치 진단 (/qc 화면용) ─────────────────────────────
_SPACING = re.compile(r"[가-힣]{22,}")                     # 띄어쓰기 없이 한글만 22자 이상
_GLYPH = re.compile(r"[-�]|(?:^|\s)[0a](?=\s?[가-힣])|\(호\d\)")   # 사용자 영역 글자, 0/a 로 바뀐 글머리표


def _c(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def page_breakdown(pdf, rec: dict) -> dict[str, Any]:
    """요약·본문 쪽마다 PDF 글자 수와, 정제가 남긴 것 / 지운 것(머리말·꼬리말, 도표 조각, 캡션, 출처, 각주)."""
    from kbsum.modules.m1_dataset.split.clean import body_font_size, classify, strip_margins
    from kbsum.modules.m1_dataset.split.extract import extract
    doc = extract(pdf)
    kept_pages, _ = strip_margins(doc)
    base = body_font_size([L for pg in kept_pages for L in pg])
    ss, se = rec.get("summary_page_start"), rec.get("summary_page_end")
    bs, be = rec.get("body_page_start"), rec.get("body_page_end")
    rows = []
    for p in range(1, doc.n_pages + 1):
        part = "요약" if ss and ss <= p <= se else "본문" if bs and bs <= p <= (be or doc.n_pages) else "제외"
        raw = doc.pages[p - 1]
        kept = kept_pages[p - 1]
        c = classify(kept, base, doc.height)
        margin = [L.text for L in raw if L not in kept]
        text = [L.text for L in c.text]
        rows.append({"page": p, "part": part, "pdf_chars": sum(_c(L.text) for L in raw),
                     "kept_chars": sum(_c(t) for t in text),
                     "removed": {"머리말·꼬리말": margin, "도표 조각": c.chart, "캡션": c.captions, "출처·주": c.sources, "각주": c.footnotes},
                     "spacing_lines": [t for t in text if _SPACING.search(t)][:8],
                     "glyph_lines": [t for t in text if _GLYPH.search(t)][:8]})
    for r in rows:
        r["removed_chars"] = {k: sum(_c(t) for t in v) for k, v in r["removed"].items()}
        r["kept_rate"] = round(r["kept_chars"] / r["pdf_chars"], 3) if r["pdf_chars"] else None
    # 요약 문장 중 본문에 그대로 있는 것
    body = _nows(rec.get("body_text") or "")
    dup = [ln for ln in _lines(rec.get("summary_text")) if len(ln) >= 20 and _nows(ln) in body][:20]
    sn = sorted(set(_NUM.findall(rec.get("summary_text") or "")) - set(_NUM.findall(rec.get("body_text") or "")))
    return {"pages": rows, "dup_lines": dup, "summary_nums_not_in_body": sn[:40]}
