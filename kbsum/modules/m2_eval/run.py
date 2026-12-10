"""평가 실행: dataset.json(+ profile.csv) → results.jsonl, scores.csv, eval_stats.json.

보고서 1건 = LLM 호출 3회(핵심 사실 추출 → 정합성 → 커버리지). 응답은 캐시되므로 중단 후 다시 돌리면 이어서 한다.
"""

from __future__ import annotations

import asyncio
import csv
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json, write_jsonl
from kbsum.core.logging import get_logger
from kbsum.modules.m2_eval import metrics as M
from kbsum.modules.m2_eval import prompts as P
from kbsum.modules.m2_eval.llm import ClaudeCLI, LLMError
from kbsum.modules.m2_eval.sections import render_body, split_sections

log = get_logger("m2.eval")
KEYS = {"dataset", "profile", "pdf_root", "out", "model", "concurrency", "ids", "limit", "seed", "timeout_s"}
METRICS = ["faithfulness", "faithfulness_adj", "coverage", "coverage_weighted", "coverage_strict", "conciseness", "compression_ratio",
           "missing_section_ratio", "balance_entropy", "js_distance", "front_share", "last_section_coverage"]


def _n_keyfacts(body_chars: int) -> tuple[int, int]:
    """본문 길이에 비례한 핵심 사실 개수 범위."""
    if body_chars < 4000:
        return 6, 10
    if body_chars < 10000:
        return 8, 15
    return 12, 20


async def eval_one(rec: dict[str, Any], llm: ClaudeCLI, pdf_root: Path | None = None) -> dict[str, Any]:
    rid = rec["report_id"]
    secs, sec_mode = split_sections(rec["body_text"])
    body_r = render_body(secs)
    total = max(1, len(rec["body_text"]))
    pos = {s.sid: s.start / total for s in secs}
    units = M.summary_units(rec["summary_text"])
    lo, hi = _n_keyfacts(rec["body_chars"] or 0)

    r1 = await llm.call(P.SYSTEM, P.keyfact_prompt(body_r, lo, hi), P.KEYFACT_SCHEMA, tag=f"{rid}_kf")
    keyfacts = r1.data["keyfacts"]
    r2, r3 = await asyncio.gather(
        llm.call(P.SYSTEM, P.faith_prompt(body_r, units), P.FAITH_SCHEMA, tag=f"{rid}_faith"),
        llm.call(P.SYSTEM, P.cover_prompt(keyfacts, units), P.COVER_SCHEMA, tag=f"{rid}_cover"),
    )
    facts, cover = r2.data["facts"], r3.data["keyfacts"]
    m = M.compute(keyfacts, facts, cover, units, [s.sid for s in secs], pos, rec.get("compression_ratio"))
    n_chart = 0
    if pdf_root is not None:
        from kbsum.modules.m2_eval.chart_check import mark_chart_backed
        n_chart = mark_chart_backed(facts, rec, pdf_root)
    m["n_chart_backed"] = n_chart
    m["faithfulness_adj"] = round((m["n_supported"] + n_chart) / m["n_summary_facts"], 4) if m["n_summary_facts"] else None
    return {
        "report_id": rid, "series": rec.get("series"), "pub_date": rec.get("pub_date"), "title": rec.get("title"),
        "section_mode": sec_mode, "sections": [{"sid": s.sid, "title": s.title, "pos": round(pos[s.sid], 3), "chars": len(s.text)} for s in secs],
        **m,
        "judge_model": r1.model, "prompt_version": P.PROMPT_VERSION,
        "cost_usd": round(r1.cost_usd + r2.cost_usd + r3.cost_usd, 5),
        "cached": r1.cached and r2.cached and r3.cached,
        "keyfacts": keyfacts, "facts": facts, "cover": cover, "units": units,
    }


def _boot_ci(v: list[float], n_boot: int = 2000, seed: int = 0) -> list[float] | None:
    if len(v) < 5:
        return None
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(v, k=len(v))) for _ in range(n_boot))
    return [round(means[int(0.025 * n_boot)], 4), round(means[int(0.975 * n_boot) - 1], 4)]


def _summ(rows: list[dict], k: str) -> dict[str, Any]:
    v = [r[k] for r in rows if isinstance(r.get(k), (int, float))]
    if not v:
        return {"n": 0}
    return {"n": len(v), "mean": round(statistics.fmean(v), 4), "median": round(statistics.median(v), 4),
            "ci95_mean": _boot_ci(v)}


async def _run(recs: list[dict], llm: ClaudeCLI, conc: int, pdf_root: Path | None = None) -> tuple[list[dict], list[dict]]:
    sem = asyncio.Semaphore(conc)
    done, fails = [], []
    t0 = time.time()

    async def one(r):
        async with sem:
            try:
                res = await eval_one(r, llm, pdf_root)
                done.append(res)
                if len(done) % 10 == 0 or len(done) == len(recs):
                    log.info("진행 %d/%d (실패 %d), %.0f초", len(done), len(recs), len(fails), time.time() - t0)
            except (LLMError, KeyError, TypeError) as e:
                fails.append({"report_id": r["report_id"], "error": str(e)[:300]})
                log.error("실패 %s: %s", r["report_id"], str(e)[:200])
    await asyncio.gather(*(one(r) for r in recs))
    return done, fails


def run_eval(dataset: Path, profile: Path | None, out: Path, model: str, concurrency: int,
             ids: list[str] | None, limit: int | None, seed: int, timeout_s: int, pdf_root: Path | None = None) -> int:
    recs = [r for r in json.loads(dataset.read_text(encoding="utf-8")) if r.get("has_summary") and r.get("summary_text") and r.get("body_text")]
    prof = {}
    if profile and profile.exists():
        with profile.open(encoding="utf-8-sig") as f:
            prof = {row["report_id"]: row for row in csv.DictReader(f)}
    if ids:
        want = set(map(str, ids))
        recs = [r for r in recs if r["report_id"] in want]
    if limit:
        rng = random.Random(seed)
        recs = rng.sample(recs, min(limit, len(recs)))
    log.info("평가 대상 %d건, 모델 %s, 동시 %d", len(recs), model, concurrency)
    llm = ClaudeCLI(model=model, cache_dir=out / "cache", timeout_s=timeout_s)
    t0 = time.time()
    done, fails = asyncio.run(_run(recs, llm, concurrency, pdf_root))
    done.sort(key=lambda r: r["report_id"])
    for r in done:
        p = prof.get(r["report_id"], {})
        r["summary_type"] = p.get("summary_type")
        r["relation_type"] = p.get("relation_type")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "results.jsonl", done)
    cols = ["report_id", "pub_date", "series", "summary_type", "relation_type", "title", "section_mode", "n_sections",
            "n_summary_units", "n_summary_facts", "n_supported", "n_chart_backed", "n_keyfacts", "n_covered"] + METRICS + ["error_types", "judge_model", "cost_usd"]
    with (out / "scores.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in done:
            w.writerow({**r, "error_types": json.dumps(r["error_types"], ensure_ascii=False)})
    by_type: dict[str, list] = {}
    for r in done:
        by_type.setdefault(r.get("summary_type") or "unknown", []).append(r)
    err_all: dict[str, int] = {}
    for r in done:
        for k, v in r["error_types"].items():
            err_all[k] = err_all.get(k, 0) + v
    stats = {
        "n_target": len(recs), "n_done": len(done), "n_failed": len(fails), "failed": fails,
        "judge_model": sorted({r["judge_model"] for r in done}), "prompt_version": P.PROMPT_VERSION,
        "elapsed_s": round(time.time() - t0, 1),
        "cost_usd_this_run": round(sum(r["cost_usd"] for r in done), 3),
        "overall": {k: _summ(done, k) for k in METRICS},
        "by_summary_type": {t: {"n": len(v), **{k: _summ(v, k) for k in METRICS}} for t, v in by_type.items()},
        "error_types_total": err_all,
        "chart_backed_total": sum(r.get("n_chart_backed", 0) for r in done),
        "section_mode": {m: sum(1 for r in done if r["section_mode"] == m) for m in ("heading", "thirds")},
    }
    write_json(out / "eval_stats.json", stats)
    log.info("완료 %d건, 실패 %d건, %.0f초, 비용(표시가) $%.2f", len(done), len(fails), stats["elapsed_s"], stats["cost_usd_this_run"])
    return 0 if not fails else 1


def eval_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")
    base = path.parent

    def rp(x):
        return None if x is None else (Path(x) if Path(x).is_absolute() else (base / x).resolve())
    return run_eval(rp(d["dataset"]), rp(d.get("profile")), rp(d["out"]), d.get("model", "sonnet"),
                    int(d.get("concurrency", 4)), d.get("ids"), d.get("limit"), int(d.get("seed", 42)),
                    int(d.get("timeout_s", 600)), rp(d.get("pdf_root")))
