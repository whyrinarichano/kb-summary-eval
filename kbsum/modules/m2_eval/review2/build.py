"""검수 대기열 만들기.  python -m kbsum.modules.m2_eval.review2.build --config module2_evaluation/configs/run_review2.yaml

대기열 5개(03중간보고/02_검수_목록.md 의 번호):
  q_rating         8번  질문 중요도 평정 (유형별 질문, 1~5점)
  fact_importance  7번  Claude 가 '상'으로 매긴 핵심 사실이 정말 핵심인가
  figure_reading   신규 Claude 의 그래프 해석(메시지, 수치)이 이미지와 맞는가
  glyph_fix        2번  깨진 글자 자동 교정이 원본과 같은가
  clean_blind      4번  정제 방식 두 가지(이름 가림)가 쪽의 본문을 제대로 남겼는가
모델 판정과 방식 이름은 화면에 보이지 않게 따로(hidden) 저장한다.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

import yaml

NAME = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}
norm = lambda t: re.sub(r"[^0-9A-Za-z가-힣]", "", t)


def q_rating(cfg, base):
    qs = json.loads((base / cfg["questions"]).read_text(encoding="utf-8"))
    rng = random.Random(cfg["seed"])
    items = []
    for t, rows in qs.items():
        rows = rows[:]
        rng.shuffle(rows)                                  # 모델 중요도 순서가 드러나지 않게 섞는다
        for r in rows:
            items.append({"id": f"{t}_{r['id']}", "group": NAME[t], "title": r["question"],
                          "blocks": [{"type": "text", "label": "질문", "text": r["question"]},
                                     {"type": "text", "label": "답 예시 (모델이 쓴 요약에서 나온 것)", "text": r.get("example_answer", "")}],
                          "hidden": {"type": t, "qid": r["id"]}})
    return {"title": "질문 중요도 평정 (검수 8번)",
            "guide": f"이 유형의 보고서를 요약할 때 이 질문의 답이 요약에 꼭 들어가야 하는 정도를 1~5로 매깁니다. "
                     "1 요약에서 빼도 된다, 3 길이가 허락하면 넣는다, 5 가장 먼저 답해야 한다. 같은 유형 안에서 서로 비교해 매기면 됩니다.",
            "fields": [{"key": "score", "label": "중요도", "type": "choice", "options": ["1", "2", "3", "4", "5"]},
                       {"key": "reason", "label": "근거 한 문장", "type": "text"}],
            "items": items}


def fact_importance(cfg, base):
    rng = random.Random(cfg["seed"])
    pool = {t: {"back": [], "rest": []} for t in NAME}
    for line in (base / cfg["eval_results"]).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        t = r.get("summary_type")
        if t not in pool:
            continue
        pos = {s["sid"]: s for s in r["sections"]}
        n = len(r["sections"])
        cov = {c["id"]: c["covered"] for c in r["cover"]}
        for k in r["keyfacts"]:
            if k["importance"] != "상":
                continue
            idx = [s["sid"] for s in r["sections"]].index(k["section"]) if k["section"] in pos else 0
            back = n >= 2 and idx >= (2 * n) / 3
            pool[t]["back" if back else "rest"].append((r, k, back, cov.get(k["id"])))
    items = []
    for t, d in pool.items():
        n_back = cfg["facts_per_type"] // 2
        pick = rng.sample(d["back"], min(n_back, len(d["back"]))) + rng.sample(d["rest"], cfg["facts_per_type"] - min(n_back, len(d["back"])))
        rng.shuffle(pick)
        for r, k, back, covered in pick:
            others = "\n".join(f"- {x['text']}" for x in r["keyfacts"] if x["id"] != k["id"])
            items.append({"id": f"{r['report_id']}_{k['id']}", "group": NAME[t], "title": f"{r['title']} ({r['pub_date'][:7]})",
                          "blocks": [{"type": "text", "label": "판정할 사실", "text": k["text"]},
                                     {"type": "text", "label": "본문에서의 절", "text": pos.get(k["section"], {}).get("title", "")},
                                     {"type": "text", "label": "같은 보고서에서 뽑힌 다른 핵심 사실 (참고)", "text": others}],
                          "hidden": {"type": t, "report_id": r["report_id"], "kid": k["id"], "kind": k["type"], "back_third": back, "covered_by_summary": covered}})
    return {"title": "핵심 사실 중요도 표본 (검수 7번)",
            "guide": "이 보고서를 읽지 않은 사람에게 요약으로 전달할 때, 이 사실이 꼭 들어가야 하는 핵심인지 판정합니다. 모델은 모두 '상'으로 매긴 사실입니다.",
            "fields": [{"key": "core", "label": "핵심인가", "type": "choice", "options": ["핵심", "보통", "핵심 아님", "판단 불가"]},
                       {"key": "memo", "label": "메모", "type": "text"}],
            "items": items}


def figure_reading(cfg, base):
    rng = random.Random(cfg["seed"])
    desc = json.loads((base / cfg["described"]).read_text(encoding="utf-8"))
    crops = {re.sub(r"_[0-9a-f]{10}\.png$", "", p.name): p.name for p in (base / cfg["crops"]).glob("*.png")}
    by_doc: dict[str, list] = {}
    for key, d in desc.items():
        if d.get("kind") == "그래프" and key in crops:
            by_doc.setdefault(key.split("_")[0], []).append(key)
    keys = []
    for rid in sorted(by_doc):
        keys += rng.sample(sorted(by_doc[rid]), min(cfg["figures_per_doc"], len(by_doc[rid])))
    rng.shuffle(keys)
    items = []
    for key in keys[: cfg["n_figures"]]:
        d = desc[key]
        rid, pg = key.split("_")[0], int(re.search(r"_p(\d+)_", key).group(1))
        rows = "\n".join(f"{i + 1}. {x.get('label', '')} | {x.get('value', '')} {x.get('unit', '')} | {x.get('period', '')}" for i, x in enumerate(d.get("data", [])))
        items.append({"id": key, "group": rid, "title": f"{rid} {pg}쪽 · {d.get('chart_type', '')}",
                      "blocks": [{"type": "image", "label": "잘라낸 도표 (모델이 본 것)", "src": f"/crop/{crops[key]}"},
                                 {"type": "text", "label": "모델이 쓴 제목", "text": d.get("title", "") or "(없음)"},
                                 {"type": "text", "label": "모델이 쓴 핵심 메시지", "text": d.get("summary", "")},
                                 {"type": "text", "label": "모델이 읽은 수치 (대상 | 값 단위 | 시점). '약'은 눈금으로 추정한 값", "text": rows or "(없음)"},
                                 {"type": "text", "label": "모델이 읽은 범례·축 글자", "text": d.get("text", "")},
                                 {"type": "page", "label": "원본 쪽 (필요할 때 펼쳐 보기)", "rid": rid, "page": pg}],
                      "hidden": {"report_id": rid, "page": pg, "n_values": len(d.get("data", [])),
                                 "n_approx": sum(1 for x in d.get("data", []) if "약" in str(x.get("value", "")))}})
    return {"title": "그래프 해석 검수 (신규)",
            "guide": "모델(Claude Sonnet)이 잘라낸 그래프 이미지만 보고 쓴 내용이 이미지와 맞는지 봅니다. 메시지는 추세와 방향이 맞는지, 수치는 값과 시점이 맞는지 봅니다. '약' 수치는 눈금 한 칸 안이면 허용으로 봅니다.",
            "fields": [{"key": "message", "label": "핵심 메시지", "type": "choice", "options": ["맞음", "일부 틀림", "틀림"]},
                       {"key": "exact", "label": "명시 수치", "type": "choice", "options": ["전부 맞음", "일부 틀림", "대부분 틀림", "해당 없음"]},
                       {"key": "approx", "label": "'약' 수치", "type": "choice", "options": ["허용 범위", "일부 벗어남", "대부분 벗어남", "해당 없음"]},
                       {"key": "kind", "label": "실제 종류", "type": "choice", "options": ["그래프", "표", "사진·도식"]},
                       {"key": "wrong", "label": "틀린 수치 번호나 내용", "type": "text"}],
            "items": items}


def glyph_fix(cfg, base):
    """깨진 낱말 → 교정한 낱말 목록을 보고서마다 보여 준다. 낱말은 원본 PDF 글자층에서 다시 뽑는다."""
    import fitz
    from collections import Counter
    from kbsum.modules.m1_dataset.split import glyph as G
    recs = {r["report_id"]: r for r in json.loads((base / cfg["dataset"]).read_text(encoding="utf-8"))}
    st = json.loads((base / cfg["dataset"]).with_name("stats.json").read_text(encoding="utf-8"))["glyph_fix"]
    jm = {G.JONG.index(a): G.JONG.index(b) for a, b in st["jong_map"].items()}
    items = []
    for rid, r in recs.items():
        if "glyph_fixed" not in (r.get("quality_flags") or []) or not r.get("has_summary"):
            continue
        doc = fitz.open(str(base / cfg["pdf_root"] / r["pdf_path"]))
        fixed_all = re.sub(r"\s", "", (r["summary_text"] or "") + r["body_text"])
        pairs, where, ctx = Counter(), {}, {"기타": [], "ㄲ": []}
        fixw = lambda w: "".join(G._with_jong(c, jm.get(G._jong(c), G._jong(c))) if G.is_bad(c) else c for c in w)
        for pg in range(r["summary_page_start"], r["body_page_end"] + 1):
            for ln in doc[pg - 1].get_text().split("\n"):           # 문맥: 깨진 글자가 있는 줄을 원문과 교정본으로 나란히
                if not any(map(G.is_bad, ln)) or len(ln.strip()) < 8:
                    continue
                other = any(G.is_bad(c) and G.JONG[G._jong(c)] != "ㄲ" for c in ln)
                mark = lambda f: re.sub(r"[가-힣A-Za-z0-9]+", lambda m: ("【" + f(m.group()) + "】") if any(map(G.is_bad, m.group())) else m.group(), ln.strip())
                ctx["기타" if other else "ㄲ"].append(f"[{pg}쪽{' · 요약' if pg <= r['summary_page_end'] else ''}]\n  원문  {mark(lambda w: w)}\n  교정  {mark(fixw)}")
            for w in re.findall(r"[가-힣A-Za-z0-9]+", doc[pg - 1].get_text()):
                if not any(map(G.is_bad, w)):
                    continue
                f = "".join(G._with_jong(c, jm.get(G._jong(c), G._jong(c))) if G.is_bad(c) else c for c in w)
                kind = "기타 받침" if any(G.is_bad(c) and G.JONG[G._jong(c)] != "ㄲ" for c in w) else "ㄲ→ㄴ"
                if any(map(G.is_bad, f)) or f not in fixed_all:
                    kind = "문맥으로 고른 글자"                     # 대응표 결과가 일반 한글이 아니어서 앞뒤 글자로 고른 경우
                pairs[(kind, w, f)] += 1
                where.setdefault((kind, w, f), pg)
        def lines(kind, limit):
            ps = sorted((x for x in pairs.items() if x[0][0] == kind), key=lambda x: -x[1])
            return "\n".join(f"{w} → {f}   ({n}회, 처음 {where[(k, w, f)]}쪽)" for (k, w, f), n in ps[:limit]) or "(없음)", len(ps), sum(n for _, n in ps)
        a, na, ca = lines("기타 받침", 200)
        c, nc, cc = lines("문맥으로 고른 글자", 200)
        b, nb, cb = lines("ㄲ→ㄴ", 60)
        pick = ctx["ㄲ"][:: max(1, len(ctx["ㄲ"]) // 25)][:25]
        blocks = [{"type": "page", "label": f"원본 요약 쪽 {r['summary_page_start']}", "rid": rid, "page": r["summary_page_start"], "open": True},
                  {"type": "text", "label": f"문맥 A. ㄲ 이외 받침이 들어 있는 줄 전부 ({len(ctx['기타'])}줄). 【 】가 바뀐 낱말. 여기를 먼저 봅니다", "text": "\n\n".join(ctx["기타"]) or "(없음)"},
                  {"type": "text", "label": f"문맥 B. ㄲ→ㄴ 만 있는 줄에서 고르게 뽑은 {len(pick)}줄 (전체 {len(ctx['ㄲ'])}줄)", "text": "\n\n".join(pick) or "(없음)"},
                  {"type": "text", "label": f"낱말 목록 ① ㄲ 이외 받침을 바꾼 낱말 (서로 다른 낱말 {na}개, {ca}회)", "text": a},
                  {"type": "text", "label": f"② 교정 결과가 정제본 글에 그대로 없는 낱말 ({nc}개, {cc}회). 캡션·출처처럼 본문에서 빠진 영역이거나 다르게 교정된 경우", "text": c},
                  {"type": "text", "label": f"③ ㄲ→ㄴ 으로 바꾼 낱말, 많이 나온 순 60개 (전체 {nb}개, {cb}회)", "text": b},
                  {"type": "text", "label": "교정한 요약 글 (전체)", "text": r["summary_text"]}]
        items.append({"id": f"{rid}_pairs", "group": "교정 목록", "title": f"{rid} {r['title']} (교정 {r.get('glyph_fixed_chars')}자)", "blocks": blocks,
                      "hidden": {"report_id": rid, "n_pairs": {"other": na, "context": nc, "nn": nb}}})
    items.sort(key=lambda x: x["id"])
    return {"title": "깨진 글자 교정 검수 (검수 2번)",
            "guide": "PDF 글꼴 문제로 받침이 바뀌어 나온 낱말과 교정 결과입니다(깨진 낱말 → 교정한 낱말). 받침 대응표: "
                     + ", ".join(f"{a}→{b}" for a, b in st["jong_map"].items()) + ". 다수결 표: "
                     + "; ".join(f"{a}: " + ", ".join(f"{k} {n}" for k, n in v.items()) for a, v in st["votes"].items())
                     + ". 문맥 A(원문 줄과 교정한 줄)를 먼저 보고, 문맥 B와 낱말 목록은 훑어보기만 하면 됩니다. 틀린 교정이 있으면 '낱말 → 바른 낱말'로 적어 주세요.",
            "fields": [{"key": "other", "label": "문맥 A (ㄲ 이외 받침) 교정", "type": "choice", "options": ["전부 맞음", "틀린 낱말 1~3개", "틀린 낱말 4개 이상", "해당 없음"]},
                       {"key": "nn", "label": "문맥 B (ㄲ→ㄴ) 교정", "type": "choice", "options": ["전부 맞음", "틀린 낱말 1~3개", "틀린 낱말 4개 이상"]},
                       {"key": "wrong", "label": "틀린 교정 (교정된 낱말 → 바른 낱말)", "type": "text"}],
            "items": items}


def clean_blind(cfg, base):
    """두 정제 방식이 서로 다르게 처리한 줄만 보여 준다. 같은 결과가 나온 쪽은 검수하지 않는다."""
    import csv
    import fitz
    rng = random.Random(cfg["seed"])
    methods = {k: {r["report_id"]: r for r in json.loads((base / p).read_text(encoding="utf-8"))} for k, p in cfg["clean_methods"].items()}
    names = list(methods)
    first = methods[names[0]]
    pool = {t: [] for t in NAME}
    types = {row["report_id"]: row["summary_type"] for row in csv.DictReader((base / cfg["profile"]).open(encoding="utf-8-sig"))}
    for rid, r in first.items():
        if r.get("has_summary") and types.get(rid) in pool and "glyph_fixed" not in (r.get("quality_flags") or []):
            pool[types[rid]].append(rid)
    items, same, n_pages = [], 0, 0
    for t, rids in pool.items():
        for rid in rng.sample(sorted(rids), cfg["pages_per_type"]):
            r = first[rid]
            pg = rng.randint(r["body_page_start"], r["body_page_end"])
            doc = fitz.open(str(base / cfg["pdf_root"] / r["pdf_path"]))
            lines = [x.strip() for x in doc[pg - 1].get_text().split("\n") if len(norm(x)) >= 6]
            n_pages += 1
            kept = {m: [x for x in lines if norm(x) in norm(methods[m][rid]["body_text"])] for m in names}
            only = {m: [x for x in kept[m] if x not in kept[[k for k in names if k != m][0]]] for m in names}
            if not any(only.values()):
                same += 1
                continue
            order = names[:]
            rng.shuffle(order)
            blocks = [{"type": "page", "label": f"원본 {pg}쪽", "rid": rid, "page": pg, "open": True}]
            for label, m in zip("AB", order):
                blocks.append({"type": "text", "label": f"방식 {label}만 본문으로 남긴 줄 ({len(only[m])}줄)", "text": "\n".join(only[m]) or "(없음)"})
            both = len([x for x in kept[names[0]] if x in kept[names[1]]])
            blocks.append({"type": "text", "label": f"참고: 두 방식이 똑같이 남긴 줄 {both}줄, 똑같이 뺀 줄 {len(lines) - both - sum(len(v) for v in only.values())}줄 (표시하지 않음)", "text": ""})
            items.append({"id": f"{rid}_p{pg}", "group": NAME[t], "title": f"{rid} {pg}쪽", "blocks": blocks,
                          "hidden": {"report_id": rid, "page": pg, "A": order[0], "B": order[1], "n_lines": len(lines), "only": {m: len(v) for m, v in only.items()}}})
    opts = ["전부 본문 글", "대부분 본문 글", "반반", "대부분 도표·캡션·머리말", "전부 도표·캡션·머리말", "줄 없음"]
    return {"title": "정제 결과 블라인드 검수 (검수 4번)",
            "guide": f"두 정제 방식의 결과가 서로 다른 줄만 모았습니다. 표본 {n_pages}쪽 가운데 {same}쪽은 두 방식의 결과가 같아 뺐습니다. "
                     "각 방식만 남긴 줄이 원본 쪽에서 본문 글인지, 도표 안 글자·캡션·머리말인지 골라 주세요. 방식 이름은 가렸고 순서는 쪽마다 섞었습니다.",
            "fields": [{"key": "A", "label": "방식 A만 남긴 줄은", "type": "choice", "options": opts},
                       {"key": "B", "label": "방식 B만 남긴 줄은", "type": "choice", "options": opts},
                       {"key": "memo", "label": "메모", "type": "text"}],
            "items": items}


BUILDERS = {"q_rating": q_rating, "fact_importance": fact_importance, "figure_reading": figure_reading, "glyph_fix": glyph_fix, "clean_blind": clean_blind}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true", help="이미 있는 대기열도 다시 만든다(표본이 바뀌므로 답이 있으면 쓰지 않는다)")
    a = ap.parse_args()
    cfgp = Path(a.config).resolve()
    cfg = yaml.safe_load(cfgp.read_text(encoding="utf-8"))
    base = cfgp.parent
    out = base / cfg["out"] / "tasks"
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in BUILDERS.items():
        if a.only and name != a.only:
            continue
        p = out / f"{name}.json"
        if p.exists() and not a.force:
            print(f"[{name}] 이미 있음, 건너뜀")
            continue
        task = fn(cfg, base)
        p.write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{name}] {len(task['items'])}개 → {p}")


if __name__ == "__main__":
    main()
