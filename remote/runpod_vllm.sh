#!/usr/bin/env bash
# RunPod GPU 파드에서 오픈 VLM 을 OpenAI 호환 서버로 띄운다 (kbsum figures-vlm backend: openai 가 붙는 곳).
# 권장 파드: L40S 48GB 또는 A100 80GB, 템플릿 "RunPod PyTorch", 컨테이너 디스크 60GB 이상, HTTP 포트 8000 노출
# 사용: VLM_API_KEY=<임의 문자열> MODEL=Qwen/Qwen2.5-VL-7B-Instruct bash remote/runpod_vllm.sh
set -euo pipefail
MODEL="${MODEL:-Qwen/Qwen2.5-VL-7B-Instruct}"
: "${VLM_API_KEY:?VLM_API_KEY 를 정하세요 (프록시 주소가 공개되므로 키 없이 띄우지 않는다)}"
pip install -q "vllm>=0.6" qwen-vl-utils
nvidia-smi --query-gpu=name,memory.total --format=csv
# 영역 이미지 한 장 + 프롬프트라 문맥 8k 면 충분. 동시 요청 64까지 받는다
exec vllm serve "$MODEL" \
  --host 0.0.0.0 --port 8000 --api-key "$VLM_API_KEY" \
  --max-model-len 8192 --limit-mm-per-prompt '{"image":1}' \
  --max-num-seqs 64 --gpu-memory-utilization 0.90 --dtype bfloat16
# 맥에서: export VLM_BASE_URL=https://<pod-id>-8000.proxy.runpod.net/v1 VLM_API_KEY=<같은 키>
#         kbsum figures-vlm --config module1_dataset_build/configs/run_figures_vlm.yaml
