#!/usr/bin/env bash
# 11 (선택) 두 번째 DLA 모델(Docling heron-101)로 요약 있는 313건 탐지. 결과: regions_heron_all.json
set -euo pipefail
cd "$(dirname "$0")/../.."
.venv/bin/python remote/dla_heron.py --root data_kb_reports
