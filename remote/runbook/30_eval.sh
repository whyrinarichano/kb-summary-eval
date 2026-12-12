#!/usr/bin/env bash
# 30 요약 평가 3종 (Claude CLI 호출, 캐시 있음). 결과: examples/kb_eval/{all,layout,fig}/  (all = 규칙 기반. 맥의 기존 캐시 폴더 이름을 그대로 쓴다)
#   A  규칙 기반 정제본   A′ DLA 기반 정제본   B  도표 메타데이터 포함
set -euo pipefail
cd "$(dirname "$0")/../../examples"
for v in all:rule layout:all fig:fig; do
  out=${v%%:*}; ds=${v##*:}
  sed "s#^dataset: .*#dataset: ./kb_dataset/$ds/dataset.json#; s#^out: .*#out: ./kb_eval/$out#" run_eval_all.yaml > _run_eval_$out.yaml
  ../.venv/bin/kbsum eval --config _run_eval_$out.yaml
  rm -f _run_eval_$out.yaml
done
