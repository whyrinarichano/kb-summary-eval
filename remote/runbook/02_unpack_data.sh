#!/usr/bin/env bash
# 02 데이터 묶음 풀기: bash remote/runbook/02_unpack_data.sh <데이터.zip>
set -euo pipefail
cd "$(dirname "$0")/../.."
unzip -q -o "$1"
echo "PDF $(ls data_kb_reports/kb_reports/pdf | wc -l)개"
.venv/bin/python - <<'PY'
import json
d = json.load(open("data_kb_reports/kb_dataset/all/dataset.json"))
print("정제 데이터", len(d), "건, 요약 있음", sum(1 for r in d if r["has_summary"]))
for f in ["boundary", "figures", "qc", "forms", "types"]:
    print(f, len(json.load(open(f"data_kb_reports/kb_dataset/annotations/{f}.json"))))
PY
