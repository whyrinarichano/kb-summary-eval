"""요약 유형 사전 분류. 사람이 검수 화면에서 확정하기 전의 제안값과 그 근거를 낸다.

유형은 보고서 성격(정기/비정기) → 분량(장문) → 요약의 기능(제언/정리) 순서로 정한다.
"""

from __future__ import annotations

TYPES = ["정기 시황", "장문 심층", "이슈 제언", "이슈 정리", "기타"]
PERIODIC_SERIES = {"주택·부동산시장리뷰", "상업용부동산리뷰"}
LONG_PAGES = 30          # 본편 30쪽 이상 (비정기 중 상위 약 5%)
LONG_SUMMARY_PAGES = 3   # 요약이 3쪽 이상
PROFILE_TYPE = {"issue_insight": "이슈 제언", "issue_digest": "이슈 정리", "periodic_brief": "정기 시황"}


def auto_type(rec: dict, profile: dict | None) -> tuple[str, str]:
    """(제안 유형, 근거)."""
    s = rec.get("series") or ""
    if s in PERIODIC_SERIES:
        return "정기 시황", f"시리즈 {s}"
    n = rec.get("n_pages") or 0
    sp = (rec.get("summary_page_end") or 0) - (rec.get("summary_page_start") or 0) + 1 if rec.get("summary_page_start") else 0
    if n >= LONG_PAGES or sp >= LONG_SUMMARY_PAGES:
        return "장문 심층", f"본편 {n}쪽, 요약 {sp}쪽"
    pt = (profile or {}).get("summary_type")
    if pt in PROFILE_TYPE and PROFILE_TYPE[pt] != "정기 시황":
        why = {"이슈 제언": "요약 끝부분에 시사점·제언 표현", "이슈 정리": "시사점 표현 없이 현황·전망 나열"}[PROFILE_TYPE[pt]]
        return PROFILE_TYPE[pt], why
    return "기타", "규칙에 걸리지 않음"
