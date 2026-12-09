"""요약 프로파일 실행: dataset.json → profile.csv, profile_stats.json."""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger
from kbsum.modules.m1_dataset.profile.classify import classify, no_summary_reason
from kbsum.modules.m1_dataset.profile.features import compute

log = get_logger("m1.profile")
KEYS = {"dataset", "out"}
NUMERIC = ["summary_chars", "summary_pages", "compression_ratio", "n_top_items", "label_ratio",
           "num_per_100c", "impl_in_tail", "forecast_terms", "section_align_ratio",
           "extractive_ratio", "noun_end_ratio"]


def _era(y: int) -> str:
    return "2015-2018" if y <= 2018 else "2019-2022" if y <= 2022 else "2023-2024" if y <= 2024 else "2025-2026"


def _med(rows: list[dict], k: str):
    v = [r[k] for r in rows if r.get(k) is not None]
    return round(statistics.median(v), 3) if v else None


def run_profile(dataset: Path, out: Path) -> int:
    recs = json.loads(dataset.read_text(encoding="utf-8"))
    no_sum = [r for r in recs if not r["has_summary"]]
    rows = []
    for r in recs:
        if not r["has_summary"]:
            continue
        f = compute(r)
        f.update(classify(f))
        rows.append(f)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "profile.csv").open("w", encoding="utf-8-sig", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    by = defaultdict(list)
    for f in rows:
        by[f["summary_type"]].append(f)
    stats = {
        "n_reports": len(recs),
        "has_summary": len(rows),
        "no_summary": len(no_sum),
        "no_summary_by_series": dict(Counter(r["series"] for r in no_sum)),
        "no_summary_reason": dict(Counter(no_summary_reason(r) for r in no_sum)),
        "summary_type": {k: len(v) for k, v in by.items()},
        "summary_type_by_era": {k: dict(Counter(_era(f["year"]) for f in v)) for k, v in by.items()},
        "relation_type": {k: dict(Counter(f["relation_type"] for f in v)) for k, v in by.items()},
        "format_type": {k: dict(Counter(f["format_type"] for f in v)) for k, v in by.items()},
        "median": {k: {c: _med(v, c) for c in NUMERIC} for k, v in by.items()},
        "median_all": {c: _med(rows, c) for c in NUMERIC},
    }
    write_json(out / "profile_stats.json", stats)
    with (out / "no_summary.csv").open("w", encoding="utf-8-sig", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["report_id", "pub_date", "series", "title", "n_pages", "reason"])
        for r in no_sum:
            w.writerow([r["report_id"], r.get("pub_date"), r.get("series"), r.get("title"), r.get("n_pages"), no_summary_reason(r)])
    log.info("프로파일: 요약 %d건 / 없음 %d건, 유형 %s", len(rows), len(no_sum), stats["summary_type"])
    return 0


def profile_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    if "dataset" not in d or "out" not in d:
        raise ConfigError(f"{path}: dataset, out 이 필요합니다")
    base = path.parent
    ds, out = Path(d["dataset"]), Path(d["out"])
    return run_profile(ds if ds.is_absolute() else (base / ds).resolve(),
                       out if out.is_absolute() else (base / out).resolve())
