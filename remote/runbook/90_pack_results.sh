#!/usr/bin/env bash
# 90 결과만 묶는다 (PDF 제외). 맥의 저장소 루트에서 unzip -o results_remote.zip
set -euo pipefail
cd "$(dirname "$0")/../.."
rm -f results_remote.zip
zip -q -r results_remote.zip data_kb_reports/kb_dataset module2_evaluation/results -x '*/crops*/*.png' -x '*.DS_Store' -x 'data_kb_reports/kb_dataset/*/reports/*'
ls -la results_remote.zip
