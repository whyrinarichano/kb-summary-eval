"""DLA 레이아웃만으로 요약/본문 경계를 찾을 수 있는가 — 쪽 역할 분류 실험.

  python -m kbsum.modules.m1_dataset.split.dla_boundary --layout data_kb_reports/kb_dataset/figures/layout_allpages_yolo.json \\
      --boundary data_kb_reports/kb_dataset/annotations/boundary.json --out data_kb_reports/kb_dataset/clean_stats/dla_boundary.md

쪽마다 DLA 상자로 특징을 만들고(종류별 개수·면적, 제목 위치, 텍스트 상자 폭, 쪽 위치), 쪽 역할(앞쪽·요약·본문·뒤쪽)을
보고서 단위 5겹 교차검증으로 분류한 뒤, 예측 쪽 순서에서 요약 유무·요약 시작/끝·본문 시작을 뽑아 사람 경계와 비교한다.
두 조건: (L) 레이아웃 특징만, (L+T) 레이아웃 + 제목 상자 글자의 키워드(요약·목차 등). 비교 기준은 규칙 v0.3(boundary.json 의 auto_*).
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np

KINDS = ["텍스트", "제목", "그림", "표", "그림 캡션", "표 캡션", "표 주석", "머리말·꼬리말"]
KW = {"summary": r"요\s*약|summary|executive|핵심\s*내용|주요\s*내용", "toc": r"목\s*차|contents|차\s*례",
      "ref": r"참고\s*문헌|reference|부\s*록|appendix", "kb": r"kb|경영연구소"}


def page_feats(regs: list[dict], p: int, n: int, text: bool) -> list[float]:
    W, H = 595.0, 842.0
    f = [p / n, float(p == 1), float(p == n), float(p <= 3)]
    cnt = Counter(r["kind"] for r in regs)
    area = Counter()
    for r in regs:
        x0, y0, x1, y1 = r["bbox"]
        area[r["kind"]] += max(0, x1 - x0) * max(0, y1 - y0) / (W * H)
    f += [cnt[k] for k in KINDS] + [area[k] for k in KINDS]
    tx = [r for r in regs if r["kind"] == "텍스트"]
    ti = [r for r in regs if r["kind"] == "제목"]
    f += [np.mean([(r["bbox"][2] - r["bbox"][0]) / W for r in tx]) if tx else 0,
          min([r["bbox"][1] / H for r in ti], default=1.0), len(regs),
          sum(len(r.get("text") or "") for r in tx) / 1000, np.mean([len(r.get("numbers") or []) for r in tx]) if tx else 0]
    if text:
        tt = " ".join((r.get("text") or "")[:80] for r in ti + [r for r in regs if r["kind"] == "그림" and r["bbox"][1] < 200]).lower()
        f += [float(bool(re.search(v, tt))) for v in KW.values()]
    return f


def role(b: dict, p: int) -> int:
    if b["has_summary"] and b["summary_start"] <= p <= b["summary_end"]:
        return 1
    if b["body_start"] <= p <= b["body_end"]:
        return 2
    return 0 if p < b["body_start"] else 3


def decode(pred: list[int]) -> dict:
    """쪽 예측 순서 → 경계. 요약 = 첫 본문 쪽 앞에 있는 요약 예측 쪽의 연속 구간."""
    body = [i + 1 for i, r in enumerate(pred) if r == 2]
    bs = body[0] if body else 1
    summ = [i + 1 for i, r in enumerate(pred[: bs - 1]) if r == 1]
    if not summ:
        return {"has_summary": False, "summary_start": None, "summary_end": None, "body_start": bs}
    return {"has_summary": True, "summary_start": summ[0], "summary_end": summ[-1], "body_start": bs}


def run(layout: Path, boundary: Path, out: Path, seed: int = 0) -> str:
    from sklearn.ensemble import GradientBoostingClassifier
    L = json.loads(layout.read_text(encoding="utf-8"))
    B = json.loads(boundary.read_text(encoding="utf-8"))
    ids = sorted(k for k in L if k in B)
    npages = {k: max([r["page"] for r in L[k]] + [B[k]["body_end"]]) for k in ids}
    rng = random.Random(seed)
    sh = ids[:]
    rng.shuffle(sh)
    fold = {k: i % 5 for i, k in enumerate(sh)}
    lines = ["# DLA 레이아웃으로 요약/본문 경계 찾기 (418건, 보고서 단위 5겹 교차검증)", "",
             "| 방법 | 요약 유무 | 요약 시작 쪽 | 요약 끝 쪽 | 본문 시작 쪽 | 경계 전부 정확 | 쪽 역할 정확도 |", "|---|---|---|---|---|---|---|"]

    def score(dec: dict[str, dict], page_acc: str) -> str:
        has = sum(dec[k]["has_summary"] == B[k]["has_summary"] for k in ids)
        S = [k for k in ids if B[k]["has_summary"]]
        ss = sum(dec[k]["summary_start"] == B[k]["summary_start"] for k in S)
        se = sum(dec[k]["summary_end"] == B[k]["summary_end"] for k in S)
        bs = sum(dec[k]["body_start"] == B[k]["body_start"] for k in ids)
        allok = sum(all(dec[k][x] == B[k][x] for x in ("has_summary", "summary_start", "summary_end", "body_start")) for k in ids)
        return (f"{has}/{len(ids)} ({has/len(ids):.1%}) | {ss}/{len(S)} ({ss/len(S):.1%}) | {se}/{len(S)} ({se/len(S):.1%}) | "
                f"{bs}/{len(ids)} ({bs/len(ids):.1%}) | {allok}/{len(ids)} ({allok/len(ids):.1%}) | {page_acc}")

    rule = {k: {"has_summary": B[k]["auto_summary_start"] is not None, "summary_start": B[k]["auto_summary_start"],
                "summary_end": B[k]["auto_summary_end"], "body_start": B[k]["auto_body_start"]} for k in ids}
    lines.append("| 규칙 v0.3 (글자 크기·키워드·목차) | " + score(rule, "-") + " |")
    res = {}
    for name, text in (("DLA 레이아웃만 (L)", False), ("DLA 레이아웃 + 제목 글자 키워드 (L+T)", True)):
        X, y, g, pg = [], [], [], []
        for k in ids:
            n = npages[k]
            by = {}
            for r in L[k]:
                by.setdefault(r["page"], []).append(r)
            for p in range(1, n + 1):
                X.append(page_feats(by.get(p, []), p, n, text))
                y.append(role(B[k], p))
                g.append(k)
                pg.append(p)
        X, y = np.array(X), np.array(y)
        pred = np.zeros_like(y)
        for f in range(5):
            tr = np.array([fold[k] != f for k in g])
            m = GradientBoostingClassifier(random_state=seed).fit(X[tr], y[tr])
            pred[~tr] = m.predict(X[~tr])
        acc = (pred == y).mean()
        dec = {}
        for k in ids:
            idx = [i for i, kk in enumerate(g) if kk == k]
            dec[k] = decode([int(pred[i]) for i in idx])
        res[name] = dec
        lines.append(f"| {name} | " + score(dec, f"{acc:.1%}") + " |")
    # 규칙과 DLA(L+T)가 함께 맞힌·틀린 경우 (결합 가능성)
    d = res["DLA 레이아웃 + 제목 글자 키워드 (L+T)"]
    key = ("has_summary", "summary_start", "summary_end", "body_start")
    ok_r = {k for k in ids if all(rule[k][x] == B[k][x] for x in key)}
    ok_d = {k for k in ids if all(d[k][x] == B[k][x] for x in key)}
    lines += ["", f"- 규칙만 맞힘 {len(ok_r - ok_d)}건, DLA(L+T)만 맞힘 {len(ok_d - ok_r)}건 {sorted(ok_d - ok_r)}, 둘 다 틀림 {len(set(ids) - ok_r - ok_d)}건 {sorted(set(ids) - ok_r - ok_d)}",
              "- 정답: 사람이 확정한 경계(boundary.json). 사람은 규칙 v0.3 결과를 보고 고쳤으므로 규칙 쪽에 유리한 정답이다(앵커링).",
              "- 쪽 역할: 앞쪽(표지·목차) / 요약 / 본문 / 뒤쪽(참고문헌 등). 분류기는 GradientBoosting, 특징은 쪽마다 DLA 상자 종류별 개수·면적 등 25개(+키워드 4개)."]
    md = "\n".join(lines) + "\n"
    out.write_text(md, encoding="utf-8")
    return md


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", type=Path, required=True)
    ap.add_argument("--boundary", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    print(run(a.layout, a.boundary, a.out))
