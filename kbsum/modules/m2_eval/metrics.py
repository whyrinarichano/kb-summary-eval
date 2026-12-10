"""판정 결과 → 4개 지표. LLM 없이 결정적으로 계산한다.

  사실 정합성   faithfulness        = 근거 있는 요약 원자 사실 / 요약 원자 사실
  핵심 커버리지 coverage            = 요약에 포함된 핵심 사실 / 핵심 사실
                coverage_weighted   = 중요도 가중(상 3, 중 2, 하 1)
                coverage_strict     = 세부(수치·시점)까지 담은 핵심 사실만 셈
  간결성        conciseness         = 핵심 사실을 하나 이상 담은 요약 단위 / 사실을 가진 요약 단위
                compression_ratio   = 요약 글자수 / 본문 글자수 (모듈1 값)
  정보 쏠림     missing_section_ratio  핵심 사실이 있는 절 중 요약에 하나도 반영 안 된 절의 비율
                balance_entropy        요약 사실의 절 분포 엔트로피 / log(핵심 사실이 있는 절 수)
                js_distance            요약 사실 절 분포와 본문 핵심 사실 절 분포의 Jensen-Shannon 거리(밑 2, 0~1)
                front_share            요약 사실 중 본문 앞 1/3 위치의 절에서 온 비율
                last_section_coverage  핵심 사실이 있는 마지막 절의 커버리지 (결론 절 반영)
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

W = {"상": 3, "중": 2, "하": 1}
LABEL_ONLY_RE = re.compile(r"^\s*[\[【<(]?\s*[^\]】>)]{1,25}\s*[\]】>)]?\s*$")


def summary_units(summary: str) -> list[str]:
    """요약을 판정 단위로 나눈다: 줄(문단) 단위. 너무 긴 문단은 문장 끝에서 자른다."""
    out = []
    for p in (x.strip() for x in summary.split("\n")):
        if not p:
            continue
        if len(p) <= 300:
            out.append(p); continue
        buf = ""
        for sent in re.split(r"(?<=[다음함임됨\.])\s+(?=\S)", p):
            if buf and len(buf) + len(sent) > 300:
                out.append(buf.strip()); buf = ""
            buf += sent + " "
        if buf.strip():
            out.append(buf.strip())
    return out


def _entropy(c: Counter) -> float:
    n = sum(c.values())
    return -sum(v / n * math.log(v / n) for v in c.values() if v) if n else 0.0


def _js(p: dict[str, float], q: dict[str, float]) -> float:
    keys = set(p) | set(q)
    m = {k: (p.get(k, 0) + q.get(k, 0)) / 2 for k in keys}

    def kl(a):
        return sum(a[k] * math.log2(a[k] / m[k]) for k in keys if a.get(k, 0) > 0)
    return math.sqrt(max(0.0, (kl(p) + kl(q)) / 2))


def _dist(c: Counter) -> dict[str, float]:
    n = sum(c.values())
    return {k: v / n for k, v in c.items()} if n else {}


def compute(keyfacts: list[dict], facts: list[dict], cover: list[dict], units: list[str],
            section_ids: list[str], section_pos: dict[str, float], compression_ratio: float | None) -> dict[str, Any]:
    kf = {k["id"]: k for k in keyfacts}
    cov = {c["id"]: c for c in cover if c["id"] in kf}
    sec_valid = set(section_ids)

    # 사실 정합성
    n_f = len(facts)
    n_sup = sum(1 for f in facts if f["supported"])
    errors = Counter(f["error_type"] for f in facts if not f["supported"])

    # 핵심 커버리지
    covered = [k for k in kf if cov.get(k, {}).get("covered")]
    cw = sum(W.get(kf[k]["importance"], 1) for k in covered)
    tw = sum(W.get(k["importance"], 1) for k in keyfacts)

    # 간결성: 사실을 가진 요약 단위 중 핵심 사실에 대응되는 단위의 비율
    units_with_fact = {f["unit"] for f in facts}
    matched_units = {u for k in covered for u in cov[k].get("units", [])}
    denom_units = units_with_fact or {f"U{i + 1}" for i in range(len(units))}
    conc = len(denom_units & matched_units) / len(denom_units) if denom_units else None

    # 정보 쏠림
    body_c = Counter(k["section"] for k in keyfacts if k["section"] in sec_valid)
    sum_c = Counter(f["evidence_section"] for f in facts if f["supported"] and f["evidence_section"] in sec_valid)
    secs_with_kf = [s for s in section_ids if body_c.get(s)]
    cov_by_sec = {s: [kf[k].get("id") in covered for k in kf if kf[k]["section"] == s] for s in secs_with_kf}
    missing = [s for s in secs_with_kf if not any(cov_by_sec[s])]
    k = len(secs_with_kf)
    front = [s for s in section_ids if section_pos.get(s, 1) < 1 / 3]
    last = secs_with_kf[-1] if secs_with_kf else None
    return {
        "n_summary_units": len(units),
        "n_summary_facts": n_f,
        "n_supported": n_sup,
        "faithfulness": round(n_sup / n_f, 4) if n_f else None,
        "error_types": dict(errors),
        "n_keyfacts": len(keyfacts),
        "n_covered": len(covered),
        "coverage": round(len(covered) / len(keyfacts), 4) if keyfacts else None,
        "coverage_weighted": round(cw / tw, 4) if tw else None,
        "coverage_strict": round(sum(1 for k in covered if not cov[k].get("detail_missing")) / len(keyfacts), 4) if keyfacts else None,
        "coverage_by_type": {t: round(sum(1 for x in keyfacts if x["type"] == t and x["id"] in covered) /
                                      sum(1 for x in keyfacts if x["type"] == t), 4)
                             for t in {x["type"] for x in keyfacts}},
        "conciseness": round(conc, 4) if conc is not None else None,
        "compression_ratio": compression_ratio,
        "n_sections": len(section_ids),
        "n_sections_with_keyfacts": k,
        "missing_section_ratio": round(len(missing) / k, 4) if k else None,
        "balance_entropy": round(_entropy(sum_c) / math.log(k), 4) if k >= 2 and sum_c else None,
        "js_distance": round(_js(_dist(sum_c), _dist(body_c)), 4) if sum_c and body_c else None,
        "front_share": round(sum(v for s, v in sum_c.items() if s in front) / sum(sum_c.values()), 4) if sum_c else None,
        "last_section_coverage": round(sum(cov_by_sec[last]) / len(cov_by_sec[last]), 4) if last else None,
    }
