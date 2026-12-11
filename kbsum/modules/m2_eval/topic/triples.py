"""문장별 KG 트리플 추출. KG-Neighbor 논문의 3단계(개체 → 관계 → 비평)를 한 번의 호출 안에서 순서대로 하게 한다
(논문은 단계마다 따로 호출). 보고서 하나의 핵심 사실(K)과 요약 사실(F)을 한 번에 넣어 같은 이름 규칙을 쓰게 한다.

보고서끼리 트리플이 글자까지 같아야 유사도가 생기므로, 이름 규칙과 닫힌 술어 목록이 핵심이다.
수치·날짜는 이름에 넣지 않는다(같은 주제의 다른 달 보고서가 같은 트리플을 갖게 하려는 것).
"""

from __future__ import annotations

import re

PROMPT_VERSION = "kg0.1"
PREDICATES = ["유형", "추세", "지역", "원인", "영향", "전망", "대상", "주체", "시행", "포함", "비교", "제언"]
ENTITY_TYPES = ["지표", "시장_부문", "지역", "주체", "정책_제도", "산업_기술", "상품_서비스", "사건", "상태"]
STATES = ["상승", "하락", "보합", "확대", "축소", "둔화", "반등", "증가", "감소", "개선", "악화", "지속", "전환"]

SYSTEM = (
    "너는 금융 연구보고서 문장에서 지식 그래프 트리플을 뽑는 추출기다. 요약하지 않고, 문장에 명시된 내용만 구조화한다. "
    "출력은 지정한 JSON 스키마만 따른다."
)

SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "triples": {"type": "array", "items": {
                "type": "object",
                "properties": {"s": {"type": "string"}, "p": {"type": "string", "enum": PREDICATES}, "o": {"type": "string"}},
                "required": ["s", "p", "o"]}},
        },
        "required": ["id", "triples"]}}},
    "required": ["items"],
}


def prompt(items: list[tuple[str, str]]) -> str:
    lines = "\n".join(f"[{i}] {t}" for i, t in items)
    return f"""아래는 한 연구보고서에서 나온 문장들이다. 문장마다 (주어, 술어, 목적어) 트리플을 2~6개 뽑아라.

순서대로 한다
1. 개체 추출: 문장에 나온 개체를 찾아 표준 이름을 정한다. 유형은 {", ".join(ENTITY_TYPES)} 중 하나.
2. 관계 연결: 개체 쌍을 술어 목록의 술어로 잇는다. 술어 목록: {", ".join(PREDICATES)}
   - 추세·전망의 목적어는 상태값 하나: {", ".join(STATES)}
   - 각 개체마다 (개체, 유형, 개체유형) 트리플을 하나 넣는다.
3. 비평: 문장에 근거 없는 트리플, 같은 내용의 중복, 표기만 다른 개체를 고친다. 고친 결과만 낸다.

이름 규칙 (보고서끼리 같은 트리플이 되도록 가장 중요)
- 띄어쓰기 대신 밑줄: 주택매매가격, 아파트_전세가격, 기준금리, 가계대출, 수도권, 미국_연준
- 수치·날짜·기간은 이름에 넣지 않는다 ("0.13%", "2월", "17개월" 금지).
- 같은 대상은 늘 같은 이름: "집값", "주택가격" → 주택매매가격 / "美 연준", "Fed" → 미국_연준.
- 보고서 자신(본 보고서, 필자)은 개체로 쓰지 않는다.

문장 (id 마다 하나씩 모두 답한다)
{lines}
"""


def norm(x: str) -> str:
    x = re.sub(r"[\s\-·/]+", "_", (x or "").strip()).strip("_")
    return re.sub(r"\d[\d.,%]*", "", x).strip("_") or x


def to_set(triples: list[dict], drop_type: bool = False) -> set[tuple[str, str, str]]:
    out = set()
    for t in triples:
        if t.get("p") not in PREDICATES or (drop_type and t["p"] == "유형"):
            continue
        s, o = norm(t.get("s", "")), norm(t.get("o", ""))
        if s and o:
            out.add((s, t["p"], o))
    return out
