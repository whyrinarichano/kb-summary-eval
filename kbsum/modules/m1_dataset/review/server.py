"""검수 서버. 127.0.0.1 에서만 연다(원문 PDF를 다루므로 외부에 열지 않는다)."""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.logging import get_logger
from kbsum.modules.m1_dataset.review.store import FIG_TYPES, STATUSES, Store
from kbsum.modules.m1_dataset.review.types import FORMS, TYPES, auto_form, auto_type, issue_sub

log = get_logger("m1.review")
STATIC = Path(__file__).parent / "static"
KEYS = {"dataset", "pdf_root", "annotations", "port", "regions", "queue"}


class App:
    def __init__(self, dataset: Path, pdf_root: Path, annotations: Path, regions: Optional[Path] = None,
                 queue: Optional[Path] = None):
        self.pdf_root = pdf_root
        _q = json.loads(queue.read_text(encoding="utf-8")) if queue and queue.exists() else {}
        self.queue, self.type_queue = _q.get("queue", {}), _q.get("type_queue", {})
        self.regions = json.loads(regions.read_text(encoding="utf-8")) if regions and regions.exists() else {}
        self.store = Store(annotations)
        recs = json.loads(dataset.read_text(encoding="utf-8"))
        self.recs = {r["report_id"]: r for r in recs}
        self.order = [r["report_id"] for r in recs]
        self._docs: dict[str, Any] = {}
        self._lock = threading.Lock()
        mp = annotations / "rule_misses.json"
        self.misses = json.loads(mp.read_text(encoding="utf-8")).get("misses", {}) if mp.exists() else {}
        pp = dataset.parent / "profile.csv"
        import csv
        self.profile = {r["report_id"]: r for r in csv.DictReader(pp.open(encoding="utf-8-sig"))} if pp.exists() else {}

    def landscape(self, rid: str) -> bool:
        if not hasattr(self, "_land"):
            self._land = {}
        if rid not in self._land:
            try:
                d = self.doc(rid)
                pg = d[min(1, len(d) - 1)]
                self._land[rid] = pg.rect.width > pg.rect.height
            except Exception:
                self._land[rid] = False
        return self._land[rid]

    def form_listing(self) -> list[dict]:
        """418건 전체: 요약 유무(경계 검수값 우선) + 문서 형태 제안."""
        bnd, frm = self.store.boundaries(), self.store.forms()
        out = []
        for rid in self.order:
            r = self.recs[rid]
            if not r.get("pdf_path"):
                continue
            f, why = auto_form(r, self.landscape(rid))
            m = frm.get(rid, {})
            out.append({"report_id": rid, "title": r.get("title"), "series": r.get("series"), "pub_date": r.get("pub_date"),
                        "n_pages": r.get("n_pages"), "pdf_creator": r.get("pdf_creator"),
                        "summary_start": r.get("summary_page_start"), "summary_end": r.get("summary_page_end"),
                        "body_start": r.get("body_page_start"), "auto_has_summary": bool(r.get("has_summary")),
                        "boundary_status": bnd.get(rid, {}).get("status", "미검수"),
                        "auto_form": f, "auto_reason": why.strip(),
                        "done": bool(m), "has_summary": m.get("has_summary", bool(r.get("has_summary"))),
                        "form": m.get("form"), "note": m.get("note", "")})
        return out

    def type_listing(self) -> list[dict]:
        """요약 있는 보고서(검수값 우선)의 제안 유형, 확정 유형, 요약 쪽."""
        bnd, typ, frm = self.store.boundaries(), self.store.types(), self.store.forms()
        out = []
        for rid in self.order:
            r = self.recs[rid]
            if not r.get("has_summary"):
                continue
            at, why = auto_type(r, self.profile.get(rid))
            t = typ.get(rid, {})
            out.append({"report_id": rid, "title": r.get("title"), "series": r.get("series"), "pub_date": r.get("pub_date"),
                        "n_pages": r.get("n_pages"), "summary_start": r.get("summary_page_start"),
                        "summary_end": r.get("summary_page_end"), "body_start": r.get("body_page_start"),
                        "summary_chars": r.get("summary_chars"), "body_chars": r.get("body_chars"),
                        "compression_ratio": r.get("compression_ratio"),
                        "boundary_status": bnd.get(rid, {}).get("status", "미검수"),
                        "auto_type": at, "auto_reason": why, "issue_sub": issue_sub(self.profile.get(rid)),
                        "form": frm.get(rid, {}).get("form"),
                        "type": t.get("type"), "summary_ok": t.get("summary_ok", True), "note": t.get("note", "")})
        return out

    def label_items(self) -> list[dict]:
        """Judge 검증 표본. Judge 판정은 가리고(blind) 사람 답만 돌려준다."""
        p = self.store.root / "label_sample.json"
        if not p.exists():
            return []
        saved = self.store.labels()
        return [{"id": it["id"], "kind": it["kind"], "report_id": it["report_id"], "title": it["title"],
                 "answer": saved.get(it["id"], {}).get("answer"), "memo": saved.get(it["id"], {}).get("memo", "")}
                for it in json.loads(p.read_text(encoding="utf-8"))["items"]]

    def label_detail(self, iid: str) -> dict:
        items = {it["id"]: it for it in json.loads((self.store.root / "label_sample.json").read_text(encoding="utf-8"))["items"]}
        it = items[iid]
        r = self.recs[it["report_id"]]
        out = {k: it.get(k) for k in ("id", "kind", "report_id", "title", "text", "unit_text", "importance")}
        out["summary_text"] = r.get("summary_text") or ""
        body = r.get("body_text") or ""
        paras = [x.strip() for x in body.split("\n") if len(x.strip()) >= 15]
        norm = lambda t: re.sub(r"[^0-9A-Za-z가-힣]", "", t)
        q = norm(it["text"])
        qb = {q[i:i + 2] for i in range(len(q) - 1)}
        qn = set(re.findall(r"\d+(?:\.\d+)?", it["text"]))
        def score(x: str) -> float:
            n = norm(x)
            b = {n[i:i + 2] for i in range(len(n) - 1)}
            return len(qb & b) / max(1, len(qb)) + 0.3 * len(qn & set(re.findall(r"\d+(?:\.\d+)?", x)))
        top = sorted(range(len(paras)), key=lambda i: -score(paras[i]))[:6]
        out["passages"] = [{"i": i, "text": paras[i][:900]} for i in sorted(top)]
        out["body_text"] = body
        fig = [f for f in (r.get("figures") or []) if isinstance(f, dict)]
        out["first_page"] = r.get("body_page_start") or 1
        out["answer"] = self.store.labels().get(iid, {}).get("answer")
        out["memo"] = self.store.labels().get(iid, {}).get("memo", "")
        return out

    def qc_listing(self) -> list[dict]:
        """요약 있는 보고서 중 자동 점검에 걸린 것: 이유, 요약 전문, 본문 앞뒤."""
        from kbsum.modules.m1_dataset.split.qc import reasons
        saved, typ, out = self.store.qc(), self.store.types(), []
        for rid in self.order:
            r = self.recs[rid]
            if not r.get("has_summary"):
                continue
            why = reasons(r)
            if not why:
                continue
            q = saved.get(rid, {})
            out.append({"report_id": rid, "title": r.get("title"), "series": r.get("series"), "pub_date": r.get("pub_date"),
                        "type": typ.get(rid, {}).get("type"), "n_pages": r.get("n_pages"),
                        "summary_start": r.get("summary_page_start"), "summary_end": r.get("summary_page_end"),
                        "body_start": r.get("body_page_start"), "body_end": r.get("body_page_end"),
                        "summary_chars": r.get("summary_chars"), "body_chars": r.get("body_chars"),
                        "compression_ratio": r.get("compression_ratio"), "reasons": why,
                        "summary_text": r.get("summary_text") or "", "body_head": (r.get("body_text") or "")[:2500],
                        "body_tail": (r.get("body_text") or "")[-1200:],
                        "ok": q.get("ok"), "note": q.get("note", ""), "problem": q.get("problem", []),
                        "summary_fix": q.get("summary_fix", ""), "summary_auto": r.get("summary_text_auto")})
        return out

    def miss_reasons(self, rid: str, saved: Optional[dict]) -> list[str]:
        """규칙이 검수값과 달랐던 이력 + 지금 규칙(auto_boundary)이 저장된 검수값과 다른지."""
        out = list(self.misses.get(rid, []))
        a = self.recs[rid].get("auto_boundary")
        if saved and saved.get("status") in ("확인", "수정") and a:
            has = bool(saved.get("has_summary"))
            gold = (has, saved.get("summary_start") if has else None, saved.get("summary_end") if has else None,
                    saved.get("body_start"), saved.get("body_end"))
            pred = (bool(a.get("has_summary")), a.get("summary_start"), a.get("summary_end"), a.get("body_start"), a.get("body_end"))
            if gold != pred:
                out.append("현재 규칙도 검수값과 다름")
        return out

    def doc(self, rid: str):
        import pymupdf
        with self._lock:
            if rid not in self._docs:
                if len(self._docs) > 20:
                    self._docs.pop(next(iter(self._docs))).close()
                self._docs[rid] = pymupdf.open(self.pdf_root / self.recs[rid]["pdf_path"])
            return self._docs[rid]

    def listing(self) -> list[dict]:
        bnd, fig = self.store.boundaries(), self.store.figures()
        frm, typ = self.store.forms(), self.store.types()
        out = []
        for rid in self.order:
            r = self.recs[rid]
            has = frm.get(rid, {}).get("has_summary", bool(r.get("has_summary")))   # 요약 유무 검수값 우선
            out.append({"report_id": rid, "title": r.get("title"), "series": r.get("series"), "pub_date": r.get("pub_date"),
                        "n_pages": r.get("n_pages"), "has_summary": has,
                        "type": typ.get(rid, {}).get("type") or (auto_type(r, self.profile.get(rid))[0] if has else None),
                        "flags": r.get("quality_flags", []),
                        "reasons": r.get("review_reasons", []),
                        "misses": self.miss_reasons(rid, bnd.get(rid)),
                        "status": bnd.get(rid, {}).get("status", "미검수"),
                        "n_boxes": len(fig.get(rid, {}).get("boxes", [])),
                        "n_reviewed_pages": len(fig.get(rid, {}).get("reviewed_pages", [])),
                        "n_dla": len(self.regions.get(rid, [])), "queue": self.queue.get(rid, []), "tq": self.type_queue.get(rid, []),
                        "rev": fig.get(rid, {}).get("reviewed_pages", [])})
        return out

    def report(self, rid: str) -> dict:
        r = self.recs[rid]
        keep = ["report_id", "title", "series", "pub_date", "url", "n_pages", "pdf_creator", "has_summary",
                "summary_heading", "summary_page_start", "summary_page_end", "summary_text", "summary_chars",
                "body_page_start", "body_page_end", "body_chars", "compression_ratio", "split_method",
                "quality_flags", "toc_pages", "captions", "auto_boundary", "figures", "review_reasons"]
        out = {k: r.get(k) for k in keep}
        out["body_head"] = (r.get("body_text") or "")[:1500]
        out["body_tail"] = (r.get("body_text") or "")[-800:]
        out["boundary_saved"] = self.store.boundaries().get(rid)
        out["figures_saved"] = self.store.figures().get(rid)
        out["misses"] = self.miss_reasons(rid, out["boundary_saved"])
        return out

    def page_text(self, rid: str, a: int, b: int) -> str:
        d = self.doc(rid)
        a, b = max(1, a), min(len(d), b)
        return "\n\n".join(f"──── {i}쪽 ────\n{d[i - 1].get_text()}" for i in range(a, b + 1))

    def page_png(self, rid: str, n: int, dpi: int) -> tuple[bytes, float, float]:
        d = self.doc(rid)
        pg = d[n - 1]
        return pg.get_pixmap(dpi=dpi).tobytes("png"), pg.rect.width, pg.rect.height


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def _rid(self, rid):
            if rid not in app.recs:
                self._json({"error": f"없는 보고서 {rid}"}, 404)
                self._done = True
                return None
            return rid

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            p = u.path
            try:
                if p in ("/", "/index.html"):
                    return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
                if p in ("/boundary", "/figures", "/types", "/forms", "/qc", "/labels"):
                    return self._send(200, (STATIC / f"{p[1:]}.html").read_bytes(), "text/html; charset=utf-8")
                if p == "/api/meta":
                    return self._json({"statuses": STATUSES, "fig_types": FIG_TYPES})
                if p == "/api/forms":
                    return self._json({"forms": FORMS, "reports": app.form_listing()})
                m = re.fullmatch(r"/api/regions/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json([{k: g.get(k) for k in ("region_id", "page", "bbox", "kind", "score", "caption")}
                                       for g in app.regions.get(m.group(1), [])])
                m = re.fullmatch(r"/api/qcdetail/(\w+)", p)
                if m and self._rid(m.group(1)):
                    from kbsum.modules.m1_dataset.split.qc import page_breakdown
                    r = app.recs[m.group(1)]
                    return self._json(page_breakdown(app.pdf_root / r["pdf_path"], r))
                if p == "/api/labels":
                    return self._json(app.label_items())
                m = re.fullmatch(r"/api/label/([\w]+)", p)
                if m:
                    return self._json(app.label_detail(m.group(1)))
                if p == "/api/qc":
                    return self._json(app.qc_listing())
                if p == "/api/types":
                    return self._json({"types": TYPES, "reports": app.type_listing()})
                if p == "/api/reports":
                    return self._json(app.listing())
                m = re.fullmatch(r"/api/report/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.report(m.group(1)))
                m = re.fullmatch(r"/api/pagetext/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json({"text": app.page_text(m.group(1), int(q.get("from", 1)), int(q.get("to", 1)))})
                m = re.fullmatch(r"/pdf/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._send(200, (app.pdf_root / app.recs[m.group(1)]["pdf_path"]).read_bytes(), "application/pdf")
                m = re.fullmatch(r"/page/(\w+)/(\d+)\.png", p)
                if m and self._rid(m.group(1)):
                    png, w, h = app.page_png(m.group(1), int(m.group(2)), int(q.get("dpi", 110)))
                    return self._send(200, png, "image/png")
                m = re.fullmatch(r"/api/pageinfo/(\w+)/(\d+)", p)
                if m and self._rid(m.group(1)):
                    pg = app.doc(m.group(1))[int(m.group(2)) - 1]
                    return self._json({"width": pg.rect.width, "height": pg.rect.height})
                if not getattr(self, "_done", False):
                    self._json({"error": "없는 경로"}, 404)
            except Exception as e:                        # 검수 도구라 오류를 화면에 그대로 보여준다
                log.exception("GET %s", p)
                self._json({"error": str(e)}, 500)

        def do_POST(self):
            p = urlparse(self.path).path
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                m = re.fullmatch(r"/api/boundary/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.store.save_boundary(m.group(1), body))
                m = re.fullmatch(r"/api/form/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.store.save_form(m.group(1), body, FORMS))
                m = re.fullmatch(r"/api/label/([\w]+)", p)
                if m:
                    return self._json(app.store.save_label(m.group(1), body))
                m = re.fullmatch(r"/api/qc/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.store.save_qc(m.group(1), body))
                m = re.fullmatch(r"/api/type/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.store.save_type(m.group(1), body, TYPES))
                m = re.fullmatch(r"/api/figures/(\w+)", p)
                if m and self._rid(m.group(1)):
                    return self._json(app.store.save_figures(m.group(1), body))
                if not getattr(self, "_done", False):
                    self._json({"error": "없는 경로"}, 404)
            except Exception as e:
                log.exception("POST %s", p)
                self._json({"error": str(e)}, 500)
    return H


def serve(dataset: Path, pdf_root: Path, annotations: Path, port: int, regions: Optional[Path] = None,
          queue: Optional[Path] = None) -> int:
    app = App(dataset, pdf_root, annotations, regions, queue)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    log.info("검수 서버: http://127.0.0.1:%d  (경계 /boundary, 유형 /types, 그림 /figures)  저장 위치 %s", port, annotations)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def review_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "pdf_root", "annotations"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")
    base = path.parent

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (base / x).resolve()
    return serve(rp(d["dataset"]), rp(d["pdf_root"]), rp(d["annotations"]), int(d.get("port", 8765)),
                 rp(d["regions"]) if d.get("regions") else None, rp(d["queue"]) if d.get("queue") else None)
