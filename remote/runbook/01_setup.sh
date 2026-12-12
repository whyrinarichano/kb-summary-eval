#!/usr/bin/env bash
# 01 환경 준비. 저장소 루트(kb_summary_eval/)에서 실행: bash remote/runbook/01_setup.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -e '.[pdf,gpu]' transformers pytest
.venv/bin/python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
.venv/bin/python -m pytest -q | tail -1
