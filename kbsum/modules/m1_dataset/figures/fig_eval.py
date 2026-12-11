"""도표 정제 품질 측정. 두 가지를 잰다.

1. 탐지(DLA) 정확도: 사람이 검수 화면에서 그린 상자(annotations/figures.json)를 정답으로,
   탐지 영역과 IoU >= 0.5 로 짝지어 정밀도·재현율·F1. 사람이 '이 쪽 검수 완료'로 표시한 쪽만 센다
   (상자가 없는 쪽도 정답이 '도표 없음'이 되도록).
2. 해석(VLM) 수치 정확도: 정답 데이터를 따로 만들지 않고 PDF 글자층을 쓴다.
   벡터 차트·표는 데이터 라벨이 글자로 남아 있다. VLM이 읽은 수치 중 영역 글자층에 있는 비율(정밀도),
   영역 글자층 수치 중 VLM이 읽은 비율(재현율). 글자층에 수치가 없는 영역(이미지 차트)은 따로 센다.
   이 영역들이 VLM 없이는 정보가 사라지는 부분이고, 사람 표본 검수가 필요한 부분이다.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger
from kbsum.modules.m1_dataset.figures.dla import iou

log = get_logger("m1.fig_eval")
KEYS = {"regions", "human", "described", "out", "iou"}
NUM_RE = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")
APPROX_RE = re.compile(r"근사|약\s*-?\d|~|≈|추정|판독")


def _norm_num(s: str) -> Optional[str]:
    s = s.replace(",", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return f"{v:g}"


def detection(regions: dict[str, list[dict]], human: dict[str, dict], thr: float = 0.5) -> dict[str, Any]:
    tp = fp = fn = 0
    by_kind = defaultdict(lambda: [0, 0, 0])
    pages = 0
    for rid, h in human.items():
        done = set(h.get("reviewed_pages", []))
        if not done:
            continue
        gold = [b for b in h.get("boxes", []) if b["page"] in done]
        pred = [g for g in regions.get(rid, []) if g["page"] in done]
        pages += len(done)
        used = set()
        for b in gold:
            best, bj = 0.0, None
            for j, g in enumerate(pred):
                if j in used or g["page"] != b["page"]:
                    continue
                v = iou(b["bbox"], g["bbox"])
                if v > best:
                    best, bj = v, j
            k = b.get("type", "?")
            if bj is not None and best >= thr:
                used.add(bj)
                tp += 1
                by_kind[k][0] += 1
            else:
                fn += 1
                by_kind[k][2] += 1
        fp += len(pred) - len(used)
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    return {"pages": pages, "tp": tp, "fp": fp, "fn": fn, "precision": round(p, 4) if p is not None else None,
            "recall": round(r, 4) if r is not None else None,
            "f1": round(2 * p * r / (p + r), 4) if p and r else None,
            "recall_by_human_type": {k: round(v[0] / (v[0] + v[2]), 4) if v[0] + v[2] else None for k, v in by_kind.items()}}


def values(regions: dict[str, list[dict]], described: dict[str, dict]) -> dict[str, Any]:
    n_reg = n_text = n_img = 0
    vp_hit = vp_n = vr_hit = vr_n = 0
    n_vals = n_approx = 0
    for rid, rs in regions.items():
        for g in rs:
            d = described.get(g["region_id"])
            if not d:
                continue
            n_reg += 1
            layer = {x for x in (_norm_num(s) for s in g.get("numbers", [])) if x is not None}
            vlm = set()
            for it in d.get("data", []):
                n_vals += 1
                if APPROX_RE.search(str(it.get("value", ""))):
                    n_approx += 1          # 눈금으로 읽은 값: 글자층에 없는 게 정상이라 정밀도에서 뺀다
                    continue
                for s in NUM_RE.findall(str(it.get("value", ""))):
                    x = _norm_num(s)
                    if x is not None:
                        vlm.add(x)
            if len(layer) >= 3:
                n_text += 1
                vp_n += len(vlm)
                vp_hit += len(vlm & layer)
                vr_n += len(layer)
                vr_hit += len(vlm & layer)
            else:
                n_img += 1
    return {"regions_described": n_reg, "regions_with_text_numbers": n_text, "regions_image_only": n_img,
            "n_values": n_vals, "approx_share": round(n_approx / n_vals, 4) if n_vals else None,
            "exact_claimed_values_in_text_regions": vp_n,
            "value_precision": round(vp_hit / vp_n, 4) if vp_n else None,
            "value_recall": round(vr_hit / vr_n, 4) if vr_n else None,
            "note": "precision = VLM 이 정확한 값이라고 낸 수치(약·근사치 표시 제외) 중 영역 글자층에 있는 비율. recall 의 분모(글자층 수치)에는 축 눈금·날짜가 섞여 있어 하한값으로만 본다. 글자층 수치 3개 미만 영역은 이미지 차트로 보고 제외"}


def run_fig_eval(regions_path: Path, human_path: Optional[Path], described_path: Optional[Path], out: Path, thr: float) -> dict:
    regions = json.loads(regions_path.read_text(encoding="utf-8"))
    res: dict[str, Any] = {"n_reports": len(regions), "n_regions": sum(len(v) for v in regions.values()),
                           "regions_with_text_numbers": sum(1 for v in regions.values() for g in v if len(g.get("numbers", [])) >= 3)}
    if human_path and human_path.exists():
        res["detection"] = detection(regions, json.loads(human_path.read_text(encoding="utf-8")), thr)
    if described_path and described_path.exists():
        res["values"] = values(regions, json.loads(described_path.read_text(encoding="utf-8")))
    write_json(out, res)
    log.info("도표 평가 → %s %s", out, json.dumps({k: v for k, v in res.items() if k != "values"}, ensure_ascii=False)[:300])
    return res


def fig_eval_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    if "regions" not in d or "out" not in d:
        raise ConfigError(f"{path}: regions, out 이 필요합니다")

    def rp(x):
        return None if not x else (Path(x) if Path(x).is_absolute() else (path.parent / x).resolve())
    run_fig_eval(rp(d["regions"]), rp(d.get("human")), rp(d.get("described")), rp(d["out"]), float(d.get("iou", 0.5)))
    return 0
