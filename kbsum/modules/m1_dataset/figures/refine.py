"""DLA 결과 보정과 사람 검수 대기열.

1. 보정: 신뢰도 낮은 '표' 상자를 지운다. 검수 5건(148쪽)에서 '표' 오탐은 본문 글 덩어리를 표로 본 경우였고,
   신뢰도 0.65 를 경계로 깨끗하게 갈렸다(보정 전 F1 0.943 → 보정 후 0.970, dev 기준).
2. 검수 대기열: 사람이 볼 쪽만 고른다. 나머지 쪽은 보정 결과를 그대로 쓴다.
   - low:  남은 상자 중 신뢰도 0.5 미만이 있는 쪽
   - cap:  쪽 안의 캡션 줄([그림 1], <표 2> 등) 수와 상자 수가 다른 쪽
   - ppt:  PowerPoint 로 만든 보고서 (이미지형 도표 재현율이 낮음)
   - random: 위에 걸리지 않은 쪽에서 무작위 표본. 자동 채택 쪽의 정확도를 편향 없이 추정하기 위한 것
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger

log = get_logger("m1.fig_refine")
KEYS = {"dataset", "pdf_root", "regions", "out", "queue", "table_min_score", "low_score", "random_pages", "seed", "human"}
CAP_RE = re.compile(r"^\s*[\[<〈【(]?\s*(그림|표|도표|차트|Figure|Table)\s*[\dⅠ-Ⅹ\-.]*\s*[\]>〉】)]?", re.I)


def refine(regions: dict[str, list[dict]], table_min: float = 0.65) -> dict[str, list[dict]]:
    return {rid: [g for g in rs if not (g["kind"] == "표" and g["score"] < table_min)] for rid, rs in regions.items()}


def build_queue(dataset: list[dict], pdf_root: Path, regions: dict[str, list[dict]], low: float = 0.5,
                n_random: int = 60, seed: int = 7) -> dict[str, Any]:
    import pymupdf
    recs = {r["report_id"]: r for r in dataset}
    flagged: dict[str, dict[int, list[str]]] = defaultdict(dict)
    clean: list[tuple[str, int]] = []
    total = 0
    for rid, rs in regions.items():
        r = recs[rid]
        doc = pymupdf.open(pdf_root / r["pdf_path"])
        ppt = "PowerPoint" in (r.get("pdf_creator") or "")
        lo = r.get("summary_page_start") or r.get("body_page_start") or 1
        hi = min(r.get("body_page_end") or len(doc), len(doc))
        byp = defaultdict(list)
        for g in rs:
            byp[g["page"]].append(g)
        for p in range(lo, hi + 1):
            total += 1
            ncap = sum(1 for ln in doc[p - 1].get_text().splitlines() if len(ln) < 80 and CAP_RE.match(ln))
            why = []
            if any(g["score"] < low for g in byp[p]):
                why.append("low")
            if ncap and ncap != len(byp[p]):
                why.append("cap")
            if ppt:
                why.append("ppt")
            if why:
                flagged[rid][p] = why
            else:
                clean.append((rid, p))
        doc.close()
    for rid, p in random.Random(seed).sample(clean, min(n_random, len(clean))):
        flagged[rid][p] = ["random"]
    queue = {rid: [{"page": p, "why": w} for p, w in sorted(v.items())] for rid, v in flagged.items()}
    c = Counter(x for v in queue.values() for it in v for x in it["why"])
    n = sum(len(v) for v in queue.values())
    return {"pages_total": total, "pages_queued": n, "reports_queued": len(queue), "by_reason": dict(c),
            "rule": {"low_score": low, "random_pages": n_random, "seed": seed}, "queue": queue}


def type_queue(dataset: list[dict], pdf_root: Path, raw: dict[str, list[dict]], human: dict[str, dict]) -> dict[str, list[dict]]:
    """2차 검수: 사람이 정한 종류가 DLA 종류나 캡션과 엇갈리는 상자가 있는 쪽."""
    import pymupdf
    from kbsum.modules.m1_dataset.figures.dla import find_caption, iou
    recs = {r["report_id"]: r for r in dataset}
    out: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for rid, h in human.items():
        if not h.get("boxes") or rid not in recs:
            continue
        doc = pymupdf.open(pdf_root / recs[rid]["pdf_path"])
        for n, b in enumerate(h["boxes"], 1):
            pg = doc[b["page"] - 1]
            cands = [g for g in raw.get(rid, []) if g["page"] == b["page"]]
            m = max(cands, key=lambda g: iou(g["bbox"], b["bbox"]), default=None)
            dk = m["kind"] if m and iou(m["bbox"], b["bbox"]) >= 0.5 else None
            cap = find_caption(pg, b["bbox"]) or ""
            ck = "표" if re.match(r"^\s*[\[<〈【(]?\s*(표|Table)", cap, re.I) else \
                "그림" if re.match(r"^\s*[\[<〈【(]?\s*(그림|Figure|Fig)", cap, re.I) else None
            t, why = b.get("type"), []
            if dk == "표" and t != "표":
                why.append("DLA는 표")
            if dk == "그림" and t == "표":
                why.append("DLA는 그림")
            if ck == "표" and t != "표":
                why.append("캡션은 표")
            if ck == "그림" and t == "표":
                why.append("캡션은 그림")
            if why:
                out[rid][b["page"]].append(f"{t}({', '.join(why)})")
        doc.close()
    return {rid: [{"page": p, "why": w} for p, w in sorted(v.items())] for rid, v in out.items()}


def run_refine(dataset: Path, pdf_root: Path, regions_path: Path, out: Path, queue_out: Path,
               table_min: float, low: float, n_random: int, seed: int, human_path: Path | None = None) -> dict:
    regions = json.loads(regions_path.read_text(encoding="utf-8"))
    ref = refine(regions, table_min)
    write_json(out, ref)
    q = build_queue(json.loads(dataset.read_text(encoding="utf-8")), pdf_root, ref, low, n_random, seed)
    q["refine"] = {"table_min_score": table_min, "regions_before": sum(map(len, regions.values())),
                   "regions_after": sum(map(len, ref.values()))}
    if human_path and human_path.exists():
        q["type_queue"] = type_queue(json.loads(dataset.read_text(encoding="utf-8")), pdf_root, regions,
                                     json.loads(human_path.read_text(encoding="utf-8")))
        log.info("종류 확인(2차) %d쪽", sum(len(v) for v in q["type_queue"].values()))
    write_json(queue_out, q)
    log.info("보정 %d → %d개 영역, 검수 대기 %d/%d쪽 %s → %s", q["refine"]["regions_before"], q["refine"]["regions_after"],
             q["pages_queued"], q["pages_total"], q["by_reason"], queue_out)
    return q


def refine_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "pdf_root", "regions", "out", "queue"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    run_refine(rp(d["dataset"]), rp(d["pdf_root"]), rp(d["regions"]), rp(d["out"]), rp(d["queue"]),
               float(d.get("table_min_score", 0.65)), float(d.get("low_score", 0.5)),
               int(d.get("random_pages", 60)), int(d.get("seed", 7)), rp(d["human"]) if d.get("human") else None)
    return 0
