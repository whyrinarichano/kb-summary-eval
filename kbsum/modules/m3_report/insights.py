"""모듈3 ① 인사이트: 평가 결과(results.jsonl)를 쪼개 보고 경향을 숫자로 뽑는다.

질문별로 하나씩 본다.
  Q1 유형별 성적         요약 유형(정기 시황 / 이슈 정리 / 이슈 제언)마다 4개 지표
  Q2 무엇이 빠지나       핵심 사실의 중요도·종류·본문 위치별 커버리지
  Q3 무엇이 틀리나       오류 유형 분포, '본문에 없음'의 원인 분해(도표 근거 / 본문에 수치 있음 / 어디에도 없음)
  Q4 무엇이 성적을 가르나 요약 길이·압축률·서술 방식(발췌/재서술)·형식과 커버리지·정합성의 관계, 연도 추이
숫자만 낸다. 해석은 리포트 문서에서 사람이 쓴다.
출력 insights.json 은 수치만 담는다(원문 문장 없음). 예시 문장은 examples_local.md 로 따로 쓰며 저장소에 올리지 않는다.
"""

from __future__ import annotations

import csv
import json
import random
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger

log = get_logger("m3.insights")
KEYS = {"results", "dataset", "profile", "out", "ids"}
TYPE_KO = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리", "issue_insight": "이슈 제언"}
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")


def boot_ci(v: list[float], n: int = 2000, seed: int = 0) -> Optional[list[float]]:
    if len(v) < 2:
        return None
    rnd = random.Random(seed)
    ms = sorted(st.mean(rnd.choices(v, k=len(v))) for _ in range(n))
    return [round(ms[int(0.025 * n)], 4), round(ms[int(0.975 * n) - 1], 4)]


def summ(v: list[float]) -> dict[str, Any]:
    v = [x for x in v if x is not None]
    return {"n": len(v), "mean": round(st.mean(v), 4) if v else None, "ci95": boot_ci(v)}


def spearman(x: list[float], y: list[float]) -> Optional[float]:
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if len(pairs) < 5:
        return None

    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    a, b = rank([p[0] for p in pairs]), rank([p[1] for p in pairs])
    ma, mb = st.mean(a), st.mean(b)
    num = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    den = (sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) ** 0.5
    return round(num / den, 3) if den else None


def _ratio(hit: int, n: int) -> dict[str, Any]:
    return {"n": n, "rate": round(hit / n, 4) if n else None}


def analyze(results: list[dict], records: dict[str, dict], profile: dict[str, dict]) -> dict[str, Any]:
    out: dict[str, Any] = {"n_reports": len(results)}
    M = ["faithfulness_adj", "coverage", "coverage_strict", "conciseness", "missing_section_ratio",
         "front_share", "last_section_coverage", "compression_ratio"]

    # Q1 유형별
    by_t = defaultdict(list)
    for r in results:
        by_t[r.get("summary_type") or profile.get(r["report_id"], {}).get("summary_type")].append(r)
    out["q1_by_type"] = {TYPE_KO.get(t, t): {"n": len(v), **{k: summ([x.get(k) for x in v]) for k in M}}
                         for t, v in sorted(by_t.items(), key=lambda kv: str(kv[0]))}
    out["q1_overall"] = {k: summ([x.get(k) for x in results]) for k in M}

    # Q2 무엇이 빠지나: 핵심 사실 단위
    imp, kty, pos, detail = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), [0, 0]
    pos_t = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in results:
        cov = {c["id"]: c for c in r.get("cover", [])}
        spos = {s["sid"]: s["pos"] for s in r.get("sections", [])}
        t = TYPE_KO.get(r.get("summary_type"), r.get("summary_type"))
        for k in r.get("keyfacts", []):
            c = cov.get(k["id"], {})
            hit = int(bool(c.get("covered")))
            imp[k.get("importance")][0] += hit; imp[k.get("importance")][1] += 1
            kty[k.get("type")][0] += hit; kty[k.get("type")][1] += 1
            p = spos.get(k.get("section"))
            if p is not None:
                band = "앞 1/3" if p < 1 / 3 else ("중간 1/3" if p < 2 / 3 else "뒤 1/3")
                pos[band][0] += hit; pos[band][1] += 1
                pos_t[t][band][0] += hit; pos_t[t][band][1] += 1
            if hit:
                detail[0] += int(bool(c.get("detail_missing"))); detail[1] += 1
    out["q2_coverage_by_importance"] = {k: _ratio(*v) for k, v in imp.items()}
    out["q2_coverage_by_keyfact_type"] = {k: _ratio(*v) for k, v in sorted(kty.items(), key=lambda kv: -kv[1][1])}
    out["q2_coverage_by_position"] = {k: _ratio(*pos[k]) for k in ("앞 1/3", "중간 1/3", "뒤 1/3") if k in pos}
    out["q2_coverage_by_position_type"] = {t: {k: _ratio(*v[k]) for k in ("앞 1/3", "중간 1/3", "뒤 1/3") if k in v}
                                           for t, v in pos_t.items()}
    out["q2_detail_missing_among_covered"] = _ratio(*detail)

    # Q3 무엇이 틀리나
    et, et_t = Counter(), defaultdict(Counter)
    n_facts = n_unsup = 0
    cause = Counter()
    for r in results:
        t = TYPE_KO.get(r.get("summary_type"), r.get("summary_type"))
        body = re.sub(r"\s", "", (records.get(r["report_id"], {}).get("body_text") or ""))
        for f in r.get("facts", []):
            n_facts += 1
            if f.get("supported"):
                continue
            n_unsup += 1
            e = f.get("error_type") or "기타"
            et[e] += 1
            et_t[t][e] += 1
            if e == "본문에 없음":
                nums = NUM_RE.findall(f.get("fact", ""))
                if f.get("chart_backed"):
                    cause["도표에만 있는 수치"] += 1
                elif nums and all(n.replace(",", "") in body.replace(",", "") for n in nums):
                    cause["수치가 본문에 있음(판정 재확인 대상)"] += 1
                elif nums:
                    cause["수치가 어디에도 없음(오류 후보)"] += 1
                else:
                    cause["수치 없는 서술"] += 1
    out["q3_facts"] = {"n_facts": n_facts, "n_unsupported": n_unsup, "unsupported_rate": round(n_unsup / n_facts, 4) if n_facts else None}
    out["q3_error_types"] = dict(et.most_common())
    out["q3_error_types_by_type"] = {t: dict(c.most_common()) for t, c in et_t.items()}
    out["q3_not_in_body_causes"] = dict(cause.most_common())

    # Q4 무엇이 성적을 가르나
    def feat(r, k):
        p = profile.get(r["report_id"], {})
        v = p.get(k)
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    cors = {}
    for fk in ("summary_chars", "body_chars", "compression_ratio", "extractive_ratio", "num_per_100c", "n_top_items"):
        xs = [feat(r, fk) for r in results]
        cors[fk] = {m: spearman(xs, [r.get(m) for r in results]) for m in ("coverage", "faithfulness_adj", "conciseness")}
    out["q4_spearman"] = cors
    for g in ("relation_type", "format_type", "series"):
        grp = defaultdict(list)
        for r in results:
            grp[profile.get(r["report_id"], {}).get(g) or records.get(r["report_id"], {}).get(g)].append(r)
        out[f"q4_by_{g}"] = {str(k): {"n": len(v), "coverage": summ([x["coverage"] for x in v])["mean"],
                                      "faithfulness_adj": summ([x["faithfulness_adj"] for x in v])["mean"]}
                             for k, v in grp.items() if len(v) >= 3}
    yr = defaultdict(list)
    for r in results:
        y = (r.get("pub_date") or "")[:4]
        if y:
            yr[y].append(r)
    out["q4_by_year"] = {y: {"n": len(v), "coverage": summ([x["coverage"] for x in v])["mean"],
                             "faithfulness_adj": summ([x["faithfulness_adj"] for x in v])["mean"]}
                         for y, v in sorted(yr.items())}
    return out


def examples_md(results: list[dict], k: int = 3) -> str:
    """사람이 읽을 예시(원문 문장 포함). 저장소에 올리지 않는다."""
    lines = ["# 인사이트 예시 (원문 인용 포함, 비공개)\n"]
    for e in ("시점·범위", "수치", "왜곡·과장", "단정·확실성", "본문에 없음"):
        lines.append(f"\n## {e}\n")
        n = 0
        for r in results:
            for f in r.get("facts", []):
                if not f.get("supported") and f.get("error_type") == e and n < k:
                    lines.append(f"- {r['report_id']} ({r.get('series')}): 요약 사실 「{f.get('fact')}」 / 본문 근거 「{(f.get('evidence') or '')[:120]}」")
                    n += 1
    lines.append("\n## 빠진 핵심 사실 (중요도 상)\n")
    n = 0
    for r in results:
        cov = {c["id"]: c for c in r.get("cover", [])}
        for kf in r.get("keyfacts", []):
            if kf.get("importance") == "상" and not cov.get(kf["id"], {}).get("covered") and n < 8:
                lines.append(f"- {r['report_id']} ({r.get('series')}, {kf.get('type')}): {kf.get('text')}")
                n += 1
    return "\n".join(lines) + "\n"


def run_insights(results_path: Path, dataset: Path, profile_path: Path, out: Path, ids: Optional[list[str]] = None) -> dict:
    results = [json.loads(x) for x in results_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if ids:
        results = [r for r in results if r["report_id"] in set(ids)]
    records = {r["report_id"]: r for r in json.loads(dataset.read_text(encoding="utf-8"))}
    profile = {r["report_id"]: r for r in csv.DictReader(open(profile_path, encoding="utf-8-sig"))} if profile_path.exists() else {}
    res = analyze(results, records, profile)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "insights.json", res)
    (out / "examples_local.md").write_text(examples_md(results), encoding="utf-8")
    log.info("인사이트 %d건 → %s", len(results), out / "insights.json")
    return res


def insights_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("results", "dataset", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    ids = d.get("ids")
    run_insights(rp(d["results"]), rp(d["dataset"]), rp(d.get("profile", "")), rp(d["out"]),
                 None if ids in (None, "all") else [str(x) for x in ids])
    return 0
