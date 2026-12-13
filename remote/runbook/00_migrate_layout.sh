#!/usr/bin/env bash
# 00 예전 폴더 구성(examples/)의 데이터를 새 구성으로 옮긴다. 이미 새 구성이면 아무것도 하지 않는다.
#   bash remote/runbook/00_migrate_layout.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -d examples ] || { echo "examples/ 없음: 옮길 것이 없습니다"; exit 0; }
mv_tree() {  # $1 예전 경로, $2 새 경로. 새 위치에 이미 있는 파일은 건드리지 않는다
  [ -d "$1" ] || return 0
  mkdir -p "$2"
  rsync -a --ignore-existing "$1"/ "$2"/
  echo "옮김: $1 → $2"
}
for x in salience_agent profile_agents_large profile_agents gepa_author; do
  mv_tree "examples/kb_eval/$x" "module4_loop_engineering/results/$x"
done
if [ -d examples/kb_eval ]; then
  mkdir -p module2_evaluation/results
  rsync -a --ignore-existing --exclude salience_agent --exclude profile_agents --exclude profile_agents_large --exclude gepa_author examples/kb_eval/ module2_evaluation/results/
  echo "옮김: examples/kb_eval → module2_evaluation/results"
fi
mv_tree examples/kb_reports data_kb_reports/kb_reports
mv_tree examples/kb_dataset data_kb_reports/kb_dataset
echo "PDF $(ls data_kb_reports/kb_reports/pdf 2>/dev/null | wc -l)개"
echo "확인 후 examples/ 는 직접 지우세요 (rsync 는 복사만 합니다)"
