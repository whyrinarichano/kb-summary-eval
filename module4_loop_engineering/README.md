# module4: 루프 엔지니어링 (요약 AI 개선)

평가 결과를 근거로 요약 AI의 지시문을 고치고, 같은 기준으로 다시 평가합니다.

| 항목 | 위치 |
|---|---|
| 코드 | [`kbsum/modules/m2_eval/salience/`](../kbsum/modules/m2_eval/salience/README.md) (`agent_loop.py`, `profile_agents.py`, `gepa_author.py`) |
| 설정 | `configs/` |
| 결과 | `results/` |
| 입력 | 모듈 1의 데이터셋, 모듈 2의 평가 질문 결과(`module2_evaluation/results/salience/`) |

요약 AI는 고객의 실제 서비스가 아니라, 같은 조건의 비교를 위해 Claude Opus에 지시문을 준 평가용 에이전트입니다.

## 실험

| 실험 | 설정 | 실행 | 상태 |
|---|---|---|---|
| 진단 기반 지시문 개선 루프 | `run_agent_loop.yaml` | `python -m kbsum.modules.m2_eval.salience.agent_loop --config module4_loop_engineering/configs/run_agent_loop.yaml --stage all` | 완료 |
| 유형별 요약 방식을 반영한 지시문, 위치 배분 지시 | `run_profile_agents.yaml` | `python -m kbsum.modules.m2_eval.salience.profile_agents --config module4_loop_engineering/configs/run_profile_agents.yaml --stage all` | 완료 |
| 위 실험의 확대판 (시험 73건) | `run_profile_agents_large.yaml` | 같은 명령 | 실행 전 |
| GEPA 공식 패키지로 담당자 요약에 맞춘 지시문 개선 | `run_gepa_author.yaml` | `python -m kbsum.modules.m2_eval.salience.gepa_author --config module4_loop_engineering/configs/run_gepa_author.yaml --group A1 --stage prep` | 코드 작성, 실행 전 |

## 진단 기반 지시문 개선 루프

평가 → 진단(증상, 원인, 근거, 수정 방향) → 지시문 수정 → 같은 질문으로 재평가를 반복합니다. 평가 질문과 문서별 정답 사실은 회차 간에 고정합니다. 길이 상한은 300어절로 고정합니다.

채택 규칙(실행 전에 정함): 정합성이 처음 지시문보다 0.02 넘게 떨어지지 않고 길이 초과가 없는 지시문 중 평가 질문의 답변 가능성이 가장 높은 것.

시험 24건 (담당자 요약 있음 12건, 없음 12건), 같은 문서 비교:

| 지표 | 처음 지시문 | 채택 지시문 | p (Wilcoxon) |
|---|---|---|---|
| 평가 질문의 답변 가능성 | 0.431 | 0.559 | < 0.001 |
| 정합성 | 0.972 | 0.981 | 0.12 |
| 커버리지 | 0.890 | 0.921 | 0.03 |
| 요약 길이 (어절) | 225 | 260 | < 0.001 |

근거: `results/salience_agent/agent_loop.json`

## 유형별 요약 방식을 반영한 지시문

유형별로 담당자 요약의 위치 분포, 사실 종류별 포함 비율, 형식 값을 얻어 지시문에 반영합니다. 시험 32건(세부 유형별 8건)은 이 값을 얻을 때 보지 않습니다.

| 조건 | 위치 분포 거리 ↓ | 담은 본문 문장 겹침 ↑ | 형식 거리 ↓ |
|---|---|---|---|
| 간단한 지시문 | 0.417 | 0.313 | 0.452 |
| 자기 유형의 요약 방식을 반영한 지시문 | 0.278 | 0.516 | 0.249 |
| 다른 유형의 요약 방식을 준 지시문 | 0.337 | 0.461 | 0.368 |

위치 배분 지시("앞쪽 위주", "고르게", "뒤쪽 위주")를 주면 요약이 본문 뒤 1/3에 둔 비중이 21%, 26%, 42%로 바뀌었습니다.

근거: `results/profile_agents/stats.json`

## 해석할 때 유의할 점

- 채택 지시문의 요약이 평균 36어절 더 깁니다. 답변 가능성의 상승에는 길이의 영향이 들어 있습니다.
- 채택 지시문은 유형별로 담을 항목을 명시하며, 이 항목은 평가 질문의 항목과 대응합니다.
- 요약, 진단, 판정이 모두 Claude Opus입니다.
- 정기 시황의 시험 문서는 4건입니다.
- 요약문, 지시문, 문서별 판정은 KB 본문에서 나온 글이라 저장소에 없습니다. 집계 수치만 있습니다.
