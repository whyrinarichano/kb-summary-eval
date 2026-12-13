#!/usr/bin/env bash
# 10 전 쪽 레이아웃 탐지 (418건, 전체 클래스). DLA 특징으로 요약/본문을 구분하는 실험의 재료.
# 10건마다 저장, 다시 실행하면 이어서 한다. 결과: data_kb_reports/kb_dataset/figures/layout_allpages_yolo.json
set -euo pipefail
cd "$(dirname "$0")/../../module1_dataset_build/configs"
if ../../.venv/bin/python -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  sed '/^device: cpu/d' run_dla_layout_allpages.yaml > _run_dla_layout_allpages_gpu.yaml   # GPU 가 있으면 자동 선택(cuda)
  ../../.venv/bin/kbsum dla --config _run_dla_layout_allpages_gpu.yaml
  rm -f _run_dla_layout_allpages_gpu.yaml
else
  ../../.venv/bin/kbsum dla --config run_dla_layout_allpages.yaml
fi
