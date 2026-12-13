# Colab 셀 하나에 통째로 붙여 실행. 두 번째 DLA 모델(Docling heron-101)로 같은 313건을 탐지한다 (T4 약 5~10분)
import sys
sys.argv = ["dla_heron", "--root", "/content/kb_summary_eval/data_kb_reports"]
import argparse
import json
from pathlib import Path

import pymupdf
import torch
from PIL import Image
from tqdm import tqdm
from transformers import AutoImageProcessor, AutoModelForObjectDetection

KIND = {"picture": "그림", "table": "표", "title": "제목", "section-header": "제목", "text": "텍스트", "list-item": "텍스트",
        "caption": "캡션", "footnote": "각주", "page-header": "머리말·꼬리말", "page-footer": "머리말·꼬리말",
        "formula": "수식", "document index": "목차", "code": "코드", "checkbox-selected": "체크박스",
        "checkbox-unselected": "체크박스", "form": "양식", "key-value region": "양식"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/content/kb_summary_eval/data_kb_reports")
    ap.add_argument("--model", default="docling-project/docling-layout-heron-101")
    ap.add_argument("--out", default=None)
    ap.add_argument("--ids", default=None, help="쉼표로 나눈 보고서 ID. 없으면 요약 있는 보고서 전체")
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--batch", type=int, default=8)
    a = ap.parse_args()
    root = Path(a.root)
    out = Path(a.out) if a.out else root / "kb_dataset/figures/regions_heron_all.json"
    recs = json.loads((root / "kb_dataset/all/dataset.json").read_text(encoding="utf-8"))
    ids = set(a.ids.split(",")) if a.ids else None
    recs = [r for r in recs if (r["report_id"] in ids if ids else r.get("summary_page_start"))]

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    proc = AutoImageProcessor.from_pretrained(a.model)
    model = AutoModelForObjectDetection.from_pretrained(a.model).to(dev).eval()
    names = {int(k): str(v) for k, v in model.config.id2label.items()}
    print("모델", a.model, "장치", dev, "클래스", sorted(set(names.values())))

    res = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    todo = [r for r in recs if r["report_id"] not in res]
    print(f"대상 {len(recs)}건, 남은 {len(todo)}건 → {out}")
    for n, r in enumerate(tqdm(todo, desc="DLA(heron)", unit="건"), 1):
        rid = r["report_id"]
        doc = pymupdf.open(root / "kb_reports" / r["pdf_path"])
        lo = r.get("summary_page_start") or r.get("body_page_start") or 1
        hi = min(r.get("body_page_end") or len(doc), len(doc))
        pnos = list(range(lo, hi + 1))
        regs = []
        for s in range(0, len(pnos), a.batch):
            chunk = pnos[s:s + a.batch]
            imgs, scales = [], []
            for p in chunk:
                pg = doc[p - 1]
                pix = pg.get_pixmap(dpi=a.dpi)
                imgs.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
                scales.append(pg.rect.width / pix.width)
            with torch.no_grad():
                o = model(**proc(images=imgs, return_tensors="pt").to(dev))
            det = proc.post_process_object_detection(o, target_sizes=[im.size[::-1] for im in imgs], threshold=a.conf)
            for p, sc, d in zip(chunk, scales, det):
                boxes = sorted(zip(d["boxes"].tolist(), d["scores"].tolist(), d["labels"].tolist()), key=lambda t: (t[0][1], t[0][0]))
                for i, (bb, c, k) in enumerate(boxes, 1):
                    lab = names.get(int(k), str(k))
                    regs.append({"region_id": f"{rid}_p{p}_h{i}", "page": p, "bbox": [round(v * sc, 1) for v in bb],
                                 "kind": KIND.get(lab.lower().replace("_", " "), lab), "label": lab,
                                 "score": round(float(c), 3), "detector": "heron"})
        res[rid] = regs
        doc.close()
        if n % 10 == 0:
            out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print("완료", len(res), "건, 영역", sum(len(v) for v in res.values()), "개 →", out)


if __name__ == "__main__":
    main()

# 끝나면 결과 내려받기
from google.colab import files
files.download("/content/kb_summary_eval/data_kb_reports/kb_dataset/figures/regions_heron_all.json")
