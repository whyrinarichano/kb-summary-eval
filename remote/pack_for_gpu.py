"""GPU 서버로 올릴 묶음을 만든다: 코드 + 설정 + 데이터셋 + 대상 보고서 PDF 만.
사용: .venv/bin/python remote/pack_for_gpu.py module1_dataset_build/configs/run_dla_yolo.yaml <출력.zip>
PDF 가 들어가므로 출력 파일은 공유 드라이브·공개 저장소에 두지 말고, 작업이 끝나면 서버에서 지운다.
"""
import json
import sys
import zipfile
from pathlib import Path

import yaml

root = Path(__file__).resolve().parent.parent
cfg_path, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
ex = root / "data_kb_reports"
ids = cfg.get("ids")
recs = json.loads((ex / "kb_dataset/all/dataset.json").read_text(encoding="utf-8"))
recs = [r for r in recs if ids in (None, "all") or r["report_id"] in set(map(str, ids))]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in list((root / "kbsum").rglob("*.py")) + list((root / "kbsum").rglob("*.html")) + \
             [root / "pyproject.toml", root / "remote/gpu_dla.sh", root / "remote/runpod_vllm.sh"] + list(ex.glob("*.yaml")):
        z.write(p, p.relative_to(root.parent))
    z.write(ex / "kb_dataset/all/dataset.json", (ex / "kb_dataset/all/dataset.json").relative_to(root.parent))
    for r in recs:
        p = ex / "kb_reports" / r["pdf_path"]
        z.write(p, p.relative_to(root.parent))
print(f"{out}: 보고서 {len(recs)}건, {out.stat().st_size / 1e6:.1f}MB")
