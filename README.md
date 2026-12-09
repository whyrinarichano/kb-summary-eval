# kbsum — 임직원용 보고서 요약 AI 성능 평가

KB금융지주 경영연구소 **연구보고서** 탭의 보고서를 모아, 요약 파트와 본문을 분리하고,
"좋은 요약" 기준으로 요약 품질을 평가하는 도구입니다.

| 모듈 | 명령 | 하는 일 | 산출물 |
|---|---|---|---|
| 모듈1 데이터 구축 | `kbsum crawl` | 목록·상세·PDF 수집 | `reports.jsonl`, `pdf/`, `manifest.json` |
| | `kbsum split` (예정) | 요약/본문 분리, 정제 | `dataset.jsonl` |
| 모듈2 평가 | `kbsum eval` (예정) | 핵심 사실 채점, 체크리스트, 숫자 대조, judge 일치도 검증 | `evaluation.jsonl` |
| 모듈3 결과 리포트 | `kbsum report` (예정) | 성적표, 실패 유형, 자동화 시사점 | `report.html` |

## 구조

```
kbsum/
  cli.py                 진입점 (서브커맨드)
  core/                  모듈 공통: 설정, 로깅, 입출력, HTTP
  modules/
    m1_dataset/          모듈1 데이터 구축
      crawl/             수집
    m2_eval/             모듈2 평가
    m3_report/           모듈3 결과 리포트
examples/                실행 설정(YAML)과 수집 결과
tests/                   테스트 (fixtures 는 오프라인 HTML)
docs/
```

## 설치

```bash
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
```

## 실행

```bash
kbsum crawl --config examples/run_crawl.yaml
```

## 원문 데이터 취급

KB 경영연구소 저작권 정책은 무단 복제·배포와 파일 직접 업로드를 금지합니다.
그래서 이 저장소에는 원문 PDF를 넣지 않습니다(`.gitignore`). 원문은 `kbsum crawl` 로
다시 받고, 받은 파일이 같은지 `manifest.json` 의 MD5로 확인합니다.
