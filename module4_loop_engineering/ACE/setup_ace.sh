#!/usr/bin/env bash
# ACE 공식 코드(Apache-2.0)를 받아 추론 출력 항목을 뺀 패치를 적용한다. 저장소 루트에서 실행.
#   bash module4_loop_engineering/ACE/setup_ace.sh
set -euo pipefail
mkdir -p third_party && cd third_party
[ -d ace ] || git clone https://github.com/ace-agent/ace.git ace
cd ace && git checkout 82709de && git apply ../../module4_loop_engineering/ACE/ace_no_reasoning.patch
echo "third_party/ace 준비 완료 (82709de + ace_no_reasoning.patch)"
