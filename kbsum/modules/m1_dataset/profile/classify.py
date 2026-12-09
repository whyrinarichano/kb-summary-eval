"""요약 유형 분류 (규칙 기반, LLM 없음).

1단계. 보고서 성격 — 메타데이터로 정한다 (결정적)
  periodic   정기 시황 리포트: 월간 주택·부동산시장 리뷰, 분기 상업용부동산 리뷰
  issue      이슈 보고서: 지식비타민, Executive Summary 보고서, 경영메모 등

2단계. 요약의 기능 — 이슈 보고서만 텍스트로 가른다
  insight    제언형: 요약 뒷부분 25%에 시사점·제언 어휘(시사, 필요, 과제, 대응, 전략, 유의, 필수 …)가 1개 이상
  digest     정리형: 현황·사례·전망을 정리하고 "그래서 무엇을"은 말하지 않는다

  → 요약 유형(summary_type): periodic_brief / issue_insight / issue_digest

보조 축 (유형이 아니라 평가 설계에 쓰는 특징)
  relation   본문과의 관계: 글자 10-gram 이 본문에 그대로 있는 비율
             extractive 0.5 이상 / mixed / abstractive 0.25 미만 / unmeasured(글자 깨짐·띄어쓰기 소실)
  format     labeled(상위 항목 절반 이상이 [라벨] 또는 '라벨 :') / bullet / prose('~다.' 종결 절반 이상)

표면 특징(라벨, 수치 밀도)만으로 정기 시황을 가르려 했으나, 2023~2024 '주택시장 개요' 양식은
라벨이 없고 2019~2021 양식은 수치 밀도가 낮아 실패했다. 그래서 1단계는 메타데이터로 둔다.
"""

from __future__ import annotations

import re
from typing import Any

PERIODIC_SERIES = {"주택·부동산시장리뷰", "상업용부동산리뷰"}
INSIGHT_IMPL = 1   # 튜닝 표본 20건에서 2 → 1 로 낮춤 (제언형을 정리형으로 놓친 4건)
EXTRACTIVE_HI = 0.5
EXTRACTIVE_LO = 0.25
LABELED = 0.5
PROSE = 0.5


def report_type(f: dict[str, Any]) -> str:
    return "periodic" if f.get("series") in PERIODIC_SERIES else "issue"


def function_type(f: dict[str, Any]) -> str:
    return "insight" if f["impl_in_tail"] >= INSIGHT_IMPL else "digest"


def summary_type(f: dict[str, Any]) -> str:
    if report_type(f) == "periodic":
        return "periodic_brief"
    return f"issue_{function_type(f)}"


def relation_type(f: dict[str, Any]) -> str:
    flags = f.get("quality_flags") or ""
    if "spacing_lost" in flags or "broken_glyphs" in flags:
        return "unmeasured"
    x = f["extractive_ratio"]
    if x >= EXTRACTIVE_HI:
        return "extractive"
    if x < EXTRACTIVE_LO:
        return "abstractive"
    return "mixed"


def format_type(f: dict[str, Any]) -> str:
    if f["sentence_end_ratio"] >= PROSE:
        return "prose"
    if f["label_ratio"] >= LABELED:
        return "labeled"
    return "bullet"


def classify(f: dict[str, Any]) -> dict[str, str]:
    return {"report_type": report_type(f), "summary_type": summary_type(f),
            "relation_type": relation_type(f), "format_type": format_type(f)}


# ── 요약 없는 보고서의 사유 ─────────────────────────────────────────────
UNHEADED_LEAD_IDS = {"2000348", "2000390", "2000428"}   # 1쪽 첫머리에 제목 없는 요약 상자 (수동 확인)


def no_summary_reason(r: dict[str, Any]) -> str:
    """요약이 없다고 판정된 보고서가 왜 없는지. 평가 대상에서 빼는 근거로 쓴다."""
    t = r.get("title") or ""
    if r.get("separate_summary_pdf"):
        return "separate_pdf"          # 요약이 별도 PDF로 첨부됨
    if r["report_id"] in UNHEADED_LEAD_IDS:
        return "unheaded_lead"         # 제목 없는 요약 상자, 경계 규칙으로 못 잡음
    if r.get("series") in ("FOCUS ISSUE", "CEO MEMO", "KB경영메모") or "FOCUS ISSUE" in (r.get("body_text") or "")[:200]:
        return "short_format"          # 짧은 칼럼·메모 형식, 요약을 두지 않는 양식
    if re.search(r"금통위|통화정책|FOMC", t):
        return "short_format"
    if (r.get("body_text") or "").lstrip().startswith("Contents"):
        return "contents_only"         # 요약 대신 목차(Contents) 페이지
    if re.search(r"은퇴|자산관리|기초다지기|여행|Hands-On|데이터를 알아야|발표자료|세미나|reInvent|GTC", t):
        return "guide_or_event"        # 가이드북, 매뉴얼, 행사·세미나 정리
    return "body_first"                # 요약 없이 본문부터 시작
