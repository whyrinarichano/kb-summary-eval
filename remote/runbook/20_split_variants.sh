#!/usr/bin/env bash
# 20 정제 3종. 결과: data_kb_reports/kb_dataset/{rule,all,fig}/dataset.json
#   rule  규칙 기반 정제 (layout 없음)
#   all   DLA 기반 정제 (도표 안 글자 제거)
#   fig   DLA 기반 + 도표 메타데이터(캡션·도표 안 글자)를 본문 위치에 삽입
set -euo pipefail
cd "$(dirname "$0")/../../module1_dataset_build/configs"
grep -v '^layout' run_split_all.yaml | sed 's#^out: .*#out: ../../data_kb_reports/kb_dataset/rule#; s#^write_individual: true#write_individual: false#' > _run_split_rule.yaml
../../.venv/bin/kbsum split --config _run_split_rule.yaml || true     # PDF 없는 1건(2000484) 때문에 종료 코드 1이 정상
rm -f _run_split_rule.yaml
../../.venv/bin/kbsum split --config run_split_all.yaml || true
../../.venv/bin/kbsum profile --config run_profile_all.yaml
cp kb_dataset/all/profile.csv kb_dataset/rule/profile.csv
../../.venv/bin/kbsum split --config run_split_fig.yaml || true
