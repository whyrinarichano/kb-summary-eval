#!/usr/bin/env bash
# GPU 서버(RunPod 또는 Colab)에서 DocLayout-YOLO 로 도표 영역을 찾는다.
# 준비: 저장소와 PDF(kb_reports/) 를 서버에 올린다. PDF 는 저작권 대상이라 공개 저장소·공유 드라이브에 두지 않고, 작업 뒤 서버에서 지운다
# 사용: bash remote/gpu_dla.sh
set -euo pipefail
cd "$(dirname "$0")/.."
pip install -q -e '.[pdf,gpu]'
python -c "import torch;print('cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
cd module1_dataset_build/configs
time kbsum dla --config run_dla_yolo.yaml
echo "결과: data_kb_reports/kb_dataset/figures/regions_yolo.json → 맥으로 내려받아 kbsum fig-eval / figures-vlm 에 쓴다"
