# KB 경영연구소 연구보고서 요약 AI 성능 평가

KB금융지주 경영연구소 연구보고서(418건)를 수집·정제하고, 담당자 요약과 요약 AI의 요약을 같은 기준으로 평가한 뒤, 평가 결과로 요약 AI의 지시문을 개선하는 코드와 결과입니다.

## 1. 폴더 구성

| 폴더 | 내용 | 설명서 |
|---|---|---|
| `data_kb_reports/` | 데이터: 수집 목록, 정제 데이터셋의 통계와 검수 결과 | [README](data_kb_reports/README.md) |
| `module1_dataset_build/` | 모듈 1 데이터 구축: 수집, 요약·본문 분리, 도표 탐지와 해석, 유형 분류 | [README](module1_dataset_build/README.md) |
| `module2_evaluation/` | 모듈 2 진단·평가: 정합성, 커버리지, 커버리지 맵, 유형별 평가 질문 | [README](module2_evaluation/README.md) |
| `module3_eval_ui/` | 모듈 3 평가 화면: 평가 질문을 기준으로 등록하고 실행하는 화면(시연), 사람 검수 화면 | [README](module3_eval_ui/README.md) |
| `module4_loop_engineering/` | 모듈 4 루프 엔지니어링: 평가 결과로 요약 AI의 지시문 개선 | [README](module4_loop_engineering/README.md) |
| `kbsum/` | 모듈 공통 파이썬 패키지 (모든 모듈의 코드) | [상세 문서](docs/kbsum_상세.md) |
| `tests/` | 테스트 (네트워크 없이 실행) | |
| `remote/` | GPU 서버(Colab, RunPod)에서 도표 탐지를 돌리는 스크립트 | |
| `docs/` | 수집·분리 방식의 상세 설명 | |

모듈 폴더에는 그 모듈의 실행 설정(`configs/`)과 결과(`results/`)가 있고, 코드는 `kbsum/modules/` 아래에 있습니다. 모듈별 README에 코드 위치를 적었습니다.

```
data_kb_reports/
  kb_reports/            수집 결과 (목록, 서지 정보, 파일 해시)
  kb_dataset/            정제 결과 (통계, 요약 특징, 검수 결과)
module1_dataset_build/configs/      수집·정제 설정
module2_evaluation/configs/, results/
module3_eval_ui/app/, images/
module4_loop_engineering/configs/, results/
kbsum/
  cli.py                 진입점 (kbsum crawl, split, profile, eval ...)
  core/                  공통 (HTTP, 설정 읽기, 로그, 입출력)
  modules/m1_dataset/    모듈 1 코드
  modules/m2_eval/       모듈 2 코드 (salience/ 아래에 모듈 4 코드)
  modules/m3_report/     평가 결과 분해
```

## 2. 데이터 확인법

저장소에 있는 파일만으로 바로 볼 수 있는 것입니다.

| 보고 싶은 것 | 파일 |
|---|---|
| 수집한 보고서 목록 (제목, 분야, 발간일, 첨부 파일) | `data_kb_reports/kb_reports/reports.jsonl` |
| 받은 PDF의 MD5 (같은 파일인지 확인) | `data_kb_reports/kb_reports/manifest.json` |
| 정제 데이터셋 418건 (요약 글, 본문 글, 쪽 범위) | `data_kb_reports/kb_dataset/all/dataset.json` |
| 정제 결과 요약 (건수, 요약 유무, 경계 방식) | `data_kb_reports/kb_dataset/all/stats.json` |
| 보고서별 요약 특징 29개와 유형 | `data_kb_reports/kb_dataset/all/profile.csv` |
| 보고서별 요약·본문 쪽 범위 | `data_kb_reports/kb_dataset/all/review.csv` |
| 요약이 없는 보고서 105건 | `data_kb_reports/kb_dataset/all/no_summary.csv` |
| 경계 규칙과 사람 검수의 일치도 | `data_kb_reports/kb_dataset/split_eval/split_eval.json` |
| 평가 결과 (정합성, 커버리지) | `module2_evaluation/results/layout/eval_stats.json`, `scores.csv` |
| 유형별 평가 질문의 결과 | `module2_evaluation/results/salience/salience.md` |

```bash
# 건수 확인
python -c "import json;d=json.load(open('data_kb_reports/kb_dataset/all/stats.json'));print(json.dumps(d,ensure_ascii=False,indent=1)[:800])"
# 요약 유형별 건수
python -c "import csv,collections;print(collections.Counter(r['summary_type'] for r in csv.DictReader(open('data_kb_reports/kb_dataset/all/profile.csv',encoding='utf-8-sig'))))"
```

**정제 데이터셋은 `data_kb_reports/kb_dataset/all/dataset.json`에 있습니다** (418건, 요약 글과 본문 글, 쪽 범위, 품질 표시). 원문 PDF와 본문에서 나온 판정 캐시는 올리지 않았습니다. PDF는 3장의 순서로 다시 받을 수 있고, 같은 파일인지는 `manifest.json`의 MD5로 확인합니다.

## 3. 재실행 방법

### 3-1. 준비

```bash
git clone <이 저장소> && cd kb-summary-eval
python -m venv .venv && source .venv/bin/activate      # Python 3.10 이상
pip install -e ".[dev,pdf]"                            # 수집, 분리, 테스트
pip install -e ".[topic]"                              # 커버리지 맵, 주제 구역, 평가 질문 (임베딩)
pytest -q                                              # 네트워크 없이 51개 테스트
```

- 평가와 개선은 Claude를 `claude` 명령(Claude Code CLI)으로 호출합니다. `claude` 로그인이 되어 있어야 합니다.
- 모든 호출 결과는 `results/*/cache/`에 저장됩니다. 중간에 멈춰도 같은 명령을 다시 실행하면 이어서 진행합니다.
- 설정 파일 안의 경로는 설정 파일 위치를 기준으로 한 상대 경로입니다. 명령은 저장소 루트에서 실행합니다.
- 주제 구역(KG-Neighbor)은 셀렉트스타 공식 구현을 따로 설치합니다: `pip install -e <github.com/selectstar-ai/KG_Neighbor 를 받은 폴더>`
- 도표 영역 탐지(DocLayout-YOLO)는 GPU 서버에서 실행합니다: `pip install -e ".[gpu]"`, `remote/` 참고.

### 3-2. 모듈 1: 수집과 정제

```bash
# ① 수집 (요청 간격 1.5초 이상, 418건에 약 30분). 시험은 run_crawl_smoke.yaml (18건)
kbsum crawl --config module1_dataset_build/configs/run_crawl.yaml
#    → data_kb_reports/kb_reports/{reports.jsonl, manifest.json, pdf/}

# ② 요약·본문 분리 (규칙 기반, 언어모델 없음)
kbsum split --config module1_dataset_build/configs/run_split_all.yaml
#    → data_kb_reports/kb_dataset/all/{dataset.json, review.csv, stats.json}
#    PDF가 없는 1건 때문에 종료 코드 1이 정상입니다.

# ③ 요약 특징과 유형 분류
kbsum profile --config module1_dataset_build/configs/run_profile_all.yaml
#    → data_kb_reports/kb_dataset/all/{profile.csv, profile_stats.json}

# ④ 사람 검수 화면 (경계, 도표 상자). http://127.0.0.1:8765
kbsum review --config module1_dataset_build/configs/run_review.yaml

# ⑤ 경계 규칙의 정확도 (사람 검수 결과가 있을 때)
kbsum split-eval --config module1_dataset_build/configs/run_split_eval.yaml

# ⑥ 도표 영역 탐지 (GPU 서버) → 보정 → 도표 해석 → 해석을 본문에 넣은 판
kbsum dla --config module1_dataset_build/configs/run_dla_layout_all.yaml
kbsum fig-refine --config module1_dataset_build/configs/run_fig_refine_all.yaml
kbsum figures-vlm --config module1_dataset_build/configs/run_figures_claude_sample30.yaml
kbsum split --config module1_dataset_build/configs/run_split_fig.yaml
kbsum fig-eval --config module1_dataset_build/configs/run_fig_eval.yaml
```

사람 검수 결과(경계, 도표 상자)는 본문 일부가 들어 있어 저장소에 없습니다. ①~③은 검수 결과 없이 실행되고, 이 경우 경계는 규칙의 결과를 씁니다.

### 3-3. 모듈 2: 평가

```bash
# 정합성, 커버리지, 간결성 (요약 있는 313건. 시험은 run_eval_pilot.yaml 3건)
kbsum eval --config module2_evaluation/configs/run_eval_layout.yaml
#    → module2_evaluation/results/layout/{eval_stats.json, scores.csv}

# 평가 결과를 유형, 위치, 사실 종류, 오류 원인으로 분해
kbsum insights --config module2_evaluation/configs/run_insights_reviewed.yaml

# 커버리지 맵: 요약이 본문의 어느 위치를 담는가 (임베딩만 사용)
python -m kbsum.modules.m2_eval.skew_map --dataset data_kb_reports/kb_dataset/all/dataset.json \
    --profile data_kb_reports/kb_dataset/all/profile.csv --out module2_evaluation/results/skew_map

# 주제 구역 (kNN, SNN, KG-Neighbor 비교)
kbsum topic-compare --config module2_evaluation/configs/run_topic_official.yaml

# 유형별 평가 질문: 길이별 요약 → 질문 생성 → 묶기 → 문서별 답과 정답 사실 → 판정
python -m kbsum.modules.m2_eval.salience.run --config module2_evaluation/configs/run_salience.yaml
#    → module2_evaluation/results/salience/{questions.json, salience.md, salience_map.png}
```

### 3-4. 모듈 3: 평가 화면

```bash
open module3_eval_ui/app/index.html        # 설치 없이 브라우저에서 열림
```

### 3-5. 모듈 4: 루프 엔지니어링

```bash
# 진단 기반 지시문 개선 루프 (개발 9건에서 2회 수정, 시험 24건에서 확인)
python -m kbsum.modules.m2_eval.salience.agent_loop --config module4_loop_engineering/configs/run_agent_loop.yaml --stage all
#    → module4_loop_engineering/results/salience_agent/agent_loop.json

# 유형별 요약 방식을 반영한 지시문과 위치 배분 지시 (시험 32건)
python -m kbsum.modules.m2_eval.salience.profile_agents --config module4_loop_engineering/configs/run_profile_agents.yaml --stage all
#    → module4_loop_engineering/results/profile_agents/stats.json
```

모듈 4는 모듈 2의 평가 질문 결과(`module2_evaluation/results/salience/`)를 입력으로 씁니다. 모듈 1 → 모듈 2 → 모듈 4 순서로 실행합니다.

### 3-6. 실행 순서와 소요

| 순서 | 단계 | 필요한 것 | 비고 |
|---|---|---|---|
| 1 | 수집 | 네트워크 | 약 30분 |
| 2 | 분리, 유형 분류 | PDF | 수 분, 언어모델 없음 |
| 3 | 도표 탐지 | GPU 서버 | 선택. 없으면 글자층만으로 진행 |
| 4 | 평가 | `claude` 로그인 | 313건, 캐시로 이어서 실행 |
| 5 | 평가 질문 | `claude` 로그인, 임베딩 | 60건 |
| 6 | 루프 엔지니어링 | `claude` 로그인 | 시험 24건, 32건 |

## 4. 주요 결과

| 항목 | 값 |
|---|---|
| 정제 데이터셋 | 418건 (요약 있음 313, 없음 105) |
| 요약·본문 경계 | 418건 사람 검수. 규칙과 네 경계 모두 일치 413건 (98.8%) |
| 도표 영역 탐지 | F1 0.984 (사람 검수 548쪽) |
| 평가 질문 세트 | 31개 (정기 시황 11, 이슈 정리형 10, 이슈 제언형 10) |
| 지시문 개선 | 평가 질문의 답변 가능성 0.431 → 0.559 (시험 24건, 정합성 0.972 → 0.981) |
| 요약 방식 반영 | 담당자 요약과의 위치 분포 거리 0.417 → 0.278 (시험 32건) |

평가의 판정은 언어모델(Claude)이 사실 단위로 한 것입니다. 313건의 정합성·커버리지는 Claude Sonnet, 모듈 4의 실험은 Claude Opus로 판정했습니다.

### 도표 해석 확인 실험 (2026-12-14 추가)

도표를 Claude Sonnet으로 해석해 본문 위치에 넣으면 요약의 정합성이 오른다. 같은 보고서를 해석 전과 후로 짝지어 비교하였다.

| 검정 | 지표 | 전 → 후 | 유의확률 |
|---|---|---|---|
| 시범 30 + 추가 17 = 47건 | 정합성 | 0.901 → 0.918 | 0.004 |
| | 커버리지 | 0.563 → 0.540 | 0.174 |
| 새로 뽑은 47건 (시범 표본과 겹치지 않음) | 정합성 | 0.883 → 0.894 | 0.071 |

- 표본 수 47건은 시범 표본 30건의 효과 크기로 계산하였고, 표본과 검정 방법은 결과를 보기 전에 고정하였다.
- 커버리지는 도표의 핵심 사실이 분모와 분자에 함께 더해지므로 유의한 차이가 없는 것이 예상한 범위이다.
- 도표 해석은 요약이 있는 보고서 312건 가운데 77건(도표 2,311개)에 수행하였다. 수행 환경의 모델 호출 한도 때문에 전체를 해석하지는 못하였고, 나머지 보고서의 도표는 PDF 글자층의 글자로 대신하였다.

상세는 [docs/도표해석_확인실험.md](docs/도표해석_확인실험.md).

## 5. 원문 데이터 취급

- KB 경영연구소 원문 PDF는 저장소에 올리지 않습니다. 정제 데이터셋(`dataset.json`)의 요약과 본문은 KB 경영연구소의 저작물이며, 본 과제의 평가 목적으로만 실었습니다.
- 작성자별 점수는 올리지 않습니다.
- 수집은 요청 간격을 두고, 접근 거부가 반복되면 멈추며 우회하지 않습니다.
