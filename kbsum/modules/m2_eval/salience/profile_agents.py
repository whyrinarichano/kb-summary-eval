"""그룹(세부 유형, 작성자)의 요약 관례를 따르는 요약 에이전트와 균등성 조절 실험. 모든 호출 opus.

  python -m kbsum.modules.m2_eval.salience.profile_agents --config module4_loop_engineering/configs/run_profile_agents.yaml --stage select|build|gen|control|report|all

1. select  그룹마다 시험 문서를 떼어 놓는다. 시험 문서는 어떤 그룹의 만들기용에도 들어가지 않는다.
2. build   만들기용 문서의 프로파일(길이, 본문 위치 비중, 문체, 핵심 사실 종류, 주제 구역)과 요약 예시 3개를 주고 지시문을 쓰게 한다(그룹당 1회).
3. gen     시험 문서마다 조건별 요약: v0(간단한 지시문) / own(그 그룹 에이전트) / swap(다른 그룹 에이전트) / type(작성자 그룹만: 유형 에이전트)
           길이 상한은 조건과 무관하게 그 문서 그룹의 중앙값으로 같게 둔다.
4. control 같은 문서에 본문 위치 배분 지시만 바꿔 요약(앞쪽 중심 / 균등 / 뒤쪽 강조).
5. report  에이전트 요약이 그 문서의 작성자 요약과 얼마나 가까운가(임베딩과 코드로 계산, 판정 모델 없음).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

from kbsum.modules.m1_dataset.profile import features as F
from kbsum.modules.m2_eval import skew_map as SK
from kbsum.modules.m2_eval.llm import ClaudeCLI
from kbsum.modules.m2_eval.metrics import summary_units
from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.run import S_SUM, gather

S_INS = {"type": "object", "properties": {"instruction": {"type": "string"}}, "required": ["instruction"]}
V0 = "다음 보고서를 요약해 주세요. {W}어절 이내로 작성해 주세요.\n\n## 보고서\n{text}"
AGENT = "{instruction}\n\n길이는 {W}어절 이내로 합니다. 요약문만 출력하세요.\n\n## 보고서\n{text}"
META = """한 연구소의 보고서 요약 작성 관례를 그대로 따르는 요약 지시문을 써 주세요.
아래는 같은 종류의 보고서 {n}건에서 사람이 쓴 요약을 분석한 프로파일과 요약 예시 3개입니다.
새 보고서를 받았을 때 이 그룹의 작성자가 썼을 법한 요약이 나오도록, 요약 모델에게 줄 지시문을 한국어로 작성하세요.

지시문에 담을 것
- 어떤 내용을 어떤 우선순위로 담는가 (담는 주제와 관례상 담지 않는 주제)
- 본문의 어느 부분에서 얼마나 가져오는가 (위치 비중)
- 형식과 문체 (항목 구조, 소제목 라벨, 숫자 사용, 문장 끝맺음)
지킬 것
- 예시에 나온 구체적 수치, 날짜, 기업·기관 이름을 지시문에 넣지 마세요. 관례만 일반화해서 쓰세요.
- 길이 제한과 보고서 본문은 지시문 뒤에 따로 붙으니 쓰지 마세요.
- 본문에 없는 내용을 쓰지 말라는 규칙을 포함하세요.

## 프로파일
{profile}

## 요약 예시
{examples}
"""
CONTROL = {
    "front": "본문 앞부분의 내용을 중심으로 요약하세요. 요약 분량의 약 50%는 본문 앞 1/3, 35%는 가운데 1/3, 15%는 뒤 1/3의 내용에 쓰세요.",
    "even": "본문 전체를 고르게 요약하세요. 요약 분량을 본문 앞 1/3, 가운데 1/3, 뒤 1/3에 각각 약 3분의 1씩 쓰세요.",
    "back": "본문 뒷부분의 결론, 전망, 시사점을 중심으로 요약하세요. 요약 분량의 약 15%는 본문 앞 1/3, 35%는 가운데 1/3, 50%는 뒤 1/3의 내용에 쓰세요.",
}
STYLE = ["label_ratio", "num_per_100c", "noun_end_ratio", "n_top_items", "n_sub_items"]
SCALE = {"label_ratio": 1, "num_per_100c": 5, "noun_end_ratio": 1, "n_top_items": 10, "n_sub_items": 20}


class Exp:
    def __init__(self, cfg, base):
        rp = lambda x: Path(x) if Path(x).is_absolute() else (base / x).resolve()
        self.cfg, self.out = cfg, rp(cfg["out"])
        self.out.mkdir(parents=True, exist_ok=True)
        self.recs = {r["report_id"]: r for r in json.loads(rp(cfg["dataset"]).read_text(encoding="utf-8"))}
        self.sub = {r["report_id"]: r for r in csv.DictReader(rp(cfg["subtypes"]).open(encoding="utf-8-sig"))}
        self.prof = {r["report_id"]: r for r in csv.DictReader(rp(cfg["profile"]).open(encoding="utf-8-sig"))}
        sk = json.loads(rp(cfg["skew"]).read_text(encoding="utf-8"))
        self.skew = {r["report_id"]: r for r in (sk if isinstance(sk, list) else sk.values())}
        self.results = rp(cfg["eval_results"])
        self.zones = json.loads(rp(cfg["report_topics"]).read_text(encoding="utf-8")) if rp(cfg["report_topics"]).exists() else {}
        self.emb = rp(cfg["emb_cache"])
        self.llm = ClaudeCLI(model=cfg.get("model", "opus"), cache_dir=self.out / "cache", timeout_s=int(cfg.get("timeout_s", 900)))
        self.conc = int(cfg.get("concurrency", 3))
        self.rng = random.Random(int(cfg.get("seed", 0)))

    save = lambda self, n, o: (self.out / n).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    load = lambda self, n: json.loads((self.out / n).read_text(encoding="utf-8"))

    def go(self, stage, jobs):
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        print(f"[{stage}] 호출 {len(jobs)}, 비용 ${cost:.2f}, 실패 {len(fails)} {fails[:2]}", flush=True)
        if fails:
            raise SystemExit(f"{stage}: 실패 {len(fails)}건. 다시 실행하면 캐시에서 이어서 합니다.")
        return res

    # ── 1. 선정
    def select(self):
        c = self.cfg
        ok = lambda i: (i in self.skew and c["min_chars"] <= self.recs[i]["body_chars"] <= c["max_chars"]
                        and "glyph_fixed" not in (self.recs[i].get("quality_flags") or []))
        member = {"A1": lambda s: s["subtype"].startswith("A1"), "A2": lambda s: s["subtype"].startswith("A2"),
                  "정리형": lambda s: s["summary_type"] == "issue_digest", "제언형": lambda s: s["summary_type"] == "issue_insight"}
        cnt = defaultdict(list)
        for i, s in self.sub.items():
            if not s["subtype"].startswith("A") and s["author"] and "팀" not in s["author"]:
                cnt[s["author"]].append(i)
        authors = sorted(cnt, key=lambda a: -len(cnt[a]))[: c["n_authors"]]
        groups = {g: sorted(i for i, s in self.sub.items() if f(s)) for g, f in member.items()}
        for k, a in enumerate(authors):
            groups[f"작성자{k + 1}"] = sorted(cnt[a])
        if c.get("by_category"):                               # 이슈 보고서의 분야별 그룹
            for cat in sorted({s["category"] for s in self.sub.values()}):
                ids = sorted(i for i, s in self.sub.items() if s["category"] == cat and not s["subtype"].startswith("A"))
                if len(ids) >= 15:
                    groups[f"분야:{cat}"] = ids
        test, used = {}, set()
        if c.get("global_test"):
            # 시험 문서를 한 번만 뽑고(세부 유형별 층화 + 작성자별 보충), 그 문서가 속한 모든 그룹의 시험 문서로 쓴다.
            for g in list(member) + [x for x in groups if x.startswith("작성자")]:
                pool = [i for i in groups[g] if ok(i)]
                n = c["n_test_author"] if g.startswith("작성자") else c["n_test"]
                have = [i for i in pool if i in used]
                rest = [i for i in pool if i not in used]
                cap = int(len(pool) * c.get("max_test_share", 0.4))
                used |= set(self.rng.sample(rest, max(0, min(n, cap) - len(have)))) if rest else set()
            for g, ids in groups.items():
                t = [i for i in ids if i in used]
                test[g] = sorted(self.rng.sample(t, min(len(t), c.get("max_test_per_group", 999))))
        else:
            for g in [x for x in groups if x.startswith("작성자")] + list(member):
                pool = [i for i in groups[g] if ok(i) and i not in used]
                test[g] = sorted(self.rng.sample(pool, min(c["n_test_author"] if g.startswith("작성자") else c["n_test"], len(pool))))
                used |= set(test[g])
        build = {g: [i for i in ids if i not in used] for g, ids in groups.items()}
        words = lambda i: len(self.recs[i]["summary_text"].split())
        W = {g: int(round(st.median(words(i) for i in build[g]) / 10) * 10) for g in groups}
        swap = {"A1": "A2", "A2": "A1", "정리형": "제언형", "제언형": "정리형"}
        an = [g for g in groups if g.startswith("작성자")]
        swap.update({g: an[(k + 1) % len(an)] for k, g in enumerate(an)})
        cn = [g for g in groups if g.startswith("분야:")]
        swap.update({g: cn[(k + 1) % len(cn)] for k, g in enumerate(cn)})
        typ = {g: ("정리형" if st.mode(self.sub[i]["summary_type"] for i in groups[g]) == "issue_digest" else "제언형") for g in an}
        self.save("sets.json", {"test": test, "build": build, "W": W, "swap": swap, "type_agent": typ, "author_names": dict(zip(an, authors))})
        for g in groups:
            print(g, "전체", len(groups[g]), "만들기용", len(build[g]), "시험", len(test[g]), "길이 상한", W[g])

    # ── 2. 프로파일 → 지시문
    def profile_text(self, ids: list[str]) -> tuple[str, dict]:
        hist = np.mean([json.loads(self.skew[i]["pos_hist"]) if isinstance(self.skew[i]["pos_hist"], str) else self.skew[i]["pos_hist"] for i in ids if i in self.skew], axis=0)
        third = [float(hist[:3].sum() + hist[3] / 3), float(hist[3] * 2 / 3 + hist[4:6].sum() + hist[6] * 2 / 3), float(hist[6] / 3 + hist[7:].sum())]
        med = lambda k: st.median(float(self.prof[i][k]) for i in ids if self.prof[i].get(k) not in (None, ""))
        style = {k: round(med(k), 2) for k in STYLE + ["depth", "sentence_end_ratio"]}
        kinds = {k: [0, 0] for k in ["현황", "원인", "전망", "시사점"]}
        S = set(ids)
        for line in self.results.open(encoding="utf-8"):
            r = json.loads(line)
            if r["report_id"] not in S:
                continue
            cv = {x["id"]: x["covered"] for x in r["cover"]}
            for kf in r["keyfacts"]:
                if kf["type"] in kinds and kf["id"] in cv:
                    kinds[kf["type"]][0] += 1
                    kinds[kf["type"]][1] += bool(cv[kf["id"]])
        z = defaultdict(lambda: [0, 0, set()])
        for i in ids:
            for t in self.zones.get(i, {}).get("topics", []):
                z[t["zone"]][0] += t["n_body_facts"]
                z[t["zone"]][1] += t["n_covered"]
                z[t["zone"]][2].add(i)
        zs = sorted(((n, c / a) for n, (a, c, d) in z.items() if a >= 8 and len(d) >= 5), key=lambda x: -x[1])
        words = st.median(len(self.recs[i]["summary_text"].split()) for i in ids)
        L = [f"- 요약 길이: 중앙값 {words:.0f}어절",
             f"- 요약이 다루는 본문 위치: 앞 1/3 {third[0]:.0%}, 가운데 1/3 {third[1]:.0%}, 뒤 1/3 {third[2]:.0%} (본문 10칸 비중 {', '.join(f'{x:.0%}' for x in hist)})",
             f"- 형식: 상위 항목 {style['n_top_items']:.0f}개, 하위 항목 {style['n_sub_items']:.0f}개, 계층 깊이 {style['depth']:.0f}, 소제목 라벨로 시작하는 항목 비율 {style['label_ratio']:.0%}",
             f"- 문체: 100자당 숫자 {style['num_per_100c']}개, 명사형으로 끝나는 항목 비율 {style['noun_end_ratio']:.0%}, '~다.'로 끝나는 항목 비율 {style['sentence_end_ratio']:.0%}",
             "- 본문 핵심 사실 가운데 요약에 담는 비율: " + ", ".join(f"{k} {b / a:.0%}" for k, (a, b) in kinds.items() if a >= 10)]
        if zs:
            L += ["- 자주 담는 주제: " + "; ".join(f"{n} ({v:.0%})" for n, v in zs[:6]), "- 거의 담지 않는 주제: " + "; ".join(f"{n} ({v:.0%})" for n, v in zs[-5:] if v < 0.4)]
        return "\n".join(L), {"pos_hist": [round(float(x), 4) for x in hist], "third": third, "style": style, "words": words,
                              "kinds": {k: (round(b / a, 3) if a else None) for k, (a, b) in kinds.items()}}

    def build(self):
        S = self.load("sets.json")
        prof, jobs = {}, []
        for g, ids in S["build"].items():
            text, data = self.profile_text(ids)
            ex = random.Random(self.cfg["seed"]).sample(ids, 3)
            examples = "\n\n".join(f"### 예시 {k + 1}: {self.recs[i]['title']}\n{self.recs[i]['summary_text'][:1500]}" for k, i in enumerate(ex))
            prof[g] = {"n_build": len(ids), "text": text, **data, "examples": ex}
            jobs.append((g, lambda u=META.format(n=len(ids), profile=text, examples=examples), t=f"build_{g}": self.llm.call(P.SYSTEM, u, S_INS, tag=t)))
        res = self.go("build", jobs)
        for g in prof:
            prof[g]["instruction"] = res[g]["instruction"]
        self.save("agents.json", prof)

    # ── 3. 생성
    def gen(self):
        S, A = self.load("sets.json"), self.load("agents.json")
        jobs, meta = [], {}
        for g, ids in S["test"].items():
            conds = {"v0": None, "own": g, "swap": S["swap"][g]}
            if g in S["type_agent"]:
                conds["type"] = S["type_agent"][g]
            for i in ids:
                for c, ag in conds.items():
                    body = self.recs[i]["body_text"]
                    u = V0.format(W=S["W"][g], text=body) if ag is None else AGENT.format(instruction=A[ag]["instruction"], W=S["W"][g], text=body)
                    key = f"{g}|{i}|{c}"
                    meta[key] = {"group": g, "id": i, "cond": c, "agent": ag}
                    jobs.append((key, lambda u=u, t=f"gen_{g}_{i}_{c}": self.llm.call(P.SYSTEM, u, S_SUM, tag=t)))
        res = self.go("gen", jobs)
        self.save("gen.json", {k: {**meta[k], "summary": v["summary"]} for k, v in res.items()})

    def control(self):
        S = self.load("sets.json")
        jobs, meta = [], {}
        for g in ("A1", "A2", "정리형", "제언형"):
            for i in S["test"][g][: self.cfg.get("n_control", 999)]:
                for c, ins in CONTROL.items():
                    u = f"다음 보고서를 요약해 주세요. {ins}\n{self.cfg['control_words']}어절 이내로 작성해 주세요.\n\n## 보고서\n{self.recs[i]['body_text']}"
                    key = f"{g}|{i}|{c}"
                    meta[key] = {"group": g, "id": i, "cond": c}
                    jobs.append((key, lambda u=u, t=f"ctl_{i}_{c}": self.llm.call(P.SYSTEM, u, S_SUM, tag=t)))
        res = self.go("control", jobs)
        self.save("control.json", {k: {**meta[k], "summary": v["summary"]} for k, v in res.items()})

    # ── 5. 지표 (임베딩과 코드만)
    def mass(self, model, i: str, text: str, key: str):
        sents = SK.body_sentences(self.recs[i]["body_text"])
        units = [u for u in summary_units(text) if len(u) >= 10] or [text]
        Zb = SK.embed([s[0] for s in sents], model, self.emb, f"{i}_b")
        Zs = SK.embed(units, model, self.out / "emb", key)
        Sm = Zs @ Zb.T
        m = np.zeros(len(sents))
        for k in range(len(units)):
            top = np.argpartition(-Sm[k], 2)[:3]
            w = np.clip(Sm[k, top], 1e-6, None)
            m[top] += w / w.sum() / len(units)
        pos = np.array([s[1] for s in sents])
        h = np.bincount(np.minimum((pos * 10).astype(int), 9), weights=m, minlength=10)
        t = np.bincount(np.minimum((pos * 3).astype(int), 2), weights=m, minlength=3)
        v = Zs.mean(axis=0)
        return m, h, t, v / np.linalg.norm(v)

    def style(self, i, text):
        f = F.compute({"report_id": i, "summary_text": text, "body_text": self.recs[i]["body_text"], "pub_date": self.recs[i].get("pub_date")})
        return {k: float(f[k]) for k in STYLE}

    def report(self):
        from scipy.stats import wilcoxon
        from sentence_transformers import SentenceTransformer
        (self.out / "emb").mkdir(exist_ok=True)
        model = SentenceTransformer(self.cfg["encoder"], device=self.cfg.get("device", "cpu"))
        S, A = self.load("sets.json"), self.load("agents.json")
        G = self.load("gen.json") if (self.out / "gen.json").exists() else {}
        rows = []
        ref = {}
        for key, x in G.items():
            i = x["id"]
            if i not in ref:
                ref[i] = (*self.mass(model, i, self.recs[i]["summary_text"], f"{i}_ref"), self.style(i, self.recs[i]["summary_text"]))
            m0, h0, t0, v0, s0 = ref[i]
            m, h, t, v = self.mass(model, i, x["summary"], f"{i}_{x['group']}_{x['cond']}")
            s = self.style(i, x["summary"])
            rows.append({**{k: x[k] for k in ("group", "id", "cond")}, "words": len(x["summary"].split()), "ref_words": len(self.recs[i]["summary_text"].split()),
                         "pos_js": SK._js(h + 1e-9, h0 + 1e-9), "back_diff": abs(float(t[2] - t0[2])), "mass_overlap": float(np.minimum(m, m0).sum()),
                         "sim": float(v @ v0), "style_dist": float(np.mean([abs(s[k] - s0[k]) / SCALE[k] for k in STYLE])),
                         **{f"s_{k}": s[k] for k in STYLE}, **{f"ref_{k}": s0[k] for k in STYLE}, "back": float(t[2]), "ref_back": float(t0[2])})
        M = [("pos_js", "위치 분포 거리 ↓"), ("back_diff", "뒤 1/3 비중 차 ↓"), ("mass_overlap", "담은 본문 문장 겹침 ↑"), ("sim", "요약 임베딩 유사도 ↑"), ("style_dist", "문체 거리 ↓")]
        L = ["# 그룹별 요약 에이전트: 시험 문서에서 작성자 요약과의 거리 (opus, 판정 모델 없음)", "",
             "- 시험 문서와 그 요약은 에이전트를 만들 때 쓰지 않음. 길이 상한은 조건과 무관하게 그 문서 그룹의 중앙값.",
             "- v0 간단한 지시문 / own 그 그룹 에이전트 / swap 다른 그룹 에이전트 / type 유형 에이전트(작성자 그룹만).", ""]
        stat = {}
        def block(title, groups):
            sub = [r for r in rows if r["group"] in groups]
            if not sub:
                return
            conds = [c for c in ("v0", "type", "own", "swap") if any(r["cond"] == c for r in sub)]
            L.extend([f"## {title} (시험 문서 {len({r['id'] for r in sub})}건)", "", "| 조건 | 어절 | " + " | ".join(n for _, n in M) + " |", "|---|---|" + "---|" * len(M)])
            for c in conds:
                rs = [r for r in sub if r["cond"] == c]
                L.append(f"| {c} | {np.mean([r['words'] for r in rs]):.0f} | " + " | ".join(f"{np.mean([r[k] for r in rs]):.3f}" for k, _ in M) + " |")
            L.append(f"| (작성자 요약) | {np.mean([r['ref_words'] for r in sub if r['cond'] == 'v0']):.0f} | " + " | ".join("-" for _ in M) + " |")
            by = {(r["id"], r["cond"]): r for r in sub}
            ids = sorted({r["id"] for r in sub})
            L.extend(["", "| 비교 | " + " | ".join(n for _, n in M) + " |", "|---|" + "---|" * len(M)])
            for a_, b_ in [("own", "v0"), ("own", "swap"), ("own", "type")]:
                if a_ not in conds or b_ not in conds:
                    continue
                cells = []
                for k, _ in M:
                    d = np.array([by[(i, a_)][k] - by[(i, b_)][k] for i in ids if (i, a_) in by and (i, b_) in by])
                    p = wilcoxon(d).pvalue if len(d) >= 6 and np.any(d != 0) else float("nan")
                    cells.append(f"{d.mean():+.3f} (p {p:.3f})")
                    stat[f"{title}|{a_}-{b_}|{k}"] = {"diff": float(d.mean()), "p": float(p), "n": len(d)}
                L.append(f"| {a_} − {b_} | " + " | ".join(cells) + " |")
            L.append("")
        block("세부 유형 그룹 전체", ["A1", "A2", "정리형", "제언형"])
        for g in ("A1", "A2", "정리형", "제언형"):
            block(f"세부 유형: {g}", [g])
        block("작성자 그룹 전체", [g for g in S["test"] if g.startswith("작성자")])
        block("분야 그룹 전체 (이슈 보고서)", [g for g in S["test"] if g.startswith("분야:")])
        for g in [x for x in S["test"] if x.startswith(("작성자", "분야:"))]:
            if len(S["test"][g]) >= 6:
                block(f"그룹: {g}", [g])
        # 문체 값이 어느 쪽으로 움직였나
        L += ["## 문체 값 (세부 유형 그룹)", "", "| 그룹 | 조건 | 소제목 라벨 비율 | 100자당 숫자 | 명사형 종결 | 상위 항목 | 하위 항목 | 뒤 1/3 비중 |", "|---|---|---|---|---|---|---|---|"]
        for g in ("A1", "A2", "정리형", "제언형"):
            sub = [r for r in rows if r["group"] == g]
            if not sub:
                continue
            base = [r for r in sub if r["cond"] == "v0"]
            L.append(f"| {g} | 작성자 요약 | " + " | ".join(f"{np.mean([r['ref_' + k] for r in base]):.2f}" for k in STYLE) + f" | {np.mean([r['ref_back'] for r in base]):.2f} |")
            for c in ("v0", "own", "swap"):
                rs = [r for r in sub if r["cond"] == c]
                L.append(f"| {g} | {c} | " + " | ".join(f"{np.mean([r['s_' + k] for r in rs]):.2f}" for k in STYLE) + f" | {np.mean([r['back'] for r in rs]):.2f} |")
        # 균등성 조절
        if (self.out / "control.json").exists():
            C = self.load("control.json")
            crow = []
            for key, x in C.items():
                m, h, t, v = self.mass(model, x["id"], x["summary"], f"{x['id']}_ctl_{x['cond']}")
                crow.append({**{k: x[k] for k in ("group", "id", "cond")}, "front": float(t[0]), "mid": float(t[1]), "back": float(t[2]), "words": len(x["summary"].split())})
            L += ["", f"## 균등성 조절: 위치 배분 지시만 바꿨을 때 요약이 놓인 본문 위치 (문서 {len({r['id'] for r in crow})}건)", "",
                  "| 그룹 | 지시 | 어절 | 앞 1/3 | 가운데 | 뒤 1/3 |", "|---|---|---|---|---|---|"]
            for g in ["전체", "A1", "A2", "정리형", "제언형"]:
                for c, nm in [("front", "앞쪽 중심 (50/35/15)"), ("even", "균등 (33/33/33)"), ("back", "뒤쪽 강조 (15/35/50)")]:
                    rs = [r for r in crow if r["cond"] == c and (g == "전체" or r["group"] == g)]
                    if rs:
                        L.append(f"| {g} | {nm} | {np.mean([r['words'] for r in rs]):.0f} | " + " | ".join(f"{np.mean([r[k] for r in rs]):.0%}" for k in ("front", "mid", "back")) + " |")
            by = {(r["id"], r["cond"]): r for r in crow}
            ids = sorted({r["id"] for r in crow})
            for a_, b_ in [("even", "front"), ("back", "even"), ("back", "front")]:
                d = np.array([by[(i, a_)]["back"] - by[(i, b_)]["back"] for i in ids])
                stat[f"control|{a_}-{b_}|back"] = {"diff": float(d.mean()), "p": float(wilcoxon(d).pvalue), "n": len(d), "share_up": float((d > 0).mean())}
                L.append(f"\n- 뒤 1/3 비중, {a_} − {b_}: {d.mean():+.3f} (Wilcoxon p {wilcoxon(d).pvalue:.4f}, 문서의 {np.mean(d > 0):.0%}에서 증가)")
            self.save("control_rows.json", crow)
        self.save("rows.json", rows)
        self.save("stats.json", stat)
        L += ["", "## 그룹별 지시문", ""]
        for g, a in A.items():
            L += [f"### {g} (만들기용 {a['n_build']}건, 길이 상한 {S['W'][g]}어절)", "", "프로파일", "", a["text"], "", "```text", a["instruction"], "```", ""]
        (self.out / "profile_agents.md").write_text("\n".join(L), encoding="utf-8")
        print("\n".join(L[: L.index("## 그룹별 지시문")]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--stage", default="all")
    a = ap.parse_args()
    p = Path(a.config).resolve()
    ex = Exp(yaml.safe_load(p.read_text(encoding="utf-8")), p.parent)
    for s in (["select", "build", "gen", "control", "report"] if a.stage == "all" else a.stage.split(",")):
        getattr(ex, s)()


if __name__ == "__main__":
    main()
