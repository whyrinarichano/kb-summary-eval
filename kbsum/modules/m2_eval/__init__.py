"""모듈2 — 평가.

확정한 4개 지표(00기획/03_01_확정_평가방법론.md)를 보고서 단위로 잰다.

  sections.py  본문을 절로 나눈다 (정보 쏠림의 단위)
  llm.py       LLM 호출 (claude CLI headless). 응답 캐시로 재실행 시 이어서 한다
  prompts.py   판정 프롬프트 3종과 JSON 스키마: 핵심 사실 추출 / 정합성 / 커버리지
  metrics.py   판정 결과 → 사실 정합성, 핵심 커버리지, 간결성, 정보 쏠림 (결정적 계산)
  run.py       dataset.json → results.jsonl, scores.csv, eval_stats.json
"""
