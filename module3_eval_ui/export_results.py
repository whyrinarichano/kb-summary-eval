"""실험 결과(집계 수치)를 평가 화면의 결과 쪽 데이터로 내보낸다.

  python module3_eval_ui/export_results.py [--root <저장소 루트>]
  → module3_eval_ui/app/results.js   (module3_eval_ui/app/results.html 에서 읽음)

읽는 파일 (없는 것은 건너뜀):
  module4_loop_engineering/results/salience_agent/agent_loop.json     진단 기반 지시문 개선 루프
  module4_loop_engineering/results/profile_agents*/stats.json         요약 방식 반영 지시문 (기본, 확대)
  module4_loop_engineering/results/gepa_author/<그룹>/stats.json      GEPA 지시문 개선
  module2_evaluation/results/compare/fig_opus_compare.json            도표 해석 조건별 평가
요약문, 지시문 같은 글은 내보내지 않고 수치만 내보낸다.
"""
import argparse, json
from pathlib import Path

LABEL = {"answerability": "평가 질문의 답변 가능성", "faithfulness": "정합성", "coverage": "커버리지", "conciseness": "간결성", "words": "요약 길이 (어절)",
         "js_distance": "위치 분포 거리", "pos_js": "위치 분포 거리", "mass_overlap": "담은 본문 문장 겹침", "style_dist": "형식 거리", "back_diff": "뒤 1/3 비중 차", "sim": "요약 간 유사도"}


def read(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    a = ap.parse_args()
    R = Path(a.root); M4 = R / "module4_loop_engineering/results"
    out = {"sections": []}

    d = read(M4 / "salience_agent/agent_loop.json")
    if d:
        for part, v in d.items():
            rows = [[LABEL.get(k, k), x["v0"], x["best"], x["diff"], x.get("p_w"), x["n"]] for k, x in v.items() if k in LABEL]
            out["sections"].append({"title": f"진단 기반 지시문 개선 루프: {part}", "note": "같은 문서 비교, p는 Wilcoxon 검정",
                                    "head": ["지표", "처음 지시문", "채택 지시문", "차이", "p", "문서 수"], "rows": rows})

    for name, title in (("profile_agents", "요약 방식 반영 지시문 (시험 32건)"), ("profile_agents_large", "요약 방식 반영 지시문: 확대 평가")):
        d = read(M4 / name / "stats.json")
        if d:
            rows = []
            for k, x in d.items():
                parts = k.split("|")
                if len(parts) == 3 and isinstance(x, dict) and "diff" in x:
                    rows.append([parts[0], parts[1], LABEL.get(parts[2], parts[2]), x["diff"], x.get("p"), x.get("n")])
            out["sections"].append({"title": title, "note": "비교 조건 사이의 평균 차 (같은 문서 짝 비교)", "head": ["그룹", "비교", "지표", "평균 차", "p", "문서 수"], "rows": rows})

    g_rows = []
    for gd in sorted((M4 / "gepa_author").glob("*/stats.json")) if (M4 / "gepa_author").exists() else []:
        st = read(gd); G = read(gd.parent / "gepa.json") or {}
        best = str(G.get("best_idx", max(st, key=lambda k: st[k]["val"])))
        b0, bb = st["0"], st[best]
        g_rows.append([gd.parent.name, len(st), b0["closeness"], bb["closeness"], bb["diff"], bb["p"], b0["style_dist"], bb["style_dist"], b0["words"], bb["words"]])
    if g_rows:
        out["sections"].append({"title": "GEPA 지시문 개선 (시험 문서)", "note": "가까움 = 담당자 요약과 질문별 값이 가까운 정도 (0~1). 후보 0 은 처음 지시문",
                                "head": ["그룹", "후보 수", "가까움: 처음", "가까움: 채택", "차이", "p", "형식 거리: 처음", "형식 거리: 채택", "어절: 처음", "어절: 채택"], "rows": g_rows})

    d = read(R / "module2_evaluation/results/compare/fig_opus_compare.json")
    if d:
        keys = [k for k in d["rows"][0] if k != "cond"]
        out["sections"].append({"title": f"도표 해석 조건별 평가 (같은 {d['n']}건, 판정 opus)", "note": "", "head": ["조건"] + keys, "rows": [[r["cond"]] + [r[k] for k in keys] for r in d["rows"]]})

    dst = Path(__file__).resolve().parent / "app/results.js"
    dst.write_text("// export_results.py 가 만든 파일. 집계 수치만 담는다.\nwindow.RESULTS = " + json.dumps(out, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    print(dst, "| 구획", len(out["sections"]), [s["title"] for s in out["sections"]])


if __name__ == "__main__":
    main()
