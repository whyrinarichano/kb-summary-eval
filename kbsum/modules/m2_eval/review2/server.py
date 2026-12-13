"""범용 검수 서버.  python -m kbsum.modules.m2_eval.review2.server --config module2_evaluation/configs/run_review2.yaml

대기열 파일(tasks/<이름>.json)마다 화면 하나. 답은 answers/<이름>.json 에 항목마다 바로 저장한다.
hidden(모델 판정, 방식 이름)은 화면으로 보내지 않는다.
"""
from __future__ import annotations

import argparse
import json
import re
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse, parse_qs

import yaml

HERE = Path(__file__).parent
LOCK = threading.Lock()


def make_handler(base: Path, cfg: dict):
    root = base / cfg["out"]
    crops = base / cfg["crops"]
    pdf_root = base / cfg["pdf_root"]
    recs = {r["report_id"]: r["pdf_path"] for r in json.loads((base / cfg["dataset"]).read_text(encoding="utf-8"))}
    docs: dict = {}

    def task(name):
        return json.loads((root / "tasks" / f"{name}.json").read_text(encoding="utf-8"))

    def answers(name):
        p = root / "answers" / f"{name}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            u = urlparse(self.path)
            p, q = unquote(u.path), {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if p == "/":
                    return self._send(200, (HERE / "page.html").read_bytes(), "text/html; charset=utf-8")
                if p == "/api/tasks":
                    out = []
                    for f in sorted((root / "tasks").glob("*.json")):
                        t, a = task(f.stem), answers(f.stem)
                        need = [x["key"] for x in t["fields"] if x["type"] == "choice"]
                        done = sum(1 for it in t["items"] if all(a.get(it["id"], {}).get(k) for k in need))
                        out.append({"name": f.stem, "title": t["title"], "n": len(t["items"]), "done": done})
                    return self._json(out)
                m = re.fullmatch(r"/api/task/(\w+)", p)
                if m:
                    t, a = task(m.group(1)), answers(m.group(1))
                    for it in t["items"]:
                        it.pop("hidden", None)
                        it["answer"] = a.get(it["id"], {})
                    return self._json(t)
                m = re.fullmatch(r"/crop/([\w.\-]+\.png)", p)
                if m:
                    return self._send(200, (crops / m.group(1)).read_bytes(), "image/png")
                m = re.fullmatch(r"/page/(\w+)/(\d+)\.png", p)
                if m and m.group(1) in recs:
                    import fitz
                    rid = m.group(1)
                    with LOCK:
                        if rid not in docs:
                            docs[rid] = fitz.open(str(pdf_root / recs[rid]))
                        png = docs[rid][int(m.group(2)) - 1].get_pixmap(dpi=int(q.get("dpi", 120))).tobytes("png")
                    return self._send(200, png, "image/png")
                self._json({"error": "없는 경로"}, 404)
            except Exception as e:
                self._json({"error": f"{type(e).__name__}: {e}"}, 500)

        def do_POST(self):
            m = re.fullmatch(r"/api/answer/(\w+)", urlparse(self.path).path)
            if not m:
                return self._json({"error": "없는 경로"}, 404)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            name = m.group(1)
            ids = {it["id"] for it in task(name)["items"]}
            if body.get("id") not in ids:
                return self._json({"error": "없는 항목"}, 400)
            with LOCK:
                a = answers(name)
                a[body["id"]] = {**body.get("answer", {}), "updated_at": datetime.now().isoformat(timespec="seconds")}
                p = root / "answers" / f"{name}.json"
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_suffix(".tmp")
                tmp.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")
                tmp.replace(p)
            self._json({"ok": True})

    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfgp = Path(a.config).resolve()
    cfg = yaml.safe_load(cfgp.read_text(encoding="utf-8"))
    srv = ThreadingHTTPServer(("127.0.0.1", cfg["port"]), make_handler(cfgp.parent, cfg))
    print(f"검수 화면: http://127.0.0.1:{cfg['port']}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
