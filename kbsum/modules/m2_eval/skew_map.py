"""요약 쏠림 지도: 본문 전체를 문장 단위로 임베딩해 지도(위치 × 주제)를 만들고, 요약이 그 지도의 어디에 놓이는지 잰다. LLM 을 쓰지 않는다.

  python -m kbsum.modules.m2_eval.skew_map --dataset data_kb_reports/kb_dataset/all/dataset.json --profile data_kb_reports/kb_dataset/all/profile.csv \\
      --forms data_kb_reports/kb_dataset/annotations/forms.json --out module2_evaluation/results/skew_map [--encoder nlpai-lab/KURE-v1] [--device mps]

보고서마다
  1. 본문을 문장으로 나누고 위치(0=처음, 1=끝)를 붙인다. 요약은 항목(요약 단위)으로 나눈다.
  2. 한국어 문장 임베딩(기본 KURE-v1)으로 본문 문장과 요약 항목을 같은 공간에 놓는다.
  3. 요약 항목마다 가장 가까운 본문 문장 top-m 에 질량을 나눠 준다(코사인 유사도 가중) → 요약이 본문 어디를 가리키는지.
  4. 본문 문장을 kNN 그래프 Louvain 으로 주제 영역으로 묶는다 → 요약이 건드린 주제 영역.
지표
  pos_hist[10]      요약 질량의 본문 위치 10분위 분포 (본문 기준선은 글자 수 분포)
  mean_pos          요약 질량의 평균 위치 − 본문 평균 위치 (음수 = 앞쪽 쏠림)
  front / mid / back  본문 앞·가운데·뒤 1/3 에 놓인 요약 질량 − 본문 글자 비율 (양수 = 그 구간을 과대 대표)
  pos_js            위치 분포의 JS 거리(요약 vs 본문 글자), 0 = 본문과 같은 분포
  emb_cov@τ         요약 항목 하나와 코사인 유사도 τ 이상인 본문 문장의 글자 비율 (판정 없는 커버리지)
  topic_cov         본문 주제 영역 중 요약 질량이 닿은 영역의 글자 가중 비율
  topic_js          주제 영역 분포의 JS 거리(요약 vs 본문)
  top1_share        요약 질량이 가장 많이 몰린 주제 영역 하나의 몫 − 그 영역의 본문 글자 몫
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np

from kbsum.modules.m2_eval.metrics import summary_units
from kbsum.modules.m2_eval.topic import neighbors as nb

NAME = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}


def body_sentences(body: str) -> list[tuple[str, float, int]]:
    """[(문장, 위치 0~1, 글자 수)]. 도표 메타데이터 줄과 20자 미만 조각은 뺀다."""
    out, off = [], 0
    total = max(1, len(body))
    for para in body.split("\n"):
        start = off
        off += len(para) + 1
        if para.startswith("[도표 "):
            continue
        pos = start
        for s in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*", para):
            s2 = s.strip()
            if len(s2) >= 20:
                out.append((s2, (pos + len(s) / 2) / total, len(s2)))
            pos += len(s) + 1
    return out


def _js(p: np.ndarray, q: np.ndarray) -> float:
    p, q = p / p.sum(), q / q.sum()
    m = (p + q) / 2
    kl = lambda a: float(sum(x * math.log2(x / y) for x, y in zip(a, m) if x > 0))
    return math.sqrt(max(0.0, (kl(p) + kl(q)) / 2))


def embed(texts: list[str], model, cache: Path, key: str) -> np.ndarray:
    p = cache / f"{key}_{hashlib.sha1(chr(10).join(texts).encode()).hexdigest()[:12]}.npy"
    if p.exists():
        return np.load(p)
    Z = model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)
    np.save(p, Z)
    return Z


def one_report(r: dict, model, cache: Path, m: int, taus: list[float], k: int) -> dict | None:
    sents = body_sentences(r["body_text"])
    units = [u for u in summary_units(r["summary_text"]) if len(u) >= 10]
    if len(sents) < 12 or len(units) < 2:
        return None
    Zb = embed([s[0] for s in sents], model, cache, f"{r['report_id']}_b")
    Zs = embed(units, model, cache, f"{r['report_id']}_s")
    pos = np.array([s[1] for s in sents])
    w_body = np.array([s[2] for s in sents], dtype=float)
    w_body /= w_body.sum()
    S = Zs @ Zb.T                                            # (요약 항목, 본문 문장) 코사인
    mass = np.zeros(len(sents))
    mm = min(m, len(sents))
    for i in range(len(units)):
        top = np.argpartition(-S[i], mm - 1)[:mm]
        w = np.clip(S[i, top], 1e-6, None)
        mass[top] += w / w.sum() / len(units)
    bins = np.minimum((pos * 10).astype(int), 9)
    hs = np.bincount(bins, weights=mass, minlength=10)
    hb = np.bincount(bins, weights=w_body, minlength=10)
    third = np.minimum((pos * 3).astype(int), 2)
    ts, tb = np.bincount(third, weights=mass, minlength=3), np.bincount(third, weights=w_body, minlength=3)
    kk = min(k, len(sents) - 1)
    lab = nb.communities(nb.topk(nb.cosine_distance(Zb), kk))
    cs = np.bincount(lab, weights=mass)
    cb = np.bincount(lab, weights=w_body)
    best = S.max(axis=0)
    top = int(np.argmax(cs))
    out = {"report_id": r["report_id"], "n_body_sents": len(sents), "n_units": len(units), "n_topics": int(lab.max() + 1),
           "pos_hist": [round(float(x), 4) for x in hs], "body_hist": [round(float(x), 4) for x in hb],
           "mean_pos": round(float((mass * pos).sum() - (w_body * pos).sum()), 4),
           "front": round(float(ts[0] - tb[0]), 4), "mid": round(float(ts[1] - tb[1]), 4), "back": round(float(ts[2] - tb[2]), 4),
           "pos_js": round(_js(hs + 1e-9, hb + 1e-9), 4),
           "topic_cov": round(float(cb[cs > 0.5 / len(units)].sum()), 4), "topic_js": round(_js(cs + 1e-9, cb + 1e-9), 4),
           "top1_share": round(float(cs[top] - cb[top]), 4)}
    for t in taus:
        out[f"emb_cov@{t}"] = round(float(w_body[best >= t].sum()), 4)
    out["_plot"] = (Zb, Zs, pos, lab, mass)
    return out


def run(dataset: Path, profile: Path, forms: Path, out: Path, encoder: str, device: str, m: int = 3, k: int = 10,
        taus: tuple = (0.6, 0.7), plot_ids: tuple = ()) -> str:
    from sentence_transformers import SentenceTransformer
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "emb"
    cache.mkdir(exist_ok=True)
    recs = [r for r in json.loads(dataset.read_text(encoding="utf-8")) if r.get("has_summary")]
    P = {r["report_id"]: r for r in csv.DictReader(profile.open(encoding="utf-8-sig"))}
    F = json.loads(forms.read_text(encoding="utf-8")) if forms.exists() else {}
    model = SentenceTransformer(encoder, device=device)
    model.max_seq_length = 256
    rows, plots = [], {}
    for i, r in enumerate(recs):
        d = one_report(r, model, cache, m, list(taus), k)
        if not d:
            continue
        p = P.get(r["report_id"], {})
        f = F.get(r["report_id"])
        d.update({"summary_type": p.get("summary_type"), "category": p.get("category"), "year": p.get("year"), "series": p.get("series"),
                  "form": f if isinstance(f, str) else (f or {}).get("form")})
        if r["report_id"] in plot_ids:
            plots[r["report_id"]] = (d["_plot"], r["title"])
        d.pop("_plot")
        rows.append(d)
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(recs)}", flush=True)
    (out / "per_report.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    M = ["mean_pos", "front", "mid", "back", "pos_js", "topic_cov", "topic_js", "top1_share"] + [f"emb_cov@{t}" for t in taus]

    def table(title: str, key, order=None) -> list[str]:
        G = defaultdict(list)
        for x in rows:
            G[key(x)].append(x)
        L = [f"## {title}", "", "| 구분 | 건수 | 평균 위치 차 | 앞 1/3 | 가운데 | 뒤 1/3 | 위치 JS | 주제 영역 커버 | 주제 JS | 최다 영역 과대 | " +
             " | ".join(f"임베딩 커버 τ={t}" for t in taus) + " |", "|" + "---|" * (10 + len(taus))]
        keys = order or sorted(G, key=lambda g: (-len(G[g]), str(g)))
        for g in keys:
            v = G.get(g, [])
            if len(v) < 5:
                if v:
                    L.append(f"| {g} | {len(v)} | (5건 미만) |" + " |" * (8 + len(taus)))
                continue
            L.append(f"| {NAME.get(g, g)} | {len(v)} | " + " | ".join(f"{st.mean(x[mm] for x in v):+.3f}" if mm in ("mean_pos", "front", "mid", "back", "top1_share")
                                                                   else f"{st.mean(x[mm] for x in v):.3f}" for mm in M) + " |")
        return L + [""]

    def ybin(x):
        y = int(x["year"] or 0)
        return "2015~2018" if y <= 2018 else "2019~2021" if y <= 2021 else "2022~2023" if y <= 2023 else "2024~2026"
    L = [f"# 요약 쏠림 지도 (요약 있는 보고서 {len(rows)}건, 인코더 {encoder}, LLM 미사용)", "",
         "본문 전체 문장과 요약 항목을 같은 임베딩 공간에 놓고, 요약 항목마다 가장 가까운 본문 문장 3개에 질량을 나눠 준 결과.",
         "앞·가운데·뒤 값은 '요약 질량 비율 − 본문 글자 비율'. 양수면 그 구간을 본문 분량보다 많이 요약한 것.", ""]
    L += table("전체", lambda x: "전체")
    L += table("요약 유형", lambda x: x["summary_type"], ["periodic_brief", "issue_digest", "issue_insight"])
    L += table("형태", lambda x: x["form"])
    L += table("주제", lambda x: x["category"])
    L += table("연도", ybin, ["2015~2018", "2019~2021", "2022~2023", "2024~2026"])
    L += table("유형 × 연도", lambda x: f"{NAME.get(x['summary_type'], x['summary_type'])} / {ybin(x)}")
    hs = np.mean([x["pos_hist"] for x in rows], axis=0)
    hb = np.mean([x["body_hist"] for x in rows], axis=0)
    L += ["## 본문 위치 10분위별 요약 질량 (전체 평균)", "", "| 분위 | " + " | ".join(str(i + 1) for i in range(10)) + " |", "|" + "---|" * 11,
          "| 요약 | " + " | ".join(f"{x:.3f}" for x in hs) + " |", "| 본문 글자 | " + " | ".join(f"{x:.3f}" for x in hb) + " |", ""]
    md = "\n".join(L)
    (out / "skew_map.md").write_text(md, encoding="utf-8")
    _plots(out, rows, plots)
    return md


def _plots(out: Path, rows: list[dict], plots: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = np.arange(1, 11)
    for t, c in (("periodic_brief", "#2a78d6"), ("issue_digest", "#e0892b"), ("issue_insight", "#3a9a5c")):
        v = [r for r in rows if r["summary_type"] == t]
        if v:
            d = np.mean([np.array(r["pos_hist"]) - np.array(r["body_hist"]) for r in v], axis=0)
            ax.plot(x, d, marker="o", color=c, label=f"{NAME[t]} ({len(v)}건)")
    ax.axhline(0, color="#888", lw=0.8)
    ax.set_xlabel("본문 위치 10분위 (1 = 처음, 10 = 끝)")
    ax.set_ylabel("요약 질량 - 본문 글자 비율")
    ax.set_title("요약이 본문의 어느 위치를 더 많이 담는가", fontsize=11)
    ax.set_xticks(x)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "position_skew_by_type.png", dpi=140)
    plt.close(fig)
    if plots:
        import umap
        for rid, ((Zb, Zs, pos, lab, mass), title) in plots.items():
            Y = umap.UMAP(n_neighbors=min(10, len(Zb) - 1), metric="cosine", random_state=0).fit_transform(np.vstack([Zb, Zs]))
            fig, ax = plt.subplots(figsize=(6.4, 5))
            sc = ax.scatter(Y[: len(Zb), 0], Y[: len(Zb), 1], c=pos, cmap="viridis", s=18 + 900 * mass, alpha=0.75, linewidths=0)
            ax.scatter(Y[len(Zb):, 0], Y[len(Zb):, 1], marker="*", s=150, c="#d62728", edgecolors="white", linewidths=0.6, label="요약 항목")
            fig.colorbar(sc, ax=ax, label="본문 위치 (0 = 처음, 1 = 끝)")
            ax.set_title(f"{rid} {title[:28]}\n점 = 본문 문장(클수록 요약이 가리킴), 별 = 요약 항목", fontsize=9)
            ax.set_xticks([]); ax.set_yticks([])
            ax.legend(frameon=False, fontsize=8, loc="best")
            fig.tight_layout()
            fig.savefig(out / f"map_{rid}.png", dpi=140)
            plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--profile", type=Path, required=True)
    ap.add_argument("--forms", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--encoder", default="nlpai-lab/KURE-v1")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--plot-ids", default="")
    a = ap.parse_args()
    print(run(a.dataset, a.profile, a.forms, a.out, a.encoder, a.device, plot_ids=tuple(x for x in a.plot_ids.split(",") if x)))
