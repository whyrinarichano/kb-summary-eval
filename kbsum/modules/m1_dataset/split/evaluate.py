"""요약·본문 분리 규칙의 정확도를 사람 검수 정답과 비교한다.

정답: 검수 화면에서 상태 '확인'·'수정'으로 저장한 쪽 범위 (annotations/boundary.json).
예측: 같은 PDF를 검수값 없이 자동 규칙만으로 분리한 결과.

규칙을 만들 때 본 보고서(dev)와 규칙을 고정한 뒤 검수한 보고서(test)를 나눠서 센다.
dev 일치도는 규칙이 그 데이터에 맞춰져 있으므로 높게 나온다. 일반화 성능은 test 숫자로 판단한다.

지표
  쪽 단위: 요약 유무, 요약 시작·끝, 본문 시작·끝이 모두 같은 비율 (Wilson 95% 구간)과 항목별 일치율
  텍스트 단위: 정답 범위로 뽑은 요약·본문과 자동 범위로 뽑은 요약·본문의 줄 단위 정밀도·재현율·F1
             (요약은 글자 단위 유사도도 함께). 쪽은 틀려도 텍스트가 거의 같은 경우를 구분하려는 것이다
"""

from __future__ import annotations

import csv
import json
import logging
import math
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Optional

import yaml
from tqdm import tqdm

from kbsum.core.config_file import ConfigError
from kbsum.modules.m1_dataset.split.boundary import APPLY_STATUSES
from kbsum.modules.m1_dataset.split.clean import norm
from kbsum.modules.m1_dataset.split.process import process_pdf
from kbsum.modules.m1_dataset.split.run import load_catalog

log = logging.getLogger("kbsum.m1.split_eval")

FIELDS = ("has_summary", "summary_start", "summary_end", "body_start", "body_end")
KEYS = {"reports_dir", "annotations", "dev_ids", "out", "ids"}


def wilson(k: int, n: int, z: float = 1.96) -> Optional[list[float]]:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def _lines(text: Optional[str]) -> Counter:
    return Counter(n for n in (norm(x) for x in (text or "").splitlines()) if len(n) >= 2)


def line_prf(gold: Optional[str], pred: Optional[str]) -> dict[str, Optional[float]]:
    g, p = _lines(gold), _lines(pred)
    if not g and not p:
        return {"p": 1.0, "r": 1.0, "f1": 1.0}
    tp = sum((g & p).values())
    pr = tp / sum(p.values()) if p else 0.0
    rc = tp / sum(g.values()) if g else 0.0
    return {"p": round(pr, 4), "r": round(rc, 4), "f1": round(2 * pr * rc / (pr + rc), 4) if pr + rc else 0.0}


def char_sim(gold: Optional[str], pred: Optional[str]) -> float:
    a, b = norm(gold or ""), norm(pred or "")
    if not a and not b:
        return 1.0
    return round(SequenceMatcher(None, a, b, autojunk=False).ratio(), 4)


def _pages(rec: dict) -> dict[str, Any]:
    return {"has_summary": bool(rec["has_summary"]), "summary_start": rec["summary_page_start"],
            "summary_end": rec["summary_page_end"], "body_start": rec["body_page_start"], "body_end": rec["body_page_end"]}


def compare(pdf: Path, meta: dict, override: dict) -> dict[str, Any]:
    gold = process_pdf(pdf, meta, override)
    pred = process_pdf(pdf, meta, None)
    # 쪽 정답은 사람이 입력한 값 그대로 쓴다
    gp = {"has_summary": bool(override.get("has_summary")),
          "summary_start": override.get("summary_start") if override.get("has_summary") else None,
          "summary_end": override.get("summary_end") if override.get("has_summary") else None,
          "body_start": override.get("body_start"), "body_end": override.get("body_end") or pred["n_pages"]}
    pp = _pages(pred)
    diff = [k for k in FIELDS if gp[k] != pp[k]]
    s = line_prf(gold["summary_text"], pred["summary_text"])
    b = line_prf(gold["body_text"], pred["body_text"])
    return {"report_id": meta["report_id"], "series": meta.get("series"), "pub_date": meta.get("pub_date"),
            "method": pred["split_method"], "status": override.get("status"), "exact": not diff, "diff": diff,
            # 요약 끝 쪽 = 본문 시작 쪽이면 검수값(쪽 번호)만으로는 쪽 안의 경계를 알 수 없다. 텍스트 지표에서 뺀다
            "same_page": bool(gp["has_summary"] and gp["summary_end"] == gp["body_start"]),
            "gold": gp, "pred": pp,
            "summary_line": s, "summary_char_sim": char_sim(gold["summary_text"], pred["summary_text"]),
            "body_line": b}


def summarize(rows: list[dict]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    k = sum(r["exact"] for r in rows)
    mean = lambda xs: round(sum(xs) / len(xs), 4) if xs else None
    tx = [r for r in rows if not r["same_page"]]
    by_series = defaultdict(list)
    for r in rows:
        by_series[r["series"]].append(r)
    return {
        "n": n, "exact": k, "exact_rate": round(k / n, 4), "exact_ci95": wilson(k, n),
        "by_field": {f: round(sum(f not in r["diff"] for r in rows) / n, 4) for f in FIELDS},
        "text_n": len(tx), "text_excluded_same_page": n - len(tx),
        "summary_line_f1": mean([r["summary_line"]["f1"] for r in tx]),
        "summary_char_sim": mean([r["summary_char_sim"] for r in tx]),
        "body_line_f1": mean([r["body_line"]["f1"] for r in tx]),
        "by_series": {s: {"n": len(v), "exact": sum(x["exact"] for x in v),
                          "exact_ci95": wilson(sum(x["exact"] for x in v), len(v))} for s, v in sorted(by_series.items())},
    }


def run_split_eval(reports_dir: Path, annotations: Path, dev_ids_path: Path, out: Path,
                   ids: Optional[list[str]] = None) -> dict[str, Any]:
    bpath = annotations / "boundary.json"
    if not bpath.exists():
        raise ConfigError(f"검수 결과가 없습니다: {bpath}")
    overrides = {k: v for k, v in json.loads(bpath.read_text(encoding="utf-8")).items()
                 if v.get("status") in APPLY_STATUSES}
    if dev_ids_path.exists():
        dev = set(json.loads(dev_ids_path.read_text(encoding="utf-8"))["ids"])
    else:
        # 처음 실행: 지금까지 검수한 보고서를 규칙 개발용으로 고정한다. 이후 검수분이 test 가 된다
        dev = set(overrides)
        dev_ids_path.write_text(json.dumps({"note": "분리 규칙 v0.2를 만들 때 본 검수 보고서. 이후 검수분은 test",
                                            "ids": sorted(dev)}, ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("규칙 개발용 보고서 %d건을 %s 에 고정했습니다", len(dev), dev_ids_path)
    cat = load_catalog(reports_dir)
    todo = [k for k in overrides if (not ids or k in ids) and cat.get(k, {}).get("pdf_abs")]
    rows = []
    for rid in tqdm(sorted(todo), desc="분리 평가", unit="건"):
        meta = dict(cat[rid], report_id=rid)
        r = compare(Path(meta["pdf_abs"]), meta, overrides[rid])
        r["split"] = "dev" if rid in dev else "test"
        rows.append(r)
    res = {"dev": summarize([r for r in rows if r["split"] == "dev"]),
           "test": summarize([r for r in rows if r["split"] == "test"]),
           "mismatches": [{k: r[k] for k in ("report_id", "split", "series", "method", "diff", "gold", "pred",
                                              "summary_line", "body_line")} for r in rows if not r["exact"]]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "split_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "split_eval.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["report_id", "split", "series", "pub_date", "method", "exact", "diff", "same_page",
                    *[f"gold_{k}" for k in FIELDS], *[f"pred_{k}" for k in FIELDS],
                    "summary_line_f1", "summary_char_sim", "body_line_f1"])
        for r in rows:
            w.writerow([r["report_id"], r["split"], r["series"], r["pub_date"], r["method"], r["exact"], "|".join(r["diff"]), r["same_page"],
                        *[r["gold"][k] for k in FIELDS], *[r["pred"][k] for k in FIELDS],
                        r["summary_line"]["f1"], r["summary_char_sim"], r["body_line"]["f1"]])
    for name in ("dev", "test"):
        s = res[name]
        if s["n"]:
            log.info("%s %d건: 쪽 완전 일치 %d건 (%.1f%%, 95%% 구간 %s) | 텍스트 %d건(같은 쪽 분할 %d건 제외) 요약 줄 F1 %s, 본문 줄 F1 %s",
                     name, s["n"], s["exact"], 100 * s["exact_rate"], s["exact_ci95"], s["text_n"],
                     s["text_excluded_same_page"], s["summary_line_f1"], s["body_line_f1"])
        else:
            log.info("%s 0건", name)
    return res


def split_eval_from_config(path: Path) -> int:
    if not path.exists():
        raise ConfigError(f"설정 파일이 없습니다: {path}")
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    unknown = set(d) - KEYS
    if unknown:
        raise ConfigError(f"알 수 없는 키: {sorted(unknown)}")
    rp = lambda v: (path.parent / v).resolve()
    ids = d.get("ids")
    run_split_eval(rp(d["reports_dir"]), rp(d["annotations"]), rp(d.get("dev_ids", d["annotations"] + "/rule_dev_ids.json")),
                   rp(d["out"]), None if ids in (None, "all") else [str(x) for x in ids])
    return 0
