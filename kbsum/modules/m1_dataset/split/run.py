"""분리·정제 실행.

  1) 수집 결과(list.jsonl, reports.jsonl, pdf/)에서 대상 보고서를 고른다.
     ids 로 직접 주거나, sample 로 층화 추출한다(시리즈 × 시기, 칸마다 돌아가며 뽑음).
  2) 보고서마다 process_pdf 로 요약/본문을 나눈다.
  3) 저장: reports/{report_id}.json, dataset.json(전체 목록), review.csv(사람 검수표),
     stats.json(분리 방법·플래그·길이 분포).
"""

from __future__ import annotations

import csv
import json
import re
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tqdm import tqdm

from kbsum.core.io.jsonl import read_jsonl, write_json
from kbsum.core.logging import get_logger
from kbsum.modules.m1_dataset.split.config import SplitConfig, split_config_from_file
from kbsum.modules.m1_dataset.split.process import SPLIT_VERSION, process_pdf, series_of

log = get_logger("m1.split")


def era_of(date: str) -> str:
    y = int((date or "0000")[:4] or 0)
    if y <= 2018:
        return "2015-2018"
    if y <= 2022:
        return "2019-2022"
    if y <= 2024:
        return "2023-2024"
    return "2025-2026"


def load_catalog(reports_dir: Path) -> dict[str, dict[str, Any]]:
    """목록·상세·PDF 경로를 합친 보고서 카탈로그."""
    cat: dict[str, dict[str, Any]] = {}
    lp = reports_dir / "list.jsonl"
    if lp.exists():
        for d in read_jsonl(lp):
            cat[d["report_id"]] = dict(d)
    rp = reports_dir / "reports.jsonl"
    if rp.exists():
        for d in read_jsonl(rp):
            cat.setdefault(d["report_id"], {}).update(d)
    for rid, d in cat.items():
        atts = [a for a in (d.get("attachments") or []) if (a.get("path") or "").lower().endswith(".pdf")]
        # 본편: 이름에 '요약'이 없는 PDF 중 가장 큰 것. 별도 요약본 PDF는 따로 기록한다
        main = sorted([a for a in atts if "요약" not in a.get("file_name", "")] or atts,
                      key=lambda a: -(a.get("bytes") or 0))
        summ = [a for a in atts if "요약" in a.get("file_name", "")]
        if main:
            d["pdf_abs"] = str(reports_dir / main[0]["path"])
            d["pdf_rel"] = main[0]["path"]
            d["file_name"] = main[0].get("file_name", "")
        else:
            pdfs = sorted((reports_dir / "pdf").glob(f"{rid}_*.pdf"))
            d["pdf_abs"] = str(pdfs[0]) if pdfs else None
            d["pdf_rel"] = f"pdf/{pdfs[0].name}" if pdfs else None
            d["file_name"] = ""
        d["n_pdf_attachments"] = len(atts)
        d["separate_summary_pdf"] = summ[0]["path"] if (summ and main and summ[0] is not main[0]) else None
        d["series"] = series_of(d.get("title", ""), d["file_name"])
        d["era"] = era_of(d.get("date", ""))
    return cat


def stratified_sample(cat: dict[str, dict], n: int, seed: int, exclude: set[str]) -> list[str]:
    """시리즈 × 시기 칸을 돌아가며 한 건씩 뽑는다. 드문 유형도 표본에 들어오게 하려는 것이다."""
    rng = random.Random(seed)
    groups: dict[tuple, list[str]] = defaultdict(list)
    for rid, d in cat.items():
        if rid in exclude or not d.get("pdf_abs"):
            continue
        groups[(d["series"], d["era"])].append(rid)
    for g in groups.values():
        rng.shuffle(g)
    keys = sorted(groups)
    rng.shuffle(keys)
    out: list[str] = []
    while len(out) < n and any(groups[k] for k in keys):
        for k in keys:
            if groups[k] and len(out) < n:
                out.append(groups[k].pop())
    return out


def _review_row(r: dict) -> dict:
    s = (r.get("summary_text") or "").replace("\n", " / ")
    b = (r.get("body_text") or "").replace("\n", " / ")
    return {
        "report_id": r["report_id"], "pub_date": r.get("pub_date"), "series": r["series"],
        "title": r.get("title"), "n_pages": r["n_pages"], "has_summary": r["has_summary"],
        "split_method": r["split_method"], "summary_heading": r.get("summary_heading"),
        "summary_pages": f'{r.get("summary_page_start")}-{r.get("summary_page_end")}' if r["has_summary"] else "",
        "body_page_start": r.get("body_page_start"), "summary_chars": r["summary_chars"],
        "body_chars": r["body_chars"], "compression_ratio": r.get("compression_ratio"),
        "quality_flags": ";".join(r["quality_flags"]),
        "summary_head": s[:80], "summary_tail": s[-80:], "body_head": b[:80],
        # 사람이 채우는 칸
        "boundary_correct": "", "text_ok": "", "note": "",
    }


def _stats(records: list[dict]) -> dict:
    ss = [r for r in records if r["has_summary"]]
    ratio = [r["compression_ratio"] for r in ss if r.get("compression_ratio")]
    sc = [r["summary_chars"] for r in ss]
    return {
        "split_version": SPLIT_VERSION,
        "n": len(records),
        "has_summary": len(ss),
        "split_method": dict(Counter(r["split_method"] for r in records)),
        "quality_flags": dict(Counter(f for r in records for f in r["quality_flags"])),
        "manual_boundary": sum(1 for r in records if r["split_method"] == "manual"),
        "figures": dict(Counter(f["type"] for r in records for f in r.get("figures", []))),
        "series": dict(Counter(r["series"] for r in records)),
        "summary_chars": {"min": min(sc), "median": statistics.median(sc), "max": max(sc)} if sc else None,
        "compression_ratio": {"min": min(ratio), "median": statistics.median(ratio), "max": max(ratio)} if ratio else None,
    }


def _load_opt(p) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if (p and p.exists()) else {}


# 자동 규칙이 덜 확실한 경우. 검수 화면의 '우선 검수' 목록이 된다
REVIEW_FLAGS = {
    "end_guessed": "요약 끝을 추정", "heading_variant": "'개요' 제목으로 요약 판정",
    "no_heading": "제목 없이 목차 반복으로 판정", "lead_box": "1쪽 상자 요약", "multi_page_summary": "여러 쪽 요약",
    "in_page_split": "같은 쪽에서 요약·본문 분할", "skipped_sparse_summary_page": "요약 쪽 후보 건너뜀",
    "long_summary_pages": "요약 5쪽 이상", "separate_summary_pdf": "요약이 별도 PDF", "multi_pdf_attachment": "PDF 여러 개",
    "ratio_outlier": "요약/본문 비율 이상", "short_summary": "요약이 짧음",
    "unheaded_lead": "제목 없는 첫 쪽 불릿을 요약으로 판정", "summary_continued": "요약이 다음 쪽으로 이어짐",
}
SUMMARY_SERIES = ("일반", "주택·부동산시장리뷰", "지식비타민", "상업용부동산리뷰")


def review_reasons(rec: dict) -> list[str]:
    if "manual_boundary" in rec.get("quality_flags", []):
        return []
    out = [REVIEW_FLAGS[f] for f in rec.get("quality_flags", []) if f in REVIEW_FLAGS]
    if not rec.get("has_summary") and rec.get("series") in SUMMARY_SERIES:
        out.append("요약 없음 판정 (이 시리즈는 보통 요약 있음)")
    return out


def attach_figures(rec: dict, figs: dict, desc: dict) -> None:
    """사람이 표시한 상자와 해석 결과를 레코드에 붙인다. 쪽 번호로 요약/본문/기타를 가른다."""
    out = []
    for b in figs.get(rec["report_id"], {}).get("boxes", []):
        pg = b["page"]
        if rec["has_summary"] and rec["summary_page_start"] and rec["summary_page_start"] <= pg <= rec["summary_page_end"]:
            part = "summary"
        elif rec.get("body_page_start") and rec["body_page_start"] <= pg <= (rec.get("body_page_end") or rec["n_pages"]):
            part = "body"
        else:
            part = "other"
        out.append({**b, "part": part, "description": desc.get(b["fig_id"])})
    rec["figures"] = out
    rec["figures_reviewed_pages"] = figs.get(rec["report_id"], {}).get("reviewed_pages", [])


def agreement(records: list[dict], overrides: dict) -> dict:
    """사람이 검수한 보고서에서 자동 규칙의 쪽 단위 일치도. 규칙을 고칠 때마다 이 숫자로 확인한다."""
    keys = [("has_summary", "has_summary"), ("summary_start", "summary_start"), ("summary_end", "summary_end"),
            ("body_start", "body_start"), ("body_end", "body_end")]
    rows, miss = [], []
    for r in records:
        o, a = overrides.get(r["report_id"]), r.get("auto_boundary")
        if not o or o.get("status") not in ("확인", "수정") or not a:
            continue
        diff = [k for k, h in keys if (a.get(k) if k != "has_summary" else bool(a.get(k))) != (o.get(h) if h != "has_summary" else bool(o.get(h)))]
        rows.append(diff)
        if diff:
            miss.append({"report_id": r["report_id"], "series": r["series"], "diff": diff,
                         "auto": {k: a.get(k) for k, _ in keys}, "human": {k: o.get(h) for k, h in keys}})
    n = len(rows)
    return {"n_labeled": n, "exact": sum(1 for d in rows if not d), "exact_rate": round(sum(1 for d in rows if not d) / n, 4) if n else None,
            "by_field": {k: sum(1 for d in rows if k not in d) for k, _ in keys}, "mismatches": miss}


def apply_summary_fix(rec: dict, q: dict | None) -> None:
    """정제 확인(/qc)에서 사람이 넣은 요약 정정본으로 요약 텍스트를 바꾼다. 앞의 '[요약]' 표시는 뗀다."""
    fix = re.sub(r"^\s*\[요약\]\s*", "", (q or {}).get("summary_fix") or "").strip()
    if not fix or not rec.get("has_summary"):
        return
    rec["summary_text_auto"] = rec.get("summary_text")
    rec["summary_text"] = fix
    rec["summary_chars"] = len(re.sub(r"\s", "", fix))
    bc = rec.get("body_chars") or 0
    rec["compression_ratio"] = round(rec["summary_chars"] / bc, 4) if bc else None
    rec.setdefault("quality_flags", []).append("manual_summary_text")


def run_split(cfg: SplitConfig) -> int:
    cat = load_catalog(cfg.reports_dir)
    overrides, figs, desc = _load_opt(cfg.overrides), _load_opt(cfg.figures), _load_opt(cfg.figure_descriptions)
    qc = _load_opt(cfg.overrides.parent / "qc.json") if cfg.overrides else {}
    lay = _load_opt(cfg.layout)
    if lay:
        log.info("레이아웃 탐지 결과 %d건으로 DLA 기반 정제를 적용합니다", len(lay))
    if any(v.get("summary_fix") for v in qc.values()):
        log.info("요약 정정본 %d건을 적용합니다 (qc.json)", sum(1 for v in qc.values() if v.get("summary_fix")))
    if overrides:
        log.info("경계 검수 결과 %d건을 덮어쓰기 규칙으로 적용합니다", sum(1 for v in overrides.values() if v.get("status") in ("확인", "수정")))
    if cfg.ids == ["all"]:
        ids = sorted(cat)
    elif cfg.ids:
        ids = cfg.ids
    else:
        excl: set[str] = set()
        for p in cfg.sample.exclude:
            excl |= {r["report_id"] for r in json.loads(p.read_text(encoding="utf-8"))}
        ids = stratified_sample(cat, cfg.sample.n, cfg.sample.seed, excl)
    missing = [i for i in ids if not cat.get(i, {}).get("pdf_abs")]
    if missing:
        log.warning("PDF가 없는 보고서 %d건은 건너뜁니다: %s", len(missing), missing)
    records, errors = [], []
    for rid in tqdm([i for i in ids if i not in missing], desc="분리", unit="건"):
        meta = cat[rid]
        try:
            rec = process_pdf(Path(meta["pdf_abs"]), meta, overrides.get(rid),
                              {"regions": lay[rid], "human": figs.get(rid), "table_min": cfg.layout_table_min_score,
                               "inline": cfg.inline_figures, "descriptions": desc} if rid in lay else None)
            attach_figures(rec, figs, desc)
            apply_summary_fix(rec, qc.get(rid))
        except Exception as e:
            log.warning("분리 실패 %s: %s", rid, e)
            errors.append({"report_id": rid, "error": str(e)})
            continue
        rec["review_reasons"] = review_reasons(rec)
        records.append(rec)
        if cfg.write_individual:
            write_json(cfg.out / "reports" / f"{rid}.json", rec)
    from kbsum.modules.m1_dataset.split.glyph import fix_records
    glyph = fix_records(records)                                   # 한글 받침 깨짐 자동 교정 (정답 없이 학습)
    if glyph["fixed_chars"]:
        log.info("글자 깨짐 교정 %d건, %d자, 받침 대응 %s", len(glyph["fixed_chars"]), sum(glyph["fixed_chars"].values()), glyph["jong_map"])
    records.sort(key=lambda r: (r.get("pub_date") or "", r["report_id"]))
    write_json(cfg.out / "dataset.json", records)
    with (cfg.out / "review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        rows = [_review_row(r) for r in records]
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader(); w.writerows(rows)
    st = _stats(records)
    st["auto_vs_human"] = agreement(records, overrides)
    st["review_priority"] = sum(1 for r in records if r.get("review_reasons"))
    st["glyph_fix"] = glyph
    st["errors"] = errors
    st["missing_pdf"] = missing
    write_json(cfg.out / "stats.json", st)
    log.info("분리 완료: %d건 (요약 있음 %d), 방법 %s, 플래그 %s",
             st["n"], st["has_summary"], st["split_method"], st["quality_flags"])
    ag = st["auto_vs_human"]
    if ag["n_labeled"]:
        log.info("사람 검수 %d건 대비 자동 규칙 완전 일치 %d건 (%.1f%%), 항목별 %s", ag["n_labeled"], ag["exact"], 100 * ag["exact_rate"], ag["by_field"])
    return 0 if not errors and not missing else 1


def split_from_config(path: Path) -> int:
    return run_split(split_config_from_file(path))
