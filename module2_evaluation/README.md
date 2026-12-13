# module2: 진단 및 평가

담당자 요약과 요약 AI의 요약을 같은 기준으로 평가합니다.

| 항목 | 위치 |
|---|---|
| 코드 | [`kbsum/modules/m2_eval/`](../kbsum/modules/m2_eval/README.md), `kbsum/modules/m3_report/` |
| 설정 | `configs/` |
| 결과 | `results/` |

## 평가 항목

| 평가 항목 | 판단 기준 | 측정 방법 | 실행 |
|---|---|---|---|
| 정합성 | 요약의 사실이 본문(도표 포함)에 근거하는가 | 요약을 사실 단위로 나누어 근거 유무 판정 | `kbsum eval` |
| 커버리지 | 본문의 핵심 사실을 요약이 담았는가 | 요약을 보지 않고 본문에서 핵심 사실을 추출해 고정한 뒤 포함 여부 판정 | `kbsum eval` |
| 커버리지 맵 (위치) | 요약이 본문의 앞, 가운데, 뒤 중 어디를 담는가 | KURE-v1 임베딩으로 요약 항목을 본문 문장에 대응 | `python -m kbsum.modules.m2_eval.skew_map` |
| 커버리지 맵 (주제) | 본문의 주제 구역 중 어떤 주제를 담고 빼는가 | 사실 구조로 보정한 주제 묶음(KG-Neighbor)의 구역별 포함 비율 | `kbsum topic-compare` |
| 유형별 평가 질문 | 그 유형의 요약이 답해야 할 질문에 답하는가 | 유형별 고정 질문 31개의 질문별 답변 가능성 | `python -m kbsum.modules.m2_eval.salience.run` |

```bash
kbsum eval --config module2_evaluation/configs/run_eval_layout.yaml
kbsum insights --config module2_evaluation/configs/run_insights_reviewed.yaml
kbsum topic-compare --config module2_evaluation/configs/run_topic_official.yaml
python -m kbsum.modules.m2_eval.salience.run --config module2_evaluation/configs/run_salience.yaml
```

## 설정

| 설정 | 내용 |
|---|---|
| `run_eval_pilot.yaml` | 시험 3건 |
| `run_eval_all.yaml`, `run_eval_layout.yaml` | 313건 평가 (규칙 기반 정제본, 레이아웃 기반 정제본) |
| `run_eval_fig*.yaml` | 도표 해석을 본문에 넣은 판의 평가 |
| `run_eval_reviewed.yaml`, `run_insights_reviewed.yaml` | 사람이 경계를 확정한 135건의 평가와 분해 |
| `run_topic_*.yaml` | 주제 구역 방법 비교 |
| `run_salience*.yaml` | 유형별 평가 질문 |
| `run_review2.yaml` | 사람 검증 화면 (판정 검증, 질문 타당성 등) |

## 결과 파일

| 경로 | 내용 |
|---|---|
| `results/layout/eval_stats.json`, `scores.csv` | 313건의 정합성, 커버리지, 간결성 |
| `results/reviewed/insights/` | 유형, 위치, 사실 종류, 오류 원인별 분해 |
| `results/skew_map/` | 위치 분포 |
| `results/reviewed/topic_official/` | 주제 구역 비교 (kNN, SNN, KG-Neighbor) |
| `results/salience/salience.md`, `salience_map.png` | 유형별 평가 질문과 질문별 답변 가능성 |
| `results/compare/` | 정제 방식에 따른 평가 변화 |

본문에서 나온 글(핵심 사실, 근거 인용, 질문의 답)과 호출 캐시는 저장소에 없습니다. 수치와 그림만 있습니다.

## 결과 요약 (담당자 요약 313건)

| 세부 유형 | 건수 | 정합성 | 커버리지 |
|---|---|---|---|
| 부동산시장 리뷰 (옛 형식) | 82 | 0.930 | 0.511 |
| 주택시장 리뷰 (새 월간) | 39 | 0.821 | 0.812 |
| 이슈 정리형 (일반) | 37 | 0.884 | 0.604 |
| 이슈 제언형 (일반) | 80 | 0.875 | 0.582 |
| 이슈 제언형 (지식비타민) | 69 | 0.916 | 0.615 |

세부 유형 사이의 차이는 유의합니다(Kruskal-Wallis, p < 0.001). 이 값은 Claude Sonnet의 판정입니다.

## 유의

- 평가는 `claude` 명령으로 호출합니다. 결과는 캐시에 저장되어 중간에 멈춰도 이어서 실행됩니다.
- 주제 구역은 KG-Neighbor 공식 구현을 따로 설치해야 합니다.
- 평가 질문 세트는 유형별 20건에서 만들었습니다. 정기 시황 20건은 옛 형식 17건, 새 형식 2건, 상업용 1건입니다.
