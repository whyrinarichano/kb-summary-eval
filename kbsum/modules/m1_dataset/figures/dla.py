"""도표 영역 탐지(DLA): PDF 쪽에서 그림·표 영역을 찾아 regions.json 으로 낸다.

탐지기 두 가지를 같은 출력 형식으로 둔다. 사람 상자(annotations/figures.json)와 비교해 고른다.
  vector  GPU 없음. PDF 안의 벡터 그림(선·면)과 삽입 이미지의 사각형을 모아 붙이고, 가까운 캡션 줄을 붙인다.
          KB 보고서는 스캔본이 0건이고 차트 대부분이 벡터라 기준선으로 쓴다
  yolo    DocLayout-YOLO(DocStructBench 가중치). 쪽 이미지를 렌더링해 figure/table 상자를 낸다. GPU 권장
          (사내 문서 파싱 엔진의 DLA 단계와 같은 역할. 공개 가중치로 재현한다)

출력: {report_id: [{"region_id","page","bbox"(PDF pt),"kind"(그림/표),"score","caption","text","numbers","detector"}]}
text 는 영역 안의 PDF 글자층이다. 벡터 차트는 축·범례·데이터 라벨이 글자로 남아 있어, 이후 VLM이 읽은 수치를 검증하는 데 쓴다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger

log = get_logger("m1.dla")
KEYS = {"dataset", "pdf_root", "out", "ids", "detector", "dpi", "conf", "device", "model_path", "pages", "layout"}
CAPTION_RE = re.compile(r"^\s*[\[<〈【(]?\s*(그림|표|도표|차트|Figure|Table)\s*[\dⅠⅡⅢⅣⅤ\-\.]*\s*[\]>〉】)]?", re.I)
NUM_RE = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")
YOLO_REPO = "juliozhao/DocLayout-YOLO-DocStructBench"
YOLO_FILE = "doclayout_yolo_docstructbench_imgsz1024.pt"
YOLO_KIND = {"figure": "그림", "table": "표"}
# layout: all 일 때 쓰는 전체 클래스 (요약 쪽 소제목 상자·읽는 순서 복원용)
YOLO_KIND_ALL = {**YOLO_KIND, "title": "제목", "plain text": "텍스트", "abandon": "머리말·꼬리말",
                 "figure_caption": "그림 캡션", "table_caption": "표 캡션", "table_footnote": "표 주석",
                 "isolate_formula": "수식", "formula_caption": "수식 캡션"}


# ── 공통 ────────────────────────────────────────────────────────────────
def iou(a: list[float], b: list[float]) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def _merge(rects: list[list[float]], gap: float) -> list[list[float]]:
    """겹치거나 gap 안으로 붙은 사각형을 합친다 (막대 하나하나를 차트 하나로)."""
    rs = [list(r) for r in rects]
    changed = True
    while changed:
        changed = False
        out: list[list[float]] = []
        while rs:
            r = rs.pop()
            i = 0
            while i < len(rs):
                o = rs[i]
                if not (o[0] > r[2] + gap or o[2] < r[0] - gap or o[1] > r[3] + gap or o[3] < r[1] - gap):
                    r = [min(r[0], o[0]), min(r[1], o[1]), max(r[2], o[2]), max(r[3], o[3])]
                    rs.pop(i)
                    changed = True
                else:
                    i += 1
            out.append(r)
        rs = out
    return rs


def region_text(page, bbox: list[float]) -> str:
    import pymupdf
    words = page.get_text("words", clip=pymupdf.Rect(*bbox))
    lines: dict[tuple, list] = {}
    for w in words:
        lines.setdefault((w[5], w[6]), []).append(w)
    return "\n".join(" ".join(x[4] for x in sorted(v, key=lambda x: x[0])) for _, v in sorted(lines.items()))


def find_caption(page, bbox: list[float], max_gap: float = 40.0) -> str:
    """영역 바로 위(없으면 아래)의 캡션 줄. KB 양식은 캡션이 차트 위에 있다. 캡션 띠가 상자 안 맨 위에 들어간 양식도 있다."""
    best, best_d = "", 1e9
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if not t or not CAPTION_RE.match(t):
                continue
            x0, y0, x1, y1 = ln["bbox"]
            if x1 < bbox[0] - 5 or x0 > bbox[2] + 5:
                continue
            if y1 <= bbox[1] + 3:
                d = bbox[1] - y1
            elif y0 >= bbox[1] - 3 and y1 <= bbox[1] + 30:
                d = 0.5                                  # 상자 안 맨 위 캡션 띠
            elif y0 >= bbox[3] - 3:
                d = y0 - bbox[3] + max_gap / 2
            else:
                d = 1e9
            if 0 <= d <= max_gap and d < best_d:
                best, best_d = t, d
    return best


def _finish(page, rid: str, pno: int, boxes: list[tuple[list[float], str, float]], detector: str) -> list[dict]:
    out = []
    for i, (bb, kind, score) in enumerate(sorted(boxes, key=lambda x: (x[0][1], x[0][0])), 1):
        txt = region_text(page, bb)
        out.append({"region_id": f"{rid}_p{pno}_{detector[0]}{i}", "page": pno, "bbox": [round(v, 1) for v in bb],
                    "kind": kind, "score": round(score, 3), "caption": find_caption(page, bb), "text": txt[:2000],
                    "numbers": NUM_RE.findall(txt)[:200], "detector": detector})
    return out


# ── 탐지기 1: 벡터 그림 (GPU 없음) ─────────────────────────────────────
def detect_vector(page, rid: str, pno: int, min_side: float = 60.0) -> list[dict]:
    W, H = page.rect.width, page.rect.height
    rects = []
    for dr in page.get_drawings():
        r = dr.get("rect")
        if r is None or r.is_empty:
            continue
        if r.width > 0.9 * W and r.height < 4:          # 머리글·바닥글 가로줄
            continue
        if r.width * r.height > 0.5 * W * H:            # 쪽 배경·본문 테두리 상자 (KB 양식은 본문 영역 전체에 테두리)
            continue
        rects.append([r.x0, r.y0, r.x1, r.y1])
    for info in page.get_image_info():
        x0, y0, x1, y1 = info["bbox"]
        if (x1 - x0) > 20 and (y1 - y0) > 20:
            rects.append([x0, y0, x1, y1])
    merged = [r for r in _merge(rects, gap=6.0) if (r[2] - r[0]) >= min_side and (r[3] - r[1]) >= min_side * 0.6]
    merged = [r for r in merged if not ((r[2] - r[0]) > 0.9 * W and (r[3] - r[1]) > 0.9 * H)]
    merged = [r for r in merged if not (r[3] < 0.1 * H or r[1] > 0.92 * H)]   # 머리글·바닥글 로고
    boxes = []
    for r in merged:
        txt = region_text(page, r)
        kind = "표" if (txt.count("\n") >= 4 and len(page.get_drawings()) and _looks_table(page, r)) else "그림"
        boxes.append((r, kind, 1.0))
    return _finish(page, rid, pno, boxes, "vector")


def _looks_table(page, r: list[float]) -> bool:
    """영역 안 선이 대부분 수평·수직이고 글자가 격자로 놓였으면 표."""
    hv = tot = 0
    for dr in page.get_drawings():
        rr = dr.get("rect")
        if rr is None or rr.x0 < r[0] - 1 or rr.x1 > r[2] + 1 or rr.y0 < r[1] - 1 or rr.y1 > r[3] + 1:
            continue
        for it in dr.get("items", []):
            if it[0] == "l":
                tot += 1
                p, q = it[1], it[2]
                hv += int(abs(p.x - q.x) < 0.5 or abs(p.y - q.y) < 0.5)
            elif it[0] == "re":
                tot += 1
                hv += 1
    return tot >= 6 and hv / tot > 0.95 and _caption_says_table(page, r)


def _caption_says_table(page, r: list[float]) -> bool:
    c = find_caption(page, r)
    return bool(re.match(r"^\s*[\[<〈【(]?\s*(표|Table)", c, re.I)) if c else True


# ── 탐지기 2: DocLayout-YOLO ───────────────────────────────────────────
class YoloDetector:
    def __init__(self, model_path: Optional[str], conf: float, device: Optional[str], dpi: int, imgsz: int = 1024,
                 kinds: Optional[dict] = None):
        self.kinds = kinds or YOLO_KIND
        try:
            from doclayout_yolo import YOLOv10
        except ImportError as e:
            raise ConfigError("detector: yolo 는 `pip install doclayout-yolo` 가 필요합니다 (GPU 서버에서 실행 권장)") from e
        if model_path is None:
            from huggingface_hub import hf_hub_download
            model_path = hf_hub_download(repo_id=YOLO_REPO, filename=YOLO_FILE)
        if device is None:
            import torch
            device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.model, self.conf, self.device, self.dpi, self.imgsz = YOLOv10(model_path), conf, device, dpi, imgsz

    def detect(self, page, rid: str, pno: int) -> list[dict]:
        from PIL import Image
        pix = page.get_pixmap(dpi=self.dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        sx, sy = page.rect.width / pix.width, page.rect.height / pix.height
        res = self.model.predict(img, imgsz=self.imgsz, conf=self.conf, device=self.device, verbose=False)
        boxes = []
        for r in res:
            names = r.names
            for (x0, y0, x1, y1), c, k in zip(r.boxes.xyxy.cpu().tolist(), r.boxes.conf.cpu().tolist(), r.boxes.cls.cpu().tolist()):
                kind = self.kinds.get(str(names.get(int(k), "")).lower())
                if kind:
                    boxes.append(([x0 * sx, y0 * sy, x1 * sx, y1 * sy], kind, float(c)))
        return _finish(page, rid, pno, boxes, "yolo")


# ── 실행 ────────────────────────────────────────────────────────────────
def run_dla(dataset: Path, pdf_root: Path, out: Path, ids: Optional[list[str]], detector: str, dpi: int = 150,
            conf: float = 0.25, device: Optional[str] = None, model_path: Optional[str] = None,
            pages: str = "body", layout: str = "figures") -> dict[str, list[dict]]:
    import pymupdf
    from tqdm import tqdm
    recs = [r for r in json.loads(dataset.read_text(encoding="utf-8")) if not ids or r["report_id"] in ids]
    yolo = YoloDetector(model_path, conf, device, dpi, kinds=YOLO_KIND_ALL if layout == "all" else None) if detector == "yolo" else None
    res: dict[str, list[dict]] = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    todo = [r for r in recs if r["report_id"] not in res]          # 이어하기: 이미 끝난 보고서는 건너뛴다
    if len(todo) < len(recs):
        log.info("이미 끝난 %d건은 건너뜁니다", len(recs) - len(todo))
    for i, r in enumerate(tqdm(todo, desc=f"DLA({detector})", unit="건"), 1):
        rid = r["report_id"]
        doc = pymupdf.open(pdf_root / r["pdf_path"])
        lo = 1 if pages == "all" else (r.get("summary_page_start") or r.get("body_page_start") or 1)
        hi = len(doc) if pages == "all" else (r.get("body_page_end") or len(doc))
        if pages == "summary":                                     # 요약 쪽만
            lo = r.get("summary_page_start") or 0
            hi = (r.get("summary_page_end") or lo) if lo else -1
        regs = []
        for pno in range(lo, min(hi, len(doc)) + 1):
            page = doc[pno - 1]
            regs += yolo.detect(page, rid, pno) if yolo else detect_vector(page, rid, pno)
        res[rid] = regs
        doc.close()
        if i % 10 == 0:
            write_json(out, res)                                    # 10건마다 중간 저장
    write_json(out, res)
    log.info("DLA(%s) %d건, 영역 %d개 → %s", detector, len(recs), sum(len(v) for v in res.values()), out)
    return res


def dla_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "pdf_root", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    ids = d.get("ids")
    det = d.get("detector", "vector")
    if det not in ("vector", "yolo"):
        raise ConfigError(f"{path}: detector 는 vector 또는 yolo")
    run_dla(rp(d["dataset"]), rp(d["pdf_root"]), rp(d["out"]), None if ids in (None, "all") else [str(x) for x in ids],
            det, int(d.get("dpi", 150)), float(d.get("conf", 0.25)), d.get("device"), d.get("model_path"), d.get("pages", "body"), d.get("layout", "figures"))
    return 0
