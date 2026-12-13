#!/usr/bin/env bash
# 35 B안 평가: 유형별 30건, 90건 (Claude 호출, 캐시 있음). 25번 다음에 실행. 결과: module2_evaluation/results/fig/
# 313건 전부(30_eval.sh)는 비용이 커서 B안은 90건 표본으로 한다. A·A′ 와 같은 보고서끼리 짝지어 비교한다.
set -euo pipefail
cd "$(dirname "$0")/../../module2_evaluation/configs"
../../.venv/bin/kbsum eval --config run_eval_fig.yaml
