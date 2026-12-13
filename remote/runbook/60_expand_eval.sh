#!/usr/bin/env bash
# 60 확대 평가. 요약 방식 반영 지시문 실험을 시험 문서를 늘려 다시 한다 (만들기용과 시험용 분리, 분야 그룹 추가).
#   결과: module4_loop_engineering/results/profile_agents_large/{profile_agents.md, stats.json}
set -euo pipefail
cd "$(dirname "$0")/../.."
P=".venv/bin/python -m kbsum.modules.m2_eval.salience.profile_agents --config module4_loop_engineering/configs/run_profile_agents_large.yaml"
$P --stage select       # 호출 없음. 그룹별 만들기용·시험용 건수를 출력
$P --stage build
$P --stage gen
$P --stage control
$P --stage report
