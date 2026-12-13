# 모듈 1. 데이터 구축과 정제

## 1. 기술명

**m1_dataset**: KB경영연구소 연구보고서를 수집하고, 보고서마다 요약과 본문을 분리해 평가용 데이터셋으로 만드는 모듈

## 2. 목적

- 요약은 평가 대상입니다. 원문을 고쳐 쓰지 않고 **PDF 글자층에서 그대로** 가져옵니다.
- 본문은 요약의 근거입니다. 도표 안 글자, 머리말, 각주가 본문에 섞이면 평가가 틀어지므로 분리합니다.
- 요약의 수치는 도표에 근거하는 경우가 많습니다. 도표 영역을 찾아 내용을 읽어 본문 위치에 넣을 수 있게 합니다.
- 모든 단계에 사람 검수 정답과 대조한 수치를 붙입니다.

## 3. 원리

```
crawl → split(경계 규칙 + 정제) → profile(요약 특징, 유형)
            ↑                ↑
   사람 검수(경계)     dla(도표 영역 탐지) → fig-refine(보정) → figures-vlm(도표 해석)
```

| 단계 | 방법 |
|---|---|
| 수집 | 서버 렌더링 HTML을 요청 간격 1.5초 이상으로 읽음. 403이 반복되면 중단 |
| 경계 | 요약 제목 표현, 쪽 구성, 글머리 기호 규칙으로 요약의 시작과 끝을 찾음. 사람이 검수한 경계가 있으면 그 값을 우선 사용 |
| 정제 | 머리말·꼬리말, 캡션, 출처, 각주, 도표 조각을 줄 단위로 분류해 본문에서 제외. 깨진 글자(PUA)는 대응표로 교정 |
| 도표 영역 | 레이아웃 탐지 모델(DocLayout-YOLO)로 표, 그래프, 그림 상자를 찾고 상자 안 글자를 본문에서 제외 |
| 도표 해석 | 잘라낸 이미지만 모델에 주어 제목, 핵심 메시지, 수치를 받음. 쪽 본문은 주지 않음(이미지에 없는 내용을 쓰지 않도록) |
| 유형 | 요약 형식과 본문 구성으로 정기 시황, 이슈 정리형, 이슈 제언형을 분류 |

## 4. 상세 설명

| 폴더 | 파일 | 역할 |
|---|---|---|
| `crawl/` | `site.py`, `parse.py`, `run.py` | 목록·상세·첨부 수집 |
| `split/` | `extract.py` | PDF 글자층을 줄 단위로 추출 |
| | `boundary.py` | 요약·본문 경계 규칙 |
| | `clean.py`, `glyph.py` | 줄 분류와 깨진 글자 교정 |
| | `process.py`, `run.py` | 보고서 1건 처리, 전체 실행, 도표 메타데이터 삽입 |
| | `evaluate.py` | 사람 검수 경계와의 일치도 |
| | `qc.py`, `clean_stats.py` | 쪽별 유지·제거 글자 통계 |
| | `semantic.py`, `dla_boundary.py` | 의미 묶음, 레이아웃 기반 경계 실험 |
| `figures/` | `dla.py`, `refine.py` | 도표 영역 탐지와 보정 |
| | `describe.py`, `vlm.py` | 도표 해석(Claude 또는 OpenAI 호환 VLM 서버) |
| | `fig_eval.py` | 탐지 정밀도·재현율, 수치 대조 |
| `profile/` | `features.py`, `classify.py` | 요약 특징 계산과 유형 분류 |
| `review/` | | 사람 검수 화면 ([review/README.md](review/README.md)) |

실행 (설정 파일은 `module1_dataset_build/configs/`)

```bash
kbsum crawl --config module1_dataset_build/configs/run_crawl.yaml
kbsum split --config module1_dataset_build/configs/run_split_all.yaml
kbsum split-eval --config module1_dataset_build/configs/run_split_eval.yaml
kbsum profile --config module1_dataset_build/configs/run_profile_all.yaml
kbsum dla --config module1_dataset_build/configs/run_dla_layout_all.yaml          # GPU 서버 권장
kbsum fig-refine --config module1_dataset_build/configs/run_fig_refine_all.yaml
kbsum figures-vlm --config module1_dataset_build/configs/run_figures_claude_sample30.yaml
kbsum split --config module1_dataset_build/configs/run_split_fig.yaml             # 도표 해석을 본문 위치에 삽입한 판
```

도표 해석 지시문은 두 가지입니다. 기본(0.1)은 핵심 메시지 1~3문장, `detail: dense`(0.2-dense)는 구간별 방향 전환(시점, 방향, 시작·끝 값)을 따로 받습니다.

## 5. 결과

| 항목 | 값 |
|---|---|
| 수집 | 419건 (PDF 없음 1건 제외 418건 정제) |
| 요약 있음 / 없음 | 313건 / 105건 |
| 요약·본문 경계 | 418건 전부 사람 검수. 규칙 정확도 96.9% |
| 도표 영역 | 548쪽 사람 검수. 영역 구분 F1 0.984 |
| 도표 안 글자의 본문 혼입 | 15.7% → 2.1% (레이아웃 기반 정제 후) |
| 도표 해석 | 표본 30건 836개 영역 해석 |

## 6. 추가 설명

- KB 원문 PDF와 본문 전문은 저작권 때문에 저장소에 넣지 않습니다. 수집 코드와 설정으로 다시 만들 수 있습니다.
- 사람 검수 파일(`data_kb_reports/kb_dataset/annotations/`)은 원문 문장이 들어 있어 저장소에서 제외합니다.
- 설정 파일의 모델은 `opus`입니다. 저장된 도표 해석 30건은 Sonnet으로 만든 것이고, 같은 영역을 Opus로 다시 읽는 설정(`run_figures_opus_plain.yaml`, `run_figures_opus_dense.yaml`)을 함께 둡니다.
- 경계와 도표 상자의 사람 정답은 도구 결과를 보고 고친 것이어서 도구에 유리합니다.
