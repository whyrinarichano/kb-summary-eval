#!/usr/bin/env bash
# 55 도표 해석 전체판. 도표가 있는 보고서 312건의 최종 도표 8,977개를 opus 로 해석하고, 해석을 넣은 정제 데이터를 다시 만든다.
#   지시문은 50 의 비교 결과를 보고 고른다:  FIG_DETAIL=plain (기본, 기본값) 또는 FIG_DETAIL=dense (구간별 추세)
#   호출이 많아 오래 걸린다. 멈추면 같은 명령을 다시 실행한다 (캐시에서 이어서 진행).
#   결과: data_kb_reports/kb_dataset/figures/described_all_opus_<지시문>.json, data_kb_reports/kb_dataset/fig_all_<지시문>/dataset.json
set -uo pipefail
cd "$(dirname "$0")/../.."
DET=${FIG_DETAIL:-plain}; K=.venv/bin/kbsum; M1=module1_dataset_build/configs
.venv/bin/python remote/runbook/make_regions_all.py
$K figures-vlm --config $M1/run_figures_opus_all_$DET.yaml
[ "$DET" = dense ] && $K figures-vlm --config $M1/run_figures_opus_all_dense_rest.yaml
$K split --config $M1/run_split_fig_all_$DET.yaml || true     # PDF 없는 1건 때문에 종료 코드 1이 정상
.venv/bin/python - "$DET" <<'PY'
import collections, json, sys
det = sys.argv[1]
d = json.load(open(f"data_kb_reports/kb_dataset/fig_all_{det}/dataset.json"))
desc = json.load(open(f"data_kb_reports/kb_dataset/figures/described_all_opus_{det}.json"))
figs = [f for r in d for f in (r.get("figures_final") or [])]
have = sum(1 for f in figs if f["fig_id"] in desc)
print(f"정제 데이터 {len(d)}건, 최종 도표 {len(figs)}개, 해석 있음 {have}개, 해석 없음 {len(figs) - have}개")
print("해석 모델:", dict(collections.Counter((v.get("model") if isinstance(v, dict) else None) for v in desc.values())))
PY
