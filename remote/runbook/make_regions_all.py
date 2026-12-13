"""전체 보고서의 최종 도표 목록(사람 검수 상자 + 보정된 탐지 상자)을 해석 단계의 입력 형식으로 만든다.

  .venv/bin/python remote/runbook/make_regions_all.py
  읽음: data_kb_reports/kb_dataset/fig/dataset.json 의 figures_final
  씀:   data_kb_reports/kb_dataset/figures/regions_all_final.json
"""
import collections, json
from pathlib import Path

D = Path(__file__).resolve().parents[2] / "data_kb_reports/kb_dataset"
recs = json.loads((D / "fig/dataset.json").read_text(encoding="utf-8"))
out, c = {}, collections.Counter()
for r in recs:
    ff = r.get("figures_final") or []
    if ff:
        out[r["report_id"]] = [{"region_id": f["fig_id"], "page": int(f["page"]), "bbox": f["bbox"], "kind": f["type"], "caption": f.get("caption") or f.get("label") or "", "score": 1.0} for f in ff]
        c.update(f["type"] for f in ff)
(D / "figures/regions_all_final.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print(f"보고서 {len(out)}건, 도표 {sum(c.values())}개 {dict(c)}")
