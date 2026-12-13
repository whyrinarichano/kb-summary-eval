#!/usr/bin/env bash
# 40 표본 30건 도표 Claude 해석 (캐시 있음). 결과: data_kb_reports/kb_dataset/figures/described_sample30.json
set -euo pipefail
cd "$(dirname "$0")/../../module1_dataset_build/configs"
../../.venv/bin/kbsum figures-vlm --config run_figures_claude_sample30.yaml
