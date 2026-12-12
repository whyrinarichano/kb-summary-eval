"""검수 결과 저장소. JSON이 원본이고, 저장할 때마다 같은 내용의 CSV를 다시 쓴다."""

from __future__ import annotations

import csv
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

BOUNDARY_FIELDS = ["report_id", "status", "has_summary", "summary_start", "summary_end", "body_start", "body_end",
                   "auto_summary_start", "auto_summary_end", "auto_body_start", "note", "updated_at"]
FIGURE_FIELDS = ["report_id", "fig_id", "page", "type", "x0", "y0", "x1", "y1", "label", "note", "updated_at"]
STATUSES = ["미검수", "확인", "수정", "보류"]
FIG_TYPES = ["표", "그래프", "이미지"]
FORM_FIELDS = ["report_id", "has_summary", "auto_has_summary", "form", "auto_form", "note", "updated_at"]
QC_FIELDS = ["report_id", "ok", "reasons", "problem", "note", "summary_fix_chars", "updated_at"]
TYPE_FIELDS = ["report_id", "type", "type_v1", "auto_type", "summary_ok", "note", "updated_at"]


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _atomic_write(p: Path, text: str) -> None:
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(p)


class Store:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.bp, self.fp, self.tp = root / "boundary.json", root / "figures.json", root / "types.json"
        self.mp = root / "forms.json"
        self.qp = root / "qc.json"

    # ── 경계 ──
    def boundaries(self) -> dict[str, dict]:
        return _load(self.bp)

    def save_boundary(self, rid: str, d: dict[str, Any]) -> dict:
        clean = {"status": d.get("status") if d.get("status") in STATUSES else "확인",
                 "has_summary": bool(d.get("has_summary"))}
        for k in ("summary_start", "summary_end", "body_start", "body_end",
                  "auto_summary_start", "auto_summary_end", "auto_body_start"):
            v = d.get(k)
            clean[k] = int(v) if v not in (None, "") else None
        if not clean["has_summary"]:
            clean["summary_start"] = clean["summary_end"] = None
        clean["note"] = str(d.get("note") or "")[:1000]
        clean["updated_at"] = datetime.now().isoformat(timespec="seconds")
        with self.lock:
            allb = _load(self.bp)
            allb[rid] = clean
            _atomic_write(self.bp, json.dumps(allb, ensure_ascii=False, indent=1))
            with (self.root / "boundary.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=BOUNDARY_FIELDS)
                w.writeheader()
                for k in sorted(allb):
                    w.writerow({"report_id": k, **{c: allb[k].get(c) for c in BOUNDARY_FIELDS[1:]}})
        return clean

    # ── 그림 ──
    def figures(self) -> dict[str, dict]:
        return _load(self.fp)

    def save_figures(self, rid: str, d: dict[str, Any]) -> dict:
        boxes = []
        for i, b in enumerate(d.get("boxes") or []):
            if b.get("type") not in FIG_TYPES:
                continue
            boxes.append({"fig_id": b.get("fig_id") or f"{rid}_p{int(b['page'])}_{i + 1}", "page": int(b["page"]),
                          "type": b["type"], "bbox": [round(float(x), 2) for x in b["bbox"]],
                          "label": str(b.get("label") or "")[:200], "note": str(b.get("note") or "")[:500],
                          **({"dla_id": str(b["dla_id"])[:80]} if b.get("dla_id") else {})})
        rec = {"boxes": boxes, "reviewed_pages": sorted({int(x) for x in d.get("reviewed_pages") or []}),
               "updated_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            allf = _load(self.fp)
            allf[rid] = rec
            _atomic_write(self.fp, json.dumps(allf, ensure_ascii=False, indent=1))
            with (self.root / "figures.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIGURE_FIELDS)
                w.writeheader()
                for k in sorted(allf):
                    for b in allf[k]["boxes"]:
                        x0, y0, x1, y1 = b["bbox"]
                        w.writerow({"report_id": k, "fig_id": b["fig_id"], "page": b["page"], "type": b["type"],
                                    "x0": x0, "y0": y0, "x1": x1, "y1": y1, "label": b["label"], "note": b["note"],
                                    "updated_at": allf[k]["updated_at"]})
        return rec

    # ── 요약 유형 ──
    def types(self) -> dict[str, dict]:
        return _load(self.tp)

    def save_type(self, rid: str, d: dict[str, Any], allowed: list[str]) -> dict:
        rec = {"type": d.get("type") if d.get("type") in allowed else None,
               "auto_type": d.get("auto_type") if d.get("auto_type") in allowed else None,
               "summary_ok": bool(d.get("summary_ok", True)),
               "type_v1": (self.types().get(rid) or {}).get("type_v1"),
               "note": str(d.get("note") or "")[:500],
               "updated_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            allt = _load(self.tp)
            allt[rid] = rec
            _atomic_write(self.tp, json.dumps(allt, ensure_ascii=False, indent=1))
            with (self.root / "types.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=TYPE_FIELDS)
                w.writeheader()
                for k in sorted(allt):
                    w.writerow({"report_id": k, **{c: allt[k].get(c) for c in TYPE_FIELDS[1:]}})
        return rec

    # ── 요약 유무 + 문서 형태 ──
    def forms(self) -> dict[str, dict]:
        return _load(self.mp)

    def save_form(self, rid: str, d: dict[str, Any], allowed: list[str]) -> dict:
        rec = {"has_summary": bool(d.get("has_summary")), "auto_has_summary": bool(d.get("auto_has_summary")),
               "form": d.get("form") if d.get("form") in allowed else None,
               "auto_form": d.get("auto_form") if d.get("auto_form") in allowed else None,
               "note": str(d.get("note") or "")[:500], "updated_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            allm = _load(self.mp)
            allm[rid] = rec
            _atomic_write(self.mp, json.dumps(allm, ensure_ascii=False, indent=1))
            with (self.root / "forms.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FORM_FIELDS)
                w.writeheader()
                for k in sorted(allm):
                    w.writerow({"report_id": k, **{c: allm[k].get(c) for c in FORM_FIELDS[1:]}})
        return rec

    def labels(self) -> dict[str, dict]:
        return _load(self.root / "labels.json")

    def save_label(self, iid: str, d: dict[str, Any]) -> dict:
        rec = {"answer": d.get("answer") if d.get("answer") in ("O", "X", "?") else None,
               "memo": str(d.get("memo") or "")[:2000], "updated_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            al = _load(self.root / "labels.json")
            al[iid] = rec
            _atomic_write(self.root / "labels.json", json.dumps(al, ensure_ascii=False, indent=1))
        return rec

    def qc(self) -> dict[str, dict]:
        return _load(self.qp)

    def save_qc(self, rid: str, d: dict[str, Any]) -> dict:
        fix = str(d.get("summary_fix") or "").strip()[:50000]          # 요약 정정본: 길이를 자르지 않는다(5만 자 안전 상한)
        rec = {"ok": d.get("ok") if d.get("ok") in (True, False) else None, "reasons": "; ".join(d.get("reasons") or []),
               "problem": [x for x in (d.get("problem") or []) if isinstance(x, str)][:10],
               "note": str(d.get("note") or "")[:5000], "summary_fix": fix, "summary_fix_chars": len(fix),
               "updated_at": datetime.now().isoformat(timespec="seconds")}
        with self.lock:
            allq = _load(self.qp)
            allq[rid] = rec
            _atomic_write(self.qp, json.dumps(allq, ensure_ascii=False, indent=1))
            with (self.root / "qc.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=QC_FIELDS)
                w.writeheader()
                for k in sorted(allq):
                    w.writerow({"report_id": k, **{c: ("; ".join(allq[k].get(c) or []) if c == "problem" else allq[k].get(c)) for c in QC_FIELDS[1:]}})
        return rec
