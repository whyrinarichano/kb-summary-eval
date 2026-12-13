#!/usr/bin/env bash
# 80 실험 결과를 평가 화면의 결과 쪽에 반영한다.  → module3_eval_ui/app/results.js (module3_eval_ui/app/results.html 에서 열림)
set -euo pipefail
cd "$(dirname "$0")/../.."
.venv/bin/python module3_eval_ui/export_results.py
