"""판정 프롬프트 3종. 모두 예/아니오 단위 판정이고 근거를 남긴다.

1. keyfacts     본문만 보고 핵심 사실(nugget)을 뽑는다. 요약은 보여주지 않는다 (요약이 정답처럼 새는 것을 막음)
2. faithfulness 요약 단위(U)를 원자 사실로 나누고, 사실마다 본문 근거 여부를 판정한다
3. coverage     핵심 사실(K)마다 요약에 들어 있는지, 어느 요약 단위가 담았는지 판정한다
"""

from __future__ import annotations

PROMPT_VERSION = "0.2"   # 0.1 → 0.2: 핵심 사실을 원자화, 커버리지는 핵심 주장 기준 + 세부 누락 별도 (파일럿 2000197 검토)

SYSTEM = (
    "너는 금융 연구보고서 요약을 평가하는 판정기다. 주어진 본문만 근거로 판단하고, 바깥 지식으로 보완하지 않는다. "
    "판정은 엄격하게 하되, 같은 뜻을 다른 말로 쓴 것은 같은 내용으로 본다. 출력은 지정한 JSON 스키마만 따른다."
)

# ── 1. 핵심 사실 추출 ────────────────────────────────────────────────────
KEYFACT_SCHEMA = {
    "type": "object",
    "properties": {"keyfacts": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "text": {"type": "string"},
            "section": {"type": "string"},
            "importance": {"type": "string", "enum": ["상", "중", "하"]},
            "type": {"type": "string", "enum": ["현황", "원인", "전망", "시사점", "기타"]},
        },
        "required": ["id", "text", "section", "importance", "type"]}}},
    "required": ["keyfacts"],
}


def keyfact_prompt(body_rendered: str, n_min: int, n_max: int) -> str:
    return f"""아래는 한 연구보고서의 본문이다. 본문은 [S1], [S2] 같은 절 표시로 나뉘어 있다.

이 보고서를 읽을 임직원이 의사결정을 위해 반드시 알아야 할 핵심 사실을 {n_min}~{n_max}개 뽑아라.

규칙
- 핵심 사실 하나는 짧은 한 문장에 **하나의 주장**만 담는다. 여러 지표·지역·수치를 한 문장에 묶지 않는다.
- 수치는 그 주장을 대표하는 핵심 수치 하나만 값·단위·기준 시점과 함께 쓴다.
- 본문의 결론·시사점·전망이 있으면 반드시 포함한다.
- 특정 절에 몰리지 말고 본문 전체에서 중요도 순으로 고른다. 중요하지 않은 절은 빠져도 된다.
- section 에는 그 사실이 나온 절 표시(S1 등)를 쓴다. id 는 K1, K2 … 순서로 붙인다.
- importance: 상(빠지면 보고서의 요지가 바뀜) / 중(중요한 근거) / 하(보조 정보).
- type: 현황 / 원인 / 전망 / 시사점 / 기타.

본문
{body_rendered}
"""


# ── 2. 사실 정합성 ───────────────────────────────────────────────────────
ERROR_TYPES = ["수치", "시점·범위", "단정·확실성", "본문에 없음", "왜곡·과장"]
FAITH_SCHEMA = {
    "type": "object",
    "properties": {"facts": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "unit": {"type": "string"},
            "fact": {"type": "string"},
            "supported": {"type": "boolean"},
            "evidence_section": {"type": "string"},
            "evidence": {"type": "string"},
            "error_type": {"type": "string", "enum": ERROR_TYPES + ["없음"]},
        },
        "required": ["unit", "fact", "supported", "evidence_section", "evidence", "error_type"]}}},
    "required": ["facts"],
}


def faith_prompt(body_rendered: str, units: list[str]) -> str:
    u = "\n".join(f"[U{i + 1}] {t}" for i, t in enumerate(units))
    return f"""아래는 연구보고서의 본문과, 같은 보고서의 요약이다. 요약은 [U1], [U2] 같은 단위로 나뉘어 있다.

할 일
1. 요약 단위마다 더 쪼갤 수 없는 원자 사실로 나눈다. 제목·라벨만 있는 단위(예: "[ 주거용 부동산 시장 ]")는 사실이 없으므로 건너뛴다.
2. 원자 사실마다 본문에 근거가 있는지 판정한다(supported).
   - 근거가 있으면 evidence_section 에 절 표시, evidence 에 본문 근거 구절을 80자 이내로 그대로 인용한다.
   - 근거가 없거나 어긋나면 supported=false 로 두고 가장 가까운 절과 구절을 적는다. 찾을 수 없으면 evidence_section="없음".
3. supported=false 이면 error_type 을 고른다: {", ".join(ERROR_TYPES)}. supported=true 이면 "없음".
   - 전망·추정을 단정으로 바꾼 것은 "단정·확실성", 값·단위·증감 방향이 다르면 "수치", 기준 시점·대상 범위가 다르면 "시점·범위".

본문
{body_rendered}

요약
{u}
"""


# ── 3. 핵심 커버리지 ─────────────────────────────────────────────────────
COVER_SCHEMA = {
    "type": "object",
    "properties": {"keyfacts": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "covered": {"type": "boolean"},
            "detail_missing": {"type": "boolean"},
            "units": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["id", "covered", "detail_missing", "units"]}}},
    "required": ["keyfacts"],
}


def cover_prompt(keyfacts: list[dict], units: list[str]) -> str:
    k = "\n".join(f"[{x['id']}] {x['text']}" for x in keyfacts)
    u = "\n".join(f"[U{i + 1}] {t}" for i, t in enumerate(units))
    return f"""아래는 본문에서 뽑은 핵심 사실 목록과, 요약이다.

핵심 사실마다 요약에 그 **핵심 주장**이 들어 있는지 판정하라(covered).
- 표현이 달라도, 여러 요약 단위에 나뉘어 있어도 같은 주장이면 covered=true.
- 핵심 주장은 담겼지만 수치·시점 같은 세부가 빠졌으면 covered=true, detail_missing=true.
- 주장 자체가 없거나 반대로 쓰였으면 covered=false, detail_missing=false.
- covered=true 이면 그 내용을 담은 요약 단위(U1 등)를 units 에 모두 적는다. false 이면 빈 목록.
- 모든 핵심 사실 id 에 대해 하나씩 답한다.

핵심 사실
{k}

요약
{u}
"""
