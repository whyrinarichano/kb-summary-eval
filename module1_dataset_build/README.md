# module1: 데이터 구축 (수집, 정제)

연구보고서를 수집하고, 보고서마다 요약과 본문을 나누고, 표·그래프·이미지를 본문 글에서 분리합니다.

| 항목 | 위치 |
|---|---|
| 코드 | [`kbsum/modules/m1_dataset/`](../kbsum/modules/m1_dataset/README.md) |
| 설정 | `configs/` |
| 결과 | [`data_kb_reports/`](../data_kb_reports/README.md) |

## 처리 순서

| 단계 | 명령 | 설정 | 하는 일 |
|---|---|---|---|
| ① 수집 | `kbsum crawl` | `run_crawl.yaml` | 목록, 상세, 첨부 PDF. 요청 간격 1.5초 이상, MD5 기록 |
| ② 분리 | `kbsum split` | `run_split_all.yaml` | 요약 시작·끝 쪽, 본문 시작·끝 쪽을 규칙으로 찾음 (언어모델 없음) |
| ③ 유형 분류 | `kbsum profile` | `run_profile_all.yaml` | 요약 특징 29개 계산, 정기 시황 / 이슈 정리형 / 이슈 제언형 |
| ④ 사람 검수 | `kbsum review` | `run_review.yaml` | 경계와 도표 상자를 화면에서 확인하고 수정 |
| ⑤ 도표 탐지 | `kbsum dla`, `kbsum fig-refine` | `run_dla_layout_all.yaml`, `run_fig_refine_all.yaml` | DocLayout-YOLO로 표, 그래프, 이미지 영역 탐지 (GPU 서버) |
| ⑥ 도표 해석 | `kbsum figures-vlm` | `run_figures_claude_sample30.yaml` | 잘라낸 도표 이미지에서 제목, 메시지, 수치 |
| ⑦ 품질 측정 | `kbsum split-eval`, `kbsum fig-eval` | `run_split_eval.yaml`, `run_fig_eval.yaml` | 사람 검수 결과와의 일치도 |

```bash
kbsum crawl --config module1_dataset_build/configs/run_crawl.yaml
kbsum split --config module1_dataset_build/configs/run_split_all.yaml
kbsum profile --config module1_dataset_build/configs/run_profile_all.yaml
```

그 밖의 설정은 실험용입니다: `run_split_dev10/test30`(규칙 개발과 검증 표본), `run_dla_vector/yolo*`(탐지 방식 비교), `run_figures_opus_*`(해석 지시문 비교), `run_split_fig*`(도표 해석을 본문에 넣은 판), `run_split_semantic`(의미 묶음으로 경계 찾기).

## 결과

| 항목 | 값 | 근거 파일 |
|---|---|---|
| 수집 | 419건 중 418건 (1건은 첨부 PDF 없음) | `data_kb_reports/kb_reports/manifest.json` |
| 경계: 규칙과 사람 확정값이 네 경계 모두 일치 | 413 / 418 (98.8%) | `data_kb_reports/kb_dataset/split_eval/split_eval.json` |
| 경계: 규칙을 고치기 전에 처음 본 105건 | 93 / 105 (88.6%) | 같은 파일 |
| 도표 영역 탐지 | F1 0.984 (사람 검수 548쪽, 보정 후) | `data_kb_reports/kb_dataset/figures/` |
| 도표 글자의 본문 혼입 | 15.7% → 2.1% | `data_kb_reports/kb_dataset/clean_stats/` |

98.8%는 검수한 문서를 보고 규칙을 고친 뒤의 값입니다. 최종 데이터셋은 418건 모두 사람이 확정한 경계를 씁니다.

## 유의

- 원문 PDF는 저장소에 없습니다. ①부터 실행하면 다시 받습니다. 정제 데이터셋 전체판은 `data_kb_reports/kb_dataset/all/dataset.json`에 있어 ①~②를 건너뛰고 평가부터 실행할 수 있습니다.
- 사람 검수 결과(경계, 도표 상자)는 본문 일부가 들어 있어 저장소에 없습니다.
- 도표 탐지는 GPU 서버에서 실행합니다. `remote/gpu_dla.sh`, `remote/colab_dla_all.ipynb`. 경로를 새 폴더 구성에 맞춰 고쳤으나 서버에서 다시 실행해 보지는 않았습니다.
