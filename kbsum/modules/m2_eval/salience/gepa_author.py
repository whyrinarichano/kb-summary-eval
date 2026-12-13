"""GEPA 로 그룹별 요약 지시문을 작성자 요약에 맞게 개선한다. 모든 호출 opus.

  python -m kbsum.modules.m2_eval.salience.gepa_author --config module4_loop_engineering/configs/run_gepa_author.yaml --group A1 --stage prep|gepa|test|report|all

GEPA (Agrawal et al., "GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning", ICLR 2026 Oral, arXiv 2507.19457)
공식 패키지 `gepa`(github.com/gepa-ai/gepa, MIT)의 `gepa.optimize` 를 그대로 호출한다.
후보 선택(파레토), 묶음 채택 판정(묶음 점수가 엄격히 올라야 검증 셋 평가), 반성 프롬프트는 패키지 기본값이고 묶음 크기는 논문과 같은 3.
우리가 쓴 것은 어댑터뿐이다: 지시문으로 요약 생성 → 문서 단위 점수 → 글 피드백.

점수(문서 1건)   질문별로 |작성자 요약의 답 비율 − 에이전트 요약의 답 비율| 의 평균을 1에서 뺀 값 × 길이 벌점.
                 질문과 문서별 정답 사실(본문에서 뽑은 답을 사실 단위로 분해한 것)은 prep 에서 한 번 만들고 고정한다.
피드백           질문마다 작성자 값과 에이전트 값, 덜 담음/더 담음. 형식 값(소제목, 수치 밀도, 종결, 항목 수)의 차이. 원문 문구는 넣지 않는다.
데이터           그룹마다 train(D_feedback) / val(D_pareto) / test. test 는 profile_agents 의 시험 문서이고 gepa 단계에서 보지 않는다.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import yaml

from kbsum.modules.m1_dataset.profile import features as F
from kbsum.modules.m2_eval.llm import ClaudeCLI
from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.report import doc_q
from kbsum.modules.m2_eval.salience.run import GENRE, S_CLAIM, S_ENT, S_QA, S_SUM, gather, is_non_answer

SEED = "다음 보고서를 요약해 주세요."
TAIL = " {W}어절 이내로 작성해 주세요.\n\n## 보고서\n{text}"
S_TEXT = {"type": "object", "properties": {"response": {"type": "string"}}, "required": ["response"]}
QTYPE = {"A1": "periodic_brief", "A2": "periodic_brief", "정리형": "issue_digest", "제언형": "issue_insight"}
STYLE = {"label_ratio": ("소제목 라벨로 시작하는 항목 비율", 1), "num_per_100c": ("100자당 숫자 수", 5), "noun_end_ratio": ("명사형으로 끝나는 항목 비율", 1),
         "n_top_items": ("상위 항목 수", 10), "n_sub_items": ("하위 항목 수", 20)}


class Run:
    def __init__(self, cfg, base, group):
        rp = lambda x: Path(x) if Path(x).is_absolute() else (base / x).resolve()
        self.cfg, self.g = cfg, group
        self.out = rp(cfg["out"]) / group
        self.out.mkdir(parents=True, exist_ok=True)
        self.recs = {r["report_id"]: r for r in json.loads(rp(cfg["dataset"]).read_text(encoding="utf-8"))}
        self.Q = json.loads((rp(cfg["salience"]) / "questions.json").read_text(encoding="utf-8"))[QTYPE[group]]
        self.sets0 = json.loads(rp(cfg["sets"]).read_text(encoding="utf-8"))
        self.W = int(self.sets0["W"][group])
        self.llm = ClaudeCLI(model=cfg.get("model", "opus"), cache_dir=rp(cfg["out"]) / "cache", timeout_s=int(cfg.get("timeout_s", 900)))
        self.conc = int(cfg.get("concurrency", 3))
        self.calls = 0

    save = lambda self, n, o: (self.out / n).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    load = lambda self, n: json.loads((self.out / n).read_text(encoding="utf-8"))

    def go(self, stage, jobs):
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        print(f"[{self.g}:{stage}] 호출 {len(jobs)}, 비용 ${cost:.2f}, 실패 {len(fails)} {fails[:2]}", flush=True)
        if fails:
            raise SystemExit(f"{stage}: 실패 {len(fails)}건. 다시 실행하면 캐시에서 이어서 합니다.")
        return res

    def style(self, i, text):
        f = F.compute({"report_id": i, "summary_text": text, "body_text": self.recs[i]["body_text"], "pub_date": self.recs[i].get("pub_date")})
        return {k: float(f[k]) for k in STYLE}

    # ── 준비: 문서 분할, 질문의 답과 정답 사실, 작성자 요약의 질문별 값 (고정)
    def prep(self):
        c = self.cfg
        rng = random.Random(int(c.get("seed", 0)))
        test = self.sets0["test"][self.g]
        pool = [i for i in self.sets0["build"][self.g] if c["min_chars"] <= self.recs[i]["body_chars"] <= c["max_chars"]
                and "glyph_fixed" not in (self.recs[i].get("quality_flags") or [])]
        pick = rng.sample(sorted(pool), c["n_train"] + c["n_val"])
        sets = {"train": pick[:c["n_train"]], "val": pick[c["n_train"]:], "test": test}
        ids = sets["train"] + sets["val"] + test
        ql = "\n".join(f"[{q['id']}] {q['question']}" for q in self.Q)
        jobs = [(i, lambda u=P.QA_BATCH.format(text=self.recs[i]["body_text"], questions=ql) + P.KOREAN, t=f"qa_{i}": self.llm.call(P.SYSTEM, u, S_QA, tag=t)) for i in ids]
        ans = {i: {a["id"].strip("[]"): a["answer"] for a in v["answers"]} for i, v in self.go("qa", jobs).items()}
        jobs = []
        for i, a in ans.items():
            items = "\n\n".join(f"[{q}] {t}" for q, t in a.items() if not is_non_answer(t))
            jobs.append((i, lambda u=P.CLAIM_BATCH.format(items=items) + P.KOREAN, t=f"claim_{i}": self.llm.call(P.SYSTEM, u, S_CLAIM, tag=t)))
        claims = {i: [(x["id"].strip("[]"), f) for x in v["items"] for f in x["facts"] if f.strip()] for i, v in self.go("claims", jobs).items()}
        self.save("sets.json", sets)
        self.save("claims.json", claims)
        human = {i: r for i, r in zip(ids, asyncio.run(self._many(None, ids, claims)))}
        self.save("human.json", human)
        print(f"[{self.g}] train {len(sets['train'])}, val {len(sets['val'])}, test {len(test)}, 길이 상한 {self.W}, 질문 {len(self.Q)}개, "
              f"문서당 정답 사실 {np.mean([len(v) for v in claims.values()]):.1f}개", flush=True)

    async def _one(self, instr, i, C):
        if instr is None:
            summ, tag = self.recs[i]["summary_text"], f"ent_h_{i}"
        else:
            h = hashlib.sha1(instr.encode()).hexdigest()[:8]
            user = (instr + TAIL).replace("{W}", str(self.W)).replace("{text}", self.recs[i]["body_text"])
            summ, tag = (await self.llm.call(P.SYSTEM, user, S_SUM, tag=f"sum_{h}_{i}")).data["summary"], f"ent_{h}_{i}"
        ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C[i]))
        ent = (await self.llm.call(P.SYSTEM, P.ENTAIL_BATCH.format(summary=summ, claims=ctext), S_ENT, tag=tag)).data
        lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent["labels"] if str(x["id"]).strip("[]").isdigit()}
        dq = doc_q([(q, k) for k, (q, _) in enumerate(C[i])], [lab.get(j) for j in range(len(C[i]))])
        return {"id": i, "summary": summ, "words": len(summ.split()), "by_q": dq, "style": self.style(i, summ)}

    async def _many(self, instr, ids, C):
        sem = asyncio.Semaphore(self.conc)

        async def one(i):
            async with sem:
                return await self._one(instr, i, C)
        return await asyncio.gather(*(one(i) for i in ids))

    def score_batch(self, instr, ids):
        C, H = self.load("claims.json"), self.load("human.json")
        rs = asyncio.run(self._many(instr, ids, C))
        self.calls += len(ids)
        for r in rs:
            h = H[r["id"]]
            qs = [q for q in h["by_q"] if q in r["by_q"]]
            r["gap"] = {q: r["by_q"][q] - h["by_q"][q] for q in qs}
            r["closeness"] = 1 - float(np.mean([abs(v) for v in r["gap"].values()])) if qs else 0.0
            r["style_dist"] = float(np.mean([abs(r["style"][k] - h["style"][k]) / s for k, (_, s) in STYLE.items()]))
            r["score"] = r["closeness"] * min(1.0, 1.1 * self.W / max(1, r["words"]))
            r["human_by_q"], r["human_style"], r["human_words"] = h["by_q"], h["style"], h["words"]
        return rs

    def feedback(self, r):
        qmap = {q["id"]: q["question"] for q in self.Q}
        L = [f"점수 {r['score']:.2f} (1에 가까울수록 이 연구소 작성자의 요약과 같은 내용을 담은 것). 요약 길이 {r['words']}어절, 상한 {self.W}어절, 작성자 요약 {r['human_words']}어절.",
             "질문마다 '작성자 요약이 그 답을 담은 비율 → 생성 요약이 담은 비율'입니다. 목표는 작성자 요약과 같은 비율로 담는 것입니다."]
        for q, g in sorted(r["gap"].items(), key=lambda x: -abs(x[1])):
            h = r["human_by_q"][q]
            verdict = "덜 담았음(작성자는 더 담음)" if g < -0.15 else "더 담았음(작성자는 이만큼 담지 않음)" if g > 0.15 else "비슷함"
            L.append(f"- {qmap.get(q, q)}: {h:.2f} → {h + g:.2f} · {verdict}")
        L.append("형식 (작성자 요약 → 생성 요약)")
        for k, (name, _) in STYLE.items():
            L.append(f"- {name}: {r['human_style'][k]:.2f} → {r['style'][k]:.2f}")
        return "\n".join(L)

    # ── GEPA 공식 패키지
    def gepa(self):
        import gepa
        from gepa.core.adapter import EvaluationBatch, GEPAAdapter
        S, me = self.load("sets.json"), self
        log = []

        class Adapter(GEPAAdapter):
            def evaluate(self, batch, candidate, capture_traces=False):
                rs = me.score_batch(candidate["summary_instruction"], list(batch))
                log.append({"n": len(rs), "ids": [r["id"] for r in rs], "mean": float(np.mean([r["score"] for r in rs])),
                            "instr": hashlib.sha1(candidate["summary_instruction"].encode()).hexdigest()[:8], "calls": me.calls})
                me.save("gepa_log.json", log)
                return EvaluationBatch(outputs=[r["summary"] for r in rs], scores=[r["score"] for r in rs], trajectories=rs if capture_traces else None)

            def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
                recs = [{"Inputs": {"report_genre": GENRE[QTYPE[me.g]]}, "Generated Outputs": r["summary"], "Feedback": me.feedback(r)} for r in eval_batch.trajectories]
                return {c: recs for c in components_to_update}

        def reflection_lm(prompt):
            text = prompt if isinstance(prompt, str) else "\n\n".join(m["content"] for m in prompt)
            tag = "reflect_" + hashlib.sha1(text.encode()).hexdigest()[:8]
            return asyncio.run(self.llm.call(P.SYSTEM, text + "\n\nReturn your full answer as a single string under the key \"response\".", S_TEXT, tag=tag)).data["response"]

        res = gepa.optimize(seed_candidate={"summary_instruction": SEED}, trainset=S["train"], valset=S["val"], adapter=Adapter(), reflection_lm=reflection_lm,
                            reflection_minibatch_size=3, candidate_selection_strategy="pareto", max_metric_calls=int(self.cfg["metric_calls"]),
                            run_dir=str(self.out / "gepa_run"), seed=int(self.cfg.get("seed", 0)), display_progress_bar=False)
        cands = [c["summary_instruction"] for c in res.candidates]
        out = {"candidates": cands, "val_scores": [float(x) for x in res.val_aggregate_scores], "best_idx": int(res.best_idx),
               "parents": [list(p) if p else [] for p in getattr(res, "parents", [[] for _ in cands])], "metric_calls": self.calls}
        self.save("gepa.json", out)
        print(f"[{self.g}:gepa] 후보 {len(cands)}개, 검증 점수 {[round(x, 3) for x in out['val_scores']]}, 채택 {out['best_idx']}, 채점 {self.calls}회", flush=True)

    # ── 시험 문서: 채택 순서대로 모든 후보를 같은 질문으로 채점
    def test(self):
        S, G = self.load("sets.json"), self.load("gepa.json")
        rows = {}
        for k, ins in enumerate(G["candidates"]):
            rs = self.score_batch(ins, S["test"])
            rows[str(k)] = [{x: r[x] for x in ("id", "summary", "words", "by_q", "gap", "closeness", "style_dist", "score", "style")} for r in rs]
            print(f"[{self.g}:test] 후보 {k}: 가까움 {np.mean([r['closeness'] for r in rs]):.3f}, 형식 거리 {np.mean([r['style_dist'] for r in rs]):.3f}, 어절 {np.mean([r['words'] for r in rs]):.0f}", flush=True)
        self.save("test.json", rows)

    def report(self):
        from scipy.stats import wilcoxon
        S, G, T, H = self.load("sets.json"), self.load("gepa.json"), self.load("test.json"), self.load("human.json")
        qmap = {q["id"]: q["question"] for q in self.Q}
        b = str(G["best_idx"])
        L = [f"# GEPA 로 개선한 요약 지시문: {self.g} (opus)", "",
             f"- 공식 패키지 gepa.optimize, 묶음 3건, 파레토 선택, 채점 예산 {self.cfg['metric_calls']}회 (실제 {G['metric_calls']}회)",
             f"- 개선용 {len(S['train'])}건, 검증용 {len(S['val'])}건, 시험용 {len(S['test'])}건. 질문 {len(self.Q)}개와 문서별 정답 사실은 고정. 길이 상한 {self.W}어절", "",
             "## 후보별 점수", "", "| 후보 (채택 순) | 검증 점수 | 시험: 질문별 가까움 ↑ | 시험: 형식 거리 ↓ | 시험: 어절 | 후보 0 대비 가까움 차 (Wilcoxon p) |", "|---|---|---|---|---|---|"]
        base = np.array([r["closeness"] for r in T["0"]])
        stat = {}
        for k in sorted(T, key=int):
            c = np.array([r["closeness"] for r in T[k]])
            d = c - base
            p = wilcoxon(d).pvalue if k != "0" and np.any(d != 0) else float("nan")
            stat[k] = {"val": G["val_scores"][int(k)], "closeness": float(c.mean()), "style_dist": float(np.mean([r["style_dist"] for r in T[k]])),
                       "words": float(np.mean([r["words"] for r in T[k]])), "diff": float(d.mean()), "p": float(p)}
            L.append(f"| {k}{' (채택)' if k == b else ''} | {G['val_scores'][int(k)]:.3f} | {c.mean():.3f} | {stat[k]['style_dist']:.3f} | {stat[k]['words']:.0f} | "
                     + ("-" if k == "0" else f"{d.mean():+.3f} (p {p:.3f})") + " |")
        L += ["", f"작성자 요약 평균 {np.mean([H[i]['words'] for i in S['test']]):.0f}어절", "", "## 시험 문서의 질문별 값 (작성자 요약 / 후보 0 / 채택 후보)", "",
              "| 질문 | 작성자 | 후보 0 | 채택 |", "|---|---|---|---|"]
        for q in qmap:
            hv = [H[i]["by_q"][q] for i in S["test"] if q in H[i]["by_q"]]
            if hv:
                f = lambda k: np.mean([r["by_q"][q] for r in T[k] if q in r["by_q"]])
                L.append(f"| {qmap[q]} | {np.mean(hv):.2f} | {f('0'):.2f} | {f(b):.2f} |")
        L += ["", "## 채택된 지시문", "", "```text", G["candidates"][int(b)], "```"]
        self.save("stats.json", stat)
        (self.out / "gepa_author.md").write_text("\n".join(L), encoding="utf-8")
        print("\n".join(L[:L.index("## 채택된 지시문")]), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--group", required=True)
    ap.add_argument("--stage", default="all")
    a = ap.parse_args()
    p = Path(a.config).resolve()
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    for g in a.group.split(","):
        r = Run(cfg, p.parent, g)
        for s in (["prep", "gepa", "test", "report"] if a.stage == "all" else a.stage.split(",")):
            getattr(r, s)()


if __name__ == "__main__":
    main()
