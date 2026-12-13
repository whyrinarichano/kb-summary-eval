"""정제율 통계: PDF 원문 글자가 정제 과정에서 어디로 갔는지 보고서·유형별로 센다.

  python -m kbsum.modules.m1_dataset.split.clean_stats --rule data_kb_reports/kb_dataset/rule/dataset.json \\
      --dla data_kb_reports/kb_dataset/all/dataset.json --profile data_kb_reports/kb_dataset/all/profile.csv \\
      --pdf-root data_kb_reports/kb_reports --out data_kb_reports/kb_dataset/clean_stats

본문 쪽(본문 첫 쪽~끝 쪽) 기준. 글자 수는 공백을 뺀 수.
- pdf_chars: PDF 글자층 전체
- body_rule / body_dla: 규칙 기반·DLA 기반 정제 후 본문에 남은 글자
- figure_chars: DLA 기반에서 도표(그래프·표·이미지) 안으로 분류해 뺀 글자
- aux_chars: 캡션·주석·머리말 영역으로 분류해 뺀 글자
- margin_lines: 위아래 여백 규칙으로 지운 줄 수
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics as st
from collections import defaultdict
from pathlib import Path


def _c(s: str | None) -> int:
    return len(re.sub(r"\s", "", s or ""))


def run(rule: Path, dla: Path, profile: Path, pdf_root: Path, out: Path, fig: Path | None = None) -> dict:
    import pymupdf
    R = {r["report_id"]: r for r in json.loads(rule.read_text(encoding="utf-8")) if r.get("has_summary")}
    D = {r["report_id"]: r for r in json.loads(dla.read_text(encoding="utf-8")) if r.get("has_summary")}
    P = {r["report_id"]: r for r in csv.DictReader(profile.open(encoding="utf-8-sig"))}
    F = {r["report_id"]: r for r in json.loads(fig.read_text(encoding="utf-8"))} if fig else {}   # 도표 목록(figures_final)은 fig 정제본에 있다
    rows = []
    for rid, d in sorted(D.items()):
        r = R.get(rid)
        if not r:
            continue
        doc = pymupdf.open(pdf_root / d["pdf_path"])
        lo, hi = d.get("body_page_start") or 1, min(d.get("body_page_end") or len(doc), len(doc))
        pdf_chars = sum(_c(doc[i].get_text()) for i in range(lo - 1, hi))
        lc = (d.get("layout_clean") or {}).get("body") or {}
        figs = (F.get(rid) or d).get("figures_final") or []
        rows.append({
            "report_id": rid, "summary_type": P.get(rid, {}).get("summary_type"),
            "creator": "PowerPoint" if "PowerPoint" in (d.get("pdf_creator") or "") else "Word 등",
            "body_pages": hi - lo + 1, "pdf_chars": pdf_chars,
            "body_rule": _c(r["body_text"]), "body_dla": _c(d["body_text"]),
            "figure_chars": lc.get("figure_chars", 0), "aux_chars": lc.get("aux_chars", 0),
            "rescued_lines": lc.get("rescued_lines", 0), "margin_lines": (d.get("n_removed") or {}).get("margin", 0),
            "n_figures": len({f["fig_id"] for f in figs}),
            "n_figures_no_text": len({f["fig_id"] for f in figs if f.get("text_chars", 0) < 10}),
            "glyph_fixed_chars": d.get("glyph_fixed_chars", 0),
            "summary_label_layout": "summary_label_layout" in d.get("quality_flags", []),
            "manual_summary": "manual_summary_text" in d.get("quality_flags", []),
        })
        doc.close()
    for x in rows:
        p = max(1, x["pdf_chars"])
        x["keep_rule"] = round(x["body_rule"] / p, 4)
        x["keep_dla"] = round(x["body_dla"] / p, 4)
        x["figure_share"] = round(x["figure_chars"] / p, 4)
        x["aux_share"] = round(x["aux_chars"] / p, 4)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "per_report.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def agg(rs: list[dict]) -> dict:
        s = lambda k: sum(x[k] for x in rs)
        p = max(1, s("pdf_chars"))
        return {"n": len(rs), "pdf_chars": s("pdf_chars"), "keep_rule": round(s("body_rule") / p, 4),
                "keep_dla": round(s("body_dla") / p, 4), "figure_share": round(s("figure_chars") / p, 4),
                "aux_share": round(s("aux_chars") / p, 4), "median_keep_dla": round(st.median(x["keep_dla"] for x in rs), 4),
                "n_figures": s("n_figures"), "n_figures_no_text": s("n_figures_no_text"),
                "figures_per_report": round(s("n_figures") / len(rs), 1), "rescued_lines": s("rescued_lines"),
                "glyph_fixed_reports": sum(1 for x in rs if x["glyph_fixed_chars"]), "glyph_fixed_chars": s("glyph_fixed_chars"),
                "label_layout_reports": sum(1 for x in rs if x["summary_label_layout"]),
                "manual_summary_reports": sum(1 for x in rs if x["manual_summary"])}
    groups: dict[str, list] = defaultdict(list)
    for x in rows:
        groups["전체"].append(x)
    for t in ("periodic_brief", "issue_digest", "issue_insight"):
        groups[f"유형:{t}"] = [x for x in rows if x["summary_type"] == t]
    for c in ("Word 등", "PowerPoint"):
        groups[f"형태:{c}"] = [x for x in rows if x["creator"] == c]
    res = {k: agg(v) for k, v in groups.items()}
    (out / "clean_stats.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    name = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}
    lines = ["# 정제율 통계 (요약 있는 보고서, 본문 쪽 기준)", "",
             "| 구분 | 건수 | PDF 글자 | 본문 유지(규칙) | 본문 유지(DLA) | 도표로 분리 | 캡션·주석·머리말 | 도표 수(건당) | 글자층 없는 도표 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        lab = name.get(k.split(":")[-1], k.split(":")[-1])
        lines.append(f"| {lab} | {v['n']} | {v['pdf_chars']:,} | {v['keep_rule']:.1%} | {v['keep_dla']:.1%} | {v['figure_share']:.1%} | "
                     f"{v['aux_share']:.1%} | {v['n_figures']:,} ({v['figures_per_report']}) | {v['n_figures_no_text']:,} |")
    a = res["전체"]
    lines += ["", f"- 글자 깨짐 자동 교정: {a['glyph_fixed_reports']}건 {a['glyph_fixed_chars']:,}자",
              f"- 요약 소제목 상자 재조립: {a['label_layout_reports']}건, 사람 요약 정정본: {a['manual_summary_reports']}건",
              f"- 규칙이 차트 조각으로 버리던 줄 중 DLA가 본문으로 살린 줄: {a['rescued_lines']:,}줄",
              "- 본문 유지율 = 정제 후 본문 글자 / PDF 글자층 글자 (공백 제외). 나머지는 도표 안 글자, 캡션·출처·주석, 머리말·쪽 번호"]
    (out / "clean_stats.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("rule", "dla", "profile", "pdf_root", "out"):
        ap.add_argument("--" + k.replace("_", "-"), type=Path, required=True)
    ap.add_argument("--fig", type=Path)
    a = ap.parse_args()
    run(a.rule, a.dla, a.profile, a.pdf_root, a.out, a.fig)
    print((a.out / "clean_stats.md").read_text(encoding="utf-8"))
