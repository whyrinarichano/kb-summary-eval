#!/usr/bin/env bash
# 70 루프 엔지니어링 (GEPA 공식 패키지). 그룹별로 준비 → 개선 → 시험 → 보고. 평가 질문과 정답 사실은 회차 간 고정.
#   결과: module4_loop_engineering/results/gepa_author/<그룹>/{gepa_author.md, stats.json}
#   실패하면 같은 명령을 다시 실행한다 (캐시에서 이어서 진행).
set -uo pipefail
cd "$(dirname "$0")/../.."
P=".venv/bin/python -m kbsum.modules.m2_eval.salience.gepa_author --config module4_loop_engineering/configs/run_gepa_author.yaml"
for g in ${GROUPS_TO_RUN:-A1 A2 정리형 제언형}; do
  for s in prep gepa test report; do
    echo "=== $g : $s ($(date '+%H:%M'))"
    $P --group "$g" --stage $s || { echo "!!! $g $s 실패. 다시 실행하면 이어서 진행합니다"; break; }
  done
done
