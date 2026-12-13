# kbsum — 임직원용 보고서 요약 AI 성능 평가

## 1. 기술명

**kbsum**: KB금융지주 경영연구소 연구보고서의 요약 품질을 평가하는 3단 모듈 도구

| 모듈 | 내용 | 문서 |
|---|---|---|
| 모듈 1 정제 | 수집, 요약·본문 분리, 도표 영역 탐지와 해석, 유형 분류 | [kbsum/modules/m1_dataset/README.md](../kbsum/modules/m1_dataset/README.md) |
| 모듈 2 평가 | 정합성, 커버리지, 위치 쏠림, 주제 구역(KG-Neighbor), 핵심 질문 | [kbsum/modules/m2_eval/README.md](../kbsum/modules/m2_eval/README.md) |
| 모듈 3 개선 | 요약 에이전트 루프, 그룹별 에이전트, 균등성 조절 | [kbsum/modules/m2_eval/salience/README.md](../kbsum/modules/m2_eval/salience/README.md) |
| 사람 검수 화면 | 경계, 도표 상자, 유형, 판정 검증, 그래프 해석 등 | [kbsum/modules/m1_dataset/review/README.md](../kbsum/modules/m1_dataset/review/README.md) |

설정 파일(`module*/configs/run_*.yaml`)의 모델은 `opus`입니다.

## 2. 목적

고객은 보고서 요약을 임직원용 AI 서비스로 자동화하려 합니다. 지금은 보고서 작성자가 요약을 직접 씁니다.
그런데 고객 내부에 "어떤 요약이 잘 된 요약인가"의 정의가 없습니다.

이 도구는 세 가지를 합니다.

1. **데이터 구축**: 연구보고서 탭의 모든 보고서를 모으고, 보고서마다 요약과 본문을 나눈 데이터셋을 만듭니다.
2. **평가**: 좋은 요약의 기준을 정하고, 그 기준으로 요약 품질을 정량·정성으로 잽니다.
3. **보고**: 결과와 요약 자동화 시사점을 고객 보고용으로 정리합니다.

범위는 https://www.kbfg.com/kbresearch/report/reportList.do 의 **연구보고서 탭** 전체입니다.
지식비타민 탭과 브랜드보고서 탭은 범위 밖입니다. 다만 연구보고서 탭에 함께 올라온 지식비타민은 범위 안입니다.

## 3. 원리

### 3-1. 구조: 공통과 모듈의 분리

```
kbsum/
  cli.py                 진입점. 서브커맨드(crawl, eval, report)
  core/                  모듈 공통
    http.py              예의 있는 HTTP 클라이언트
    config_file.py       YAML 설정 읽기 (모르는 키는 오류)
    logging.py           stderr 와 파일 로그
    io/jsonl.py          JSONL·JSON 입출력
  modules/
    m1_dataset/          모듈1 데이터 구축
      crawl/             site.py(주소) · parse.py(파싱) · config.py(설정) · run.py(실행)
      split/             extract.py(PDF 줄) · clean.py(정제) · boundary.py(경계) · process.py · run.py
    m2_eval/             모듈2 평가
    m3_report/           모듈3 결과 리포트
data_kb_reports/, module*/   실행 설정(YAML)과 결과 (폴더 구성은 저장소 첫 README 참고)
tests/                   테스트. fixtures 는 오프라인 HTML
```

- 각 모듈은 **설정 파일 하나가 입력의 전부**입니다. 모르는 키는 오류로 멈춥니다. 오타가 조용히 기본값으로 도는 것을 막기 위해서입니다.
- 파싱은 네트워크와 떨어진 순수 함수로 두었습니다. 저장해 둔 HTML로 오프라인 테스트를 돌릴 수 있습니다.

### 3-2. 수집: 사이트를 어떻게 읽는가

사전조사(2026-12-09)에서 확인한 사이트 구조입니다.

| 항목 | 내용 |
|---|---|
| 렌더링 | 서버 렌더링 HTML. JS 실행이 필요 없습니다 |
| 목록 | `POST /kbresearch/report/reportList.do` · `pageIndex`, `searchCategory` · 페이지당 9건 |
| 상세 | `GET /kbresearch/report/reportView.do?reportId=` · 메타, 웹 목차, 첨부 |
| 첨부 | `GET /kbresearch/cmm/fms/FileDown.do?atchFileId=&fileSn=` · `fileSn` 은 0이 아닐 수 있음 |
| 분류 코드 | 거시/경제 106, 글로벌 107, 부동산 103, 산업일반 102, 고객/디지털 105 |
| robots.txt | `/kbresearch/` 를 막지 않음. Crawl-delay 지정 없음 |

### 3-3. 탐지·차단 대응: 사람처럼 천천히

우회가 아니라 **서버에 부담을 주지 않는 속도**로 차단을 피합니다.

- 요청 사이 1.5초 간격 + 0~0.8초 무작위 흔들림. 일정한 박자로 두드리지 않습니다.
- 세션 쿠키(JSESSIONID) 유지, 브라우저와 같은 헤더(User-Agent, Accept-Language, Referer).
- 429·5xx·타임아웃은 지수 백오프로 재시도하고 `Retry-After` 를 따릅니다.
- 403이 3번 연달아 나오면 **멈춥니다**. 프록시 회전 같은 우회는 하지 않습니다.
- 설정에서 간격을 1.0초 미만으로 주면 거부합니다.

### 3-4. 분리·정제: 요약은 손대지 않는다

요약은 평가 대상입니다. 그래서 **텍스트는 PDF 텍스트 레이어에서만** 가져오고 LLM으로 고쳐 쓰지 않습니다.
경계(어디서부터 어디까지가 요약인가)만 규칙으로 찾습니다.

- 요약은 표지(와 목차 쪽) 바로 뒤에서 시작하고 **쪽 경계에서 본문과 갈린다** — 확인한 보고서 전부에서 그랬습니다.
- 줄마다 좌표·글자 크기·굵기를 받아, 본문보다 큰 번호 제목(`1.`, `Ⅰ.`)이나 큰 대괄호 제목(`[오피스]`)을 장 제목으로 봅니다.
- 차트가 벡터라 축 숫자·범례가 텍스트로 쏟아집니다. 본문보다 작은 짧은 조각, 숫자·기호가 대부분인 줄은 차트로 보고 뺍니다.

| 판정 | 규칙 | 예 |
|---|---|---|
| `heading` | p2~p5 의 요약 제목 줄. 두 쪽에 있으면 불릿이 많은 쪽 | `< 요 약 >`, `[Executive Summary]`, `부동산시장 동향 <Summary>`, `상업용부동산 시장 요약` |
| `toc_repeat` | 표지 목차 항목이 요약에 한 번, 본문 장 제목으로 또 한 번 | 알파세대 (제목 없는 요약) |
| `overview` | p2~p4 의 "~개요" 제목 | `주택시장 개요`, `상업용 부동산시장 개요` |
| `none` | 위 셋 모두 아님 → `has_summary=false` | CEO MEMO, FOCUS ISSUE |

## 4. 상세 설명

### 4-1. 설치

```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

### 4-2. 실행

```bash
# 시험: 목록 2쪽(18건)
kbsum crawl --config module1_dataset_build/configs/run_crawl_smoke.yaml

# 전체: 연구보고서 탭 전 페이지
kbsum crawl --config module1_dataset_build/configs/run_crawl.yaml

# 분리·정제: 개발 표본 10건 → 검증 표본 30건 (개발 표본 제외 층화 추출)
uv pip install -e ".[pdf]"
kbsum split --config module1_dataset_build/configs/run_split_dev10.yaml
kbsum split --config module1_dataset_build/configs/run_split_test30.yaml

# 전수 분리 → 요약 프로파일(특징·유형)
kbsum split --config module1_dataset_build/configs/run_split_all.yaml
kbsum profile --config module1_dataset_build/configs/run_profile_all.yaml

# 사람 검수(모듈1): 브라우저에서 http://127.0.0.1:8765
#   /boundary  왼쪽 PDF, 오른쪽 분리 결과. 요약·본문 쪽 범위를 고쳐 저장 → annotations/boundary.json, .csv
#   /figures   쪽 이미지 위에 드래그로 표·그래프·이미지 상자 → annotations/figures.json, .csv (자동 저장)
kbsum review --config module1_dataset_build/configs/run_review.yaml
kbsum figures --config module1_dataset_build/configs/run_figures.yaml   # 상자를 잘라 LLM이 해석 → figures_described.json
kbsum split --config module1_dataset_build/configs/run_split_all.yaml   # 검수 경계(상태 확인·수정)를 덮어쓰고, 그림 해석을 records.figures 에 붙임

# 분리 규칙 정확도: 검수 정답(쪽 범위) vs 자동 규칙. dev(규칙을 만들 때 본 135건)와 test(이후 검수분)를 나눠 센다
kbsum split-eval --config module1_dataset_build/configs/run_split_eval.yaml   # → kb_dataset/split_eval/split_eval.json, .csv

# 도표 정제(모듈1): 영역 탐지 → 해석 → 품질 측정. 계획과 GPU 선택은 00기획 밖 01기술조사/모듈1/모듈1_도표정제_실행계획.md
kbsum dla --config module1_dataset_build/configs/run_dla_vector.yaml          # 기준선(GPU 없음)
kbsum dla --config module1_dataset_build/configs/run_dla_yolo.yaml            # DocLayout-YOLO (GPU: remote/gpu_dla.sh, remote/colab_dla_pilot.ipynb)
kbsum figures-vlm --config module1_dataset_build/configs/run_figures_vlm.yaml # vLLM 서버(remote/runpod_vllm.sh)의 오픈 VLM
kbsum fig-eval --config module1_dataset_build/configs/run_fig_eval.yaml       # 탐지 P/R(사람 상자), 확정값 vs PDF 글자층

# 인사이트(모듈3): 평가 결과를 유형·위치·사실 종류·오류 원인으로 분해
kbsum insights --config module2_evaluation/configs/run_insights_reviewed.yaml

# 평가(모듈2): 파일럿 3건 → 전수 305건. claude CLI 로그인 필요. 응답 캐시로 중단 후 이어서 실행
kbsum eval --config module2_evaluation/configs/run_eval_pilot.yaml
kbsum eval --config module2_evaluation/configs/run_eval_all.yaml
```

### 4-3. 수집 순서

```
  ①  목록 1페이지      총 건수(첫 행 번호)와 마지막 페이지 읽기
         ↓
  ②  분류별 1페이지    분류 5개의 건수 합이 총 건수와 맞는지 교차 확인
         ↓
  ③  목록 전 페이지    reportId 수집, 중복 제거  →  list.jsonl
         ↓
  ④  상세 페이지       메타, 웹 목차, 첨부 정보   →  reports.jsonl, raw_html/
         ↓
  ⑤  첨부 PDF          다운로드, MD5·크기 기록    →  pdf/
         ↓
  ⑥  검증              기대 건수 vs 실제 건수     →  manifest.json
```

- 중간에 끊겨도 다시 돌리면 이미 받은 상세와 PDF는 건너뜁니다.
- 한 건이 실패해도 전체를 멈추지 않고 `manifest.json` 의 `errors` 에 남깁니다.
- 목록 "번호" 열은 페이지마다 419부터 다시 시작해서 쓰지 않습니다. `reportId` 는 발간일 순서가 아니라서 ID 순회 대신 목록 전 페이지를 돕니다.

### 4-4. 산출물 (`data_kb_reports/kb_reports/`)

| 파일 | 내용 | 저장소 |
|---|---|---|
| `list.jsonl` | 목록 행: report_id, category, title, author, date, views, list_page | 포함 |
| `reports.jsonl` | 상세: 위 필드 + web_toc, url, attachments(atch_file_id, file_sn, file_name, path, bytes, md5, is_pdf) | 포함 |
| `manifest.json` | 기대 건수, 실제 건수, 파일별 MD5, 오류, 소요 시간, 요청 수 | 포함 |
| `crawl.log` | 실행 로그 | 포함 |
| `pdf/` | 원문 PDF | **제외** |
| `raw_html/` | 상세 HTML 원본 (재파싱용) | **제외** |

### 4-5. 분리·정제 산출물 (`data_kb_reports/kb_dataset/{dev10,test30,all}/`)

| 파일 | 내용 | 저장소 |
|---|---|---|
| `dataset.json` | 보고서 레코드 목록 (아래 필드) | 제외 (원문 전문) |
| `reports/{report_id}.json` | 같은 레코드, 보고서별 파일 | 제외 (원문 전문) |
| `review.csv` | 사람 검수표: 경계 쪽, 요약 첫·끝 80자, 본문 첫 80자, 플래그, 빈 검수 칸 | 포함 |
| `stats.json` | 분리 방법·플래그·시리즈 분포, 요약 길이·압축률 | 포함 |
| `all/profile.csv` | 요약 1건 1행: 특징 25개(길이, 구조, 수치 밀도, 시사점 어휘, 발췌 비율 등) + 유형 | 포함 (원문 없음) |
| `all/profile_stats.json` | 유형별 건수·시기 분포·특징 중앙값, 요약 없는 사유 분포 | 포함 |
| `all/no_summary.csv` | 요약 없는 113건과 사유 | 포함 |

레코드 필드: `report_id, title, category, series, pub_date, author, url, pdf_path, pdf_md5, n_pages, pdf_creator,
body_font_size, web_toc, cover_text, toc_items, has_summary, summary_heading, summary_page_start/end, summary_text,
summary_chars, body_page_start/end, body_text, body_chars, compression_ratio, captions, sources, footnotes,
references_text, n_figures, n_tables, n_removed, split_method, split_version, quality_flags`

정제 규칙: 머리글·바닥글·쪽 번호 제거(위아래 7.5% 띠, 반복 줄), 차트 내부 텍스트 제거, 캡션·출처·각주는 별도 필드,
사설 영역 문자(Wingdings 불릿) 치환, 각주 위첨자 숫자 제거, 불릿·제목·큰 간격에서 문단을 나누고 나머지 줄은 잇기.
글자수는 공백 제외.

### 4-6. 종료코드

| 코드 | 뜻 |
|---|---|
| 0 | 성공. 전체 수집이면 총 건수 = 목록 = 상세, 첨부 전부 수신 |
| 1 | 실행은 끝났으나 건수가 맞지 않음. `manifest.json` 의 `errors` 확인 |
| 2 | 설정 오류 |

### 4-7. 테스트

```bash
pytest -q        # 43개
```

- 수집 5개: 목록 파싱(9건, 마지막 쪽 5건), 총 건수 419, 마지막 페이지 47, `fileSn=1` 첨부, 2015년 상세 페이지
- 분리 8개: 요약 제목 변형 7종, 사설 영역 문자·불릿, 차트 줄 판정, 한글 줄 잇기, 경계(제목형·제목 없는 요약·요약 없음), 시리즈 판정
- 프로파일 6개: 제목 계열, 발췌 비율(복사 vs 재서술), 정기 시황 판정, 제언형 vs 정리형, 측정 불가 처리, 요약 없는 사유

## 5. 결과

### 5-1. 시험 수집 (목록 2쪽)

| 항목 | 값 |
|---|---|
| 사이트 총 건수 | 419 |
| 분류별 건수 | 거시/경제 47, 글로벌 36, 부동산 206, 산업일반 43, 고객/디지털 87 (합 419) |
| 목록 / 상세 / PDF | 18 / 18 / 18 |
| 오류 | 0 |
| 요청 수, 소요 시간 | 43회, 82초 |

### 5-2. 전체 수집 (2026-12-09)

| 항목 | 값 |
|---|---|
| 사이트 / 목록 / 상세 | 419 / 419 / 419 |
| 첨부 | 434 / 434 수신 (PDF 424, xlsx 10) |
| 첨부 여러 개 / 첨부 없음 | 15건 / 1건 (2000484) |
| 요청 수, 소요 시간 | 905회, 28분 29초 |
| 오류 | 0 |
| PDF 용량 | 466MB (저장소 제외) |
| 발간일 범위 | 2015-01-27 ~ 2026-11-16 |

### 5-3. 분리·정제 (split v0.1)

| 표본 | 건수 | 요약 있음 | 경계 맞음 | 요약 글자수 (중앙값) | 요약/본문 (중앙값) |
|---|---|---|---|---|---|
| 개발 dev10 | 10 | 6 | 9 | 986 | 0.149 |
| 검증 test30 | 30 | 23 | 30 | 923 | 0.145 |

- 경계 대조는 Claude Code 가 PDF 원본 쪽과 나란히 놓고 했습니다. 사람 검수는 `review.csv` 로 남아 있습니다.
- 틀림·애매 1건, 새로 확인한 양식, 플래그 정의는 [`data_kb_reports/kb_dataset/SPLIT_REVIEW.md`](data_kb_reports/kb_dataset/SPLIT_REVIEW.md).

### 5-4. 전수 분리와 요약 유형 (2026-12-09)

| 항목 | 값 |
|---|---|
| 분리 대상 | 418건 (PDF 없는 1건 제외) |
| 요약 있음 / 없음 | **305 / 113** |
| 분리 방법 | 요약 제목 285, 「~개요」 19, 표지 목차 반복 1, 없음 113 |
| 요약 없는 사유 | 짧은 칼럼·메모 형식 82, 본문부터 시작 11, 가이드·행사 10, 목차만 6, 제목 없는 요약 상자 3, 별도 요약 PDF 1 |

요약 유형은 2단계로 나눕니다. 1단계 보고서 성격은 메타데이터로, 2단계 요약의 기능은 텍스트 규칙으로 정합니다.

| 요약 유형 | 건수 | 글자수 | 숫자/100자 | 시사점 어휘 | 형식 |
|---|---|---|---|---|---|
| periodic_brief 정기 시황 브리핑 | 124 | 838 | 4.4 | 0 | 라벨 개조식 85% |
| issue_insight 이슈 제언형 | 139 | 978 | 0.6 | 3 | 무라벨 개조식 |
| issue_digest 이슈 정리형 | 42 | 788 | 1.8 | 0 | 무라벨 개조식 |

(글자수, 숫자/100자, 시사점 어휘는 중앙값입니다.)

- 보조 축인 본문과의 관계는 발췌형 66, 혼합형 116, 재서술형 111, 측정 불가 12건입니다. 기준은 글자 10-gram이 본문에 그대로 있는 비율입니다.
- 이슈 제언형은 2015-18 2건에서 2023-24 74건으로 늘었습니다. 최근 요약일수록 끝에 시사점을 답니다.
- 텍스트만으로 시황을 가르려던 첫 시도가 실패한 이유, 검증 표본 40건, 평가 설계에 주는 함의는 [`data_kb_reports/kb_dataset/SUMMARY_TYPES.md`](data_kb_reports/kb_dataset/SUMMARY_TYPES.md)에 있습니다.

### 5-5. 1차 평가 (모듈2, 2026-12-10, 사람 검증 전)

보고서 1건마다 판정을 3번 합니다(본문만으로 핵심 사실 추출 → 요약 원자 사실의 본문 근거 판정 → 핵심 사실의 요약 포함 판정).
지표는 결정적으로 계산합니다. 판정 모델은 claude-sonnet-5-5, 프롬프트는 v0.2입니다. 305건을 실행했고 실패는 0건, 비용은 표시가 기준 약 $59입니다.

| 지표 (평균, 95% 부트스트랩 구간) | 정기 시황 (124) | 이슈 정리형 (42) | 이슈 제언형 (139) |
|---|---|---|---|
| 사실 정합성 (차트 보정) | 0.90 (0.89~0.91) | 0.87 (0.82~0.91) | 0.91 (0.90~0.93) |
| 핵심 커버리지 | 0.59 (0.55~0.63) | 0.56 (0.49~0.63) | 0.64 (0.62~0.67) |
| 세부(수치·시점)까지 커버 | 0.33 | 0.30 | 0.36 |
| 간결성 (핵심 사실 대응 단위 비율) | 0.52 | 0.65 | 0.68 |
| 미반영 절 비율 | 0.26 | 0.23 | 0.09 |
| 앞 1/3 쏠림 | 0.69 | 0.59 | 0.53 |
| 결론 절 커버리지 | 0.33 | 0.51 | 0.59 |

- 정기 시황 요약은 본문 앞부분에 쏠리고 마지막 절을 거의 반영하지 않습니다. 이슈 제언형은 절을 고르게 반영합니다.
- '본문에 없음' 판정 중 105건은 차트·표에만 있는 수치였습니다(정제에서 차트 글자를 지운 탓). `chart_check.py` 가 원문 PDF로 확인해 `faithfulness_adj` 에 반영합니다.
- 이 숫자는 Judge 단독 판정입니다. 사람 라벨 시트(유형별 6건, 사실 640행, 핵심 사실 255행)로 일치도를 잰 뒤 확정합니다.
- `scores.csv`, `eval_stats.json` 은 저장소에 포함하고, 원문 파생 텍스트가 든 `results.jsonl`, `cache/` 는 제외합니다.

## 6. 추가 설명

### 6-1. 원문 데이터 취급

KB 경영연구소 저작권 정책은 무단 복제·배포와 파일 직접 업로드를 금지합니다.
그래서 이 저장소는 비공개이고, 원문 PDF·HTML과 원문 전문이 든 분리 결과(`dataset.json`, `reports/`)는 `.gitignore` 로 뺐습니다.
원문은 `kbsum crawl` 로 다시 받고, 같은 파일인지 `manifest.json` 의 MD5로 확인합니다.

### 6-2. 알려진 한계

- 상세 페이지에는 요약문이 없고 목차만 있습니다. 요약은 PDF 안에서 꺼냅니다.
- 요약이 없는 형식(CEO MEMO, FOCUS ISSUE, 매뉴얼형)이 검증 표본의 7/30 입니다. 버리지 않고 `has_summary=false` 로 둡니다.
- PowerPoint 출력 PDF는 띄어쓰기가 사라지고(`spacing_lost`), 제목 없는 요약 쪽을 규칙이 놓칠 수 있습니다(2000370).
- 별도 요약본 PDF가 있는 보고서(2000186, 1003878)는 이번 판에서 본편 안의 요약만 씁니다.
- 수집 중 새 글이 올라오면 페이지가 밀립니다. `reportId` 로 중복을 빼지만, 총 건수가 바뀌면 `manifest.json` 의 기대 건수와 다를 수 있습니다.

### 6-3. 다음 단계

1. 모듈1: 이슈 제언형/정리형 사람 라벨 20~30건과 규칙 일치도, 보류 4건(제목 없는 요약 상자 3, 별도 요약 PDF 1) 처리
2. 모듈2: 사람 라벨로 Judge 일치도 검증, 층화 표본 AI 요약 생성·비교, CAGE 방식 슬롯 분석
3. 모듈3 `report`: 성적표, 실패 유형, 자동화 시사점
