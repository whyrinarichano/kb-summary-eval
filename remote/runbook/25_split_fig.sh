#!/usr/bin/env bash
# 25 B안 정제본 다시 만들기: DLA 정제 + 도표 메타데이터 삽입. 40번(Claude 도표 해석)이 끝난 뒤 실행.
# 해석 결과가 있는 도표(표본 30건)는 해석(제목·요약·수치)을, 나머지는 글자층(캡션+도표 안 글자)을 넣는다.
# 결과: data_kb_reports/kb_dataset/fig/dataset.json
set -euo pipefail
cd "$(dirname "$0")/../../module1_dataset_build/configs"
../../.venv/bin/kbsum split --config run_split_fig.yaml || true     # PDF 없는 1건(2000484) 때문에 종료 코드 1이 정상
