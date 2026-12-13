#!/usr/bin/env bash
# 99 원격 장비의 KB 자료 삭제 (결과 묶음을 맥으로 옮긴 뒤 실행)
set -euo pipefail
cd "$(dirname "$0")/../.."
rm -rf data_kb_reports/kb_reports/pdf data_kb_reports/kb_dataset module2_evaluation/results results_remote.zip
echo "삭제 완료. 데이터 묶음 zip 도 따로 지울 것"
