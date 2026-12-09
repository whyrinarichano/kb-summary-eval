# kbsum — 임직원용 보고서 요약 AI 성능 평가

## 1. 기술명

**kbsum**: KB금융지주 경영연구소 연구보고서의 요약 품질을 평가하는 3단 모듈 도구

| 모듈 | 명령 | 상태 |
|---|---|---|
| 모듈1 데이터 구축 | `kbsum crawl` | 수집 구현 완료 (`feat/m1_crawl`) |
| | `kbsum split` | 요약/본문 분리, 예정 |
| 모듈2 평가 | `kbsum eval` | 예정 |
| 모듈3 결과 리포트 | `kbsum report` | 예정 |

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
    m2_eval/             모듈2 평가
    m3_report/           모듈3 결과 리포트
examples/                실행 설정(YAML)과 수집 결과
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

## 4. 상세 설명

### 4-1. 설치

```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

### 4-2. 실행

```bash
# 시험: 목록 2쪽(18건)
kbsum crawl --config examples/run_crawl_smoke.yaml

# 전체: 연구보고서 탭 전 페이지
kbsum crawl --config examples/run_crawl.yaml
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

### 4-4. 산출물 (`examples/kb_reports/`)

| 파일 | 내용 | 저장소 |
|---|---|---|
| `list.jsonl` | 목록 행: report_id, category, title, author, date, views, list_page | 포함 |
| `reports.jsonl` | 상세: 위 필드 + web_toc, url, attachments(atch_file_id, file_sn, file_name, path, bytes, md5, is_pdf) | 포함 |
| `manifest.json` | 기대 건수, 실제 건수, 파일별 MD5, 오류, 소요 시간, 요청 수 | 포함 |
| `crawl.log` | 실행 로그 | 포함 |
| `pdf/` | 원문 PDF | **제외** |
| `raw_html/` | 상세 HTML 원본 (재파싱용) | **제외** |

### 4-5. 종료코드

| 코드 | 뜻 |
|---|---|
| 0 | 성공. 전체 수집이면 총 건수 = 목록 = 상세, 첨부 전부 수신 |
| 1 | 실행은 끝났으나 건수가 맞지 않음. `manifest.json` 의 `errors` 확인 |
| 2 | 설정 오류 |

### 4-6. 테스트

```bash
pytest -q
```

목록 파싱(9건, 마지막 쪽 5건), 총 건수 419, 마지막 페이지 47, `fileSn=1` 첨부, 2015년 구버전 상세 페이지를 확인합니다.

## 5. 결과

### 5-1. 시험 수집 (목록 2쪽)

| 항목 | 값 |
|---|---|
| 사이트 총 건수 | 419 |
| 분류별 건수 | 거시/경제 47, 글로벌 36, 부동산 206, 산업일반 43, 고객/디지털 87 (합 419) |
| 목록 / 상세 / PDF | 18 / 18 / 18 |
| 오류 | 0 |
| 요청 수, 소요 시간 | 43회, 82초 |

### 5-2. 전체 수집

[전체 수집 완료 후 manifest.json 기준으로 채움]

## 6. 추가 설명

### 6-1. 원문 데이터 취급

KB 경영연구소 저작권 정책은 무단 복제·배포와 파일 직접 업로드를 금지합니다.
그래서 이 저장소는 비공개이고, 원문 PDF와 HTML은 `.gitignore` 로 뺐습니다.
원문은 `kbsum crawl` 로 다시 받고, 같은 파일인지 `manifest.json` 의 MD5로 확인합니다.

### 6-2. 알려진 한계

- 상세 페이지에는 요약문이 없고 목차만 있습니다. 요약은 PDF 안에서 꺼내야 합니다(모듈1 `split`).
- 사전조사 표본 8건 중 1건(2015년 CEO MEMO)은 요약 파트가 없었습니다. 과거 보고서일수록 요약이 없거나 양식이 다를 수 있습니다.
- 수집 중 새 글이 올라오면 페이지가 밀립니다. `reportId` 로 중복을 빼지만, 총 건수가 바뀌면 `manifest.json` 의 기대 건수와 다를 수 있습니다.

### 6-3. 다음 단계

1. 모듈1 `split`: 요약/본문 분리 (제목 정규식 → 표지 목차 반복 → 쪽 경계, LLM은 경계 판정 보조)
2. 모듈2 `eval`: 핵심 사실 채점, 이진 체크리스트, 숫자 대조, LLM judge와 사람 라벨의 일치도 검증
3. 모듈3 `report`: 성적표, 실패 유형, 자동화 시사점
