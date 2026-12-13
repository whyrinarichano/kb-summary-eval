#!/usr/bin/env bash
# 50 Opus 도표 해석 비교. 표본 15건의 그래프 324개를 opus 로 다시 읽고(구간별 추세 지시문), 본문에 넣어 평가한다.
#   같은 15건을 네 조건으로 opus 가 판정: 도표 해석 없음 / 기존 해석(Sonnet) / Opus 기본 지시문 / Opus 구간별 추세 지시문
#   결과: module2_evaluation/results/compare/fig_opus_compare.md
set -uo pipefail
cd "$(dirname "$0")/../.."
K=.venv/bin/kbsum; M1=module1_dataset_build/configs; M2=module2_evaluation/configs
$K figures-vlm --config $M1/run_figures_opus_plain.yaml
$K figures-vlm --config $M1/run_figures_opus_dense.yaml
$K split --config $M1/run_split_fig_opus.yaml  || true    # PDF 없는 1건 때문에 종료 코드 1이 정상
$K split --config $M1/run_split_fig_dense.yaml || true
for c in run_eval_layout_opus15 run_eval_fig_opus15 run_eval_fig_opus run_eval_fig_dense; do
  $K eval --config $M2/$c.yaml
done
.venv/bin/python remote/runbook/compare_fig.py
