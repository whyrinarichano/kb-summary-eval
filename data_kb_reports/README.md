# data: KB 경영연구소 연구보고서 데이터

KB 경영연구소 누리집의 연구보고서 게시판(2015-01 ~ 2026-11 발간분, 수집 기준일 2026-12-09)에서 수집하고 정제한 데이터입니다. 게시 419건 중 첨부 PDF가 있는 418건을 정제했습니다.

## 폴더

| 경로 | 내용 | 저장소 |
|---|---|---|
| `kb_reports/reports.jsonl` | 보고서별 서지 정보 (번호, 분야, 제목, 발간일, 목차, 첨부 파일) | 있음 |
| `kb_reports/list.jsonl` | 목록 쪽에서 읽은 원본 행 | 있음 |
| `kb_reports/manifest.json` | 받은 PDF의 경로, 크기, MD5 | 있음 |
| `kb_reports/crawl.log` | 수집 로그 | 있음 |
| `kb_reports/pdf/` | 원문 PDF | 없음 (저작권) |
| `kb_dataset/all/dataset.json` | 정제 데이터셋 418건 (요약 글, 본문 글, 도표, 쪽 범위) | 있음 |
| `kb_dataset/all/stats.json` | 정제 결과 집계 | 있음 |
| `kb_dataset/all/profile.csv` | 요약 있는 313건의 요약 특징 29개와 유형 | 있음 |
| `kb_dataset/all/review.csv` | 보고서별 요약·본문 쪽 범위, 글자 수, 품질 표시 | 있음 |
| `kb_dataset/all/no_summary.csv` | 요약이 없는 105건 | 있음 |
| `kb_dataset/split_eval/` | 경계 규칙과 사람 검수의 일치도 | 있음 |
| `kb_dataset/clean_stats/` | 본문 유지·도표 분리 글자 비율 | 있음 |
| `kb_dataset/figures/` | 도표 탐지 평가 결과와 표본 목록 | 일부 (영역의 글자와 해석은 없음) |
| `kb_dataset/dev10/`, `test30/` | 분리 규칙 개발 표본 10건, 검증 표본 30건 | 있음 |
| `kb_dataset/SUMMARY_TYPES.md` | 요약 유형 분류 기준 | 있음 |

## 건수

| 구분 | 건수 |
|---|---|
| 게시 / 정제 | 419 / 418 |
| 요약 있음 / 없음 | 313 / 105 |
| 정기 시황 / 이슈 정리형 / 이슈 제언형 | 124 / 40 / 149 |
| 자동 탐지 도표 영역 (요약 있는 313건) | 8,973개 |

## dataset.json의 구조

`dataset.json`은 보고서 1건이 한 레코드입니다. 요약과 본문은 KB 경영연구소의 저작물이며 본 과제의 평가 목적으로만 실었습니다.

| 묶음 | 주요 컬럼 |
|---|---|
| 서지 | report_id, title, category, series, pub_date, url, pdf_path, pdf_md5, n_pages |
| 요약 | has_summary, summary_text, summary_page_start, summary_page_end, summary_heading |
| 본문 | body_text, body_page_start, body_page_end |
| 도표 | figures (fig_id, page, type, bbox, label, part, description), captions, sources |
| 품질 | split_method, quality_flags |

요약은 고쳐 쓰지 않고 PDF 글자층의 글자를 그대로 옮긴 것입니다. 모든 파일은 `report_id`로 연결됩니다.

## 확인

```bash
python -c "import json;print(sum(1 for _ in open('data_kb_reports/kb_reports/reports.jsonl')))"          # 수집 건수
python -c "import json;print(json.load(open('data_kb_reports/kb_dataset/all/stats.json')))"              # 정제 집계
python -c "import json;d=json.load(open('data_kb_reports/kb_dataset/all/dataset.json'));r=next(x for x in d if x['has_summary']);print(len(d), r['title']);print(r['summary_text'][:300])"   # 데이터셋 1건
python -c "import csv;r=list(csv.DictReader(open('data_kb_reports/kb_dataset/all/profile.csv',encoding='utf-8-sig')));print(len(r), r[0]['title'], r[0]['summary_type'])"
```

다시 만드는 방법은 [모듈 1](../module1_dataset_build/README.md)에 있습니다.
