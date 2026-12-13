# 12/14 추가 실험 실행 순서 (원격 장비)

세 가지를 실행합니다: ① Opus 도표 해석 비교, ② 확대 평가(만들기용·시험용 분리), ③ 루프 엔지니어링(GEPA)과 화면 반영.
모든 호출은 `claude` 명령(opus)이고 결과는 캐시에 저장되어, 멈추면 같은 명령을 다시 실행해 이어서 진행합니다.

## 준비

```bash
git fetch origin && git checkout exp/remaining_1214 && git pull
python3 -m venv .venv 2>/dev/null; .venv/bin/pip install -q -e ".[dev,pdf,topic,loop]"
bash remote/runbook/00_migrate_layout.sh          # 예전 구성(examples/)의 PDF와 데이터를 새 구성으로 복사
unzip -q -o remote_inputs_1214.zip                # 입력 묶음 (저장소에 없는 파일). 저장소 루트에서 풉니다
.venv/bin/python remote/runbook/05_preflight.py   # 입력, PDF, claude 로그인, 패키지 점검. "모두 준비됨"이 나와야 합니다
```

## 실행

```bash
bash remote/runbook/50_opus_figures.sh 2>&1 | tee log_50.txt     # ① 그래프 324개 해석 2종 + 15건 × 4조건 평가
bash remote/runbook/55_figures_all.sh   2>&1 | tee log_55.txt     # ①-2 전체 보고서 도표 8,977개 해석 (FIG_DETAIL=plain|dense, ①의 결과를 보고 고름)
bash remote/runbook/60_expand_eval.sh  2>&1 | tee log_60.txt     # ② 확대 평가
bash remote/runbook/70_gepa.sh         2>&1 | tee log_70.txt     # ③ GEPA: A1 → A2 → 정리형 → 제언형
bash remote/runbook/80_export_ui.sh                              # 결과를 화면에 반영 (module3_eval_ui/app/results.html)
```

claude 호출은 한 번에 한 스크립트씩 순서대로 실행합니다. 일부 그룹만 하려면 `GROUPS_TO_RUN="A1 A2" bash remote/runbook/70_gepa.sh`.

## 결과 위치

| 실험 | 결과 파일 |
|---|---|
| ① 도표 해석 비교 | `module2_evaluation/results/compare/fig_opus_compare.md`, `.json` |
| ①-2 전체 도표 해석 | `data_kb_reports/kb_dataset/figures/described_all_opus_<지시문>.json`, `data_kb_reports/kb_dataset/fig_all_<지시문>/dataset.json` |
| ② 확대 평가 | `module4_loop_engineering/results/profile_agents_large/profile_agents.md`, `stats.json` |
| ③ GEPA | `module4_loop_engineering/results/gepa_author/<그룹>/gepa_author.md`, `stats.json` |
| 화면 | `module3_eval_ui/app/results.js` |

## 결과 올리기

집계 수치만 커밋합니다. 요약문, 지시문, 캐시는 `.gitignore`가 막습니다.

```bash
git add module2_evaluation/results module4_loop_engineering/results module3_eval_ui/app/results.js
git status --short        # 본문 글이 든 파일이 없는지 확인
git commit -m "exp: 12/14 추가 실험 결과 (도표 해석 비교, 확대 평가, GEPA)" && git push origin exp/remaining_1214
```

지시문과 요약문이 든 보고서(`gepa_author.md`, `profile_agents.md`)는 커밋되지 않습니다. 필요하면 따로 내려받습니다.

## 유의

- 판정 모델이 다른 결과끼리는 비교하지 않습니다. ①은 네 조건 모두 opus 로 다시 판정합니다.
- ③의 시험 문서는 개선 단계에서 쓰지 않습니다. 평가 질문과 문서별 정답 사실은 준비 단계에서 한 번 만들어 고정합니다.
- 이 스크립트들은 새 폴더 구성에서 처음 실행됩니다. 경로 오류가 나면 설정 파일(`module*/configs/`)의 상대 경로를 확인합니다.
