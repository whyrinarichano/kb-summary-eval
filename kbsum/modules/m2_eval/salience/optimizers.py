"""루프 엔지니어링 논문의 방법으로 요약 지시문을 개선한다. 모든 호출은 한 모델(opus).

  python -m kbsum.modules.m2_eval.salience.optimizers --config module4_loop_engineering/configs/run_agent_loop.yaml --method gepa|opro|test

  gepa   GEPA (Agrawal et al., ICLR 2026) 공식 패키지 `gepa.optimize` 를 그대로 호출한다 (MIT, pip install gepa).
         우리가 쓴 것은 어댑터뿐: 지시문으로 요약 생성 → 답변 가능성 채점 → 질문별 누락을 피드백 글로 전달.
         반성(reflection) 프롬프트, 후보 선택(Pareto), 미니배치 채택 판정은 패키지 기본값.
  opro   OPRO (Yang et al., ICLR 2024). 공식 코드 `opt_utils.gen_meta_prompt` 의 메타 프롬프트 문장을 그대로 쓴다 (Apache-2.0).
         점수 이력만 보여 주고 새 지시문을 받는다. 원인 분석 없음. GEPA 와 대비되는 기준선.
  test   두 방법의 최종 지시문을 시험 셋(개발에 쓰지 않은 24건)에서 기존 지표까지 포함해 평가.

공통
  고치는 대상  요약 지시문 한 덩어리. 길이 상한 문장과 보고서 본문 자리는 코드가 붙이고 최적화기가 바꿀 수 없다.
  점수        답변 가능성(유형 공통 질문의 답 주장 중 요약이 함의하는 비율의 질문 평균) × 길이 벌점 min(1, 1.1W/어절)
  데이터      feedback 9건(agent_loop 의 dev) / pareto 9건(val, 새로 선정) / 시험 24건은 보지 않는다
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from kbsum.core.config_file import load_yaml
from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.agent_loop import Loop
from kbsum.modules.m2_eval.salience.report import doc_q
from kbsum.modules.m2_eval.salience.run import GENRE, S_CLAIM, S_ENT, S_QA, S_SUM, is_non_answer

SEED = "다음 보고서를 요약해 주세요."
TAIL = " {max_words}어절 이내로 작성해 주세요.\n\n## 보고서\n{text}"
S_TEXT = {"type": "object", "properties": {"response": {"type": "string"}}, "required": ["response"]}
S_LIST = {"type": "object", "properties": {"instructions": {"type": "array", "items": {"type": "string"}}}, "required": ["instructions"]}


class Opt(Loop):
    def __init__(self, cfg, base):
        super().__init__(cfg, base)
        self.calls = 0

    def ensure_val(self):
        """pareto 용 9건(유형별 3) 선정과 질의응답·주장 분해. 한 번만."""
        S = self.load("sets.json")
        if "val" in S["sets"]:
            return S
        val = []
        for t in GENRE:
            v = [i for i in self.sal_ids if self.prof[i]["summary_type"] == t][7:10]
            val += v
            S["types"].update({i: t for i in v})
        jobs = []
        for i in val:
            ql = "\n".join(f"[{q['id']}] {q['question']}" for q in self.Q[S["types"][i]])
            jobs.append((i, lambda u=P.QA_BATCH.format(text=self.recs[i]["body_text"], questions=ql) + P.KOREAN, t=f"qa_{i}": self.llm.call(P.SYSTEM, u, S_QA, tag=t)))
        ans = {i: {a["id"].strip("[]"): a["answer"] for a in v["answers"]} for i, v in self.go("val:qa", jobs).items()}
        jobs = []
        for i, a in ans.items():
            items = "\n\n".join(f"[{q}] {t}" for q, t in a.items() if not is_non_answer(t))
            jobs.append((i, lambda u=P.CLAIM_BATCH.format(items=items) + P.KOREAN, t=f"claim_{i}": self.llm.call(P.SYSTEM, u, S_CLAIM, tag=t)))
        cl = self.load("claims.json")
        cl.update({i: [(x["id"].strip("[]"), f) for x in v["items"] for f in x["facts"] if f.strip()] for i, v in self.go("val:claims", jobs).items()})
        self.save("claims.json", cl)
        A = self.load("answers.json")
        A.update(ans)
        self.save("answers.json", A)
        S["sets"]["val"] = val
        self.save("sets.json", S)
        return S

    async def score_one(self, instr: str, i: str, C, types) -> dict:
        h = hashlib.sha1(instr.encode()).hexdigest()[:8]
        user = (instr + TAIL).replace("{max_words}", str(self.W)).replace("{text}", self.recs[i]["body_text"])
        summ = (await self.llm.call(P.SYSTEM, user, S_SUM, tag=f"sum_o{h}_{i}")).data["summary"]
        ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C[i]))
        ent = (await self.llm.call(P.SYSTEM, P.ENTAIL_BATCH.format(summary=summ, claims=ctext), S_ENT, tag=f"ent_o{h}_{i}")).data
        lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent["labels"] if str(x["id"]).strip("[]").isdigit()}
        dq = doc_q([(q, k) for k, (q, _) in enumerate(C[i])], [lab.get(j) for j in range(len(C[i]))])
        words = len(summ.split())
        ans = float(np.mean(list(dq.values()))) if dq else 0.0
        missed = {}
        for j, (q, f) in enumerate(C[i]):
            if lab.get(j) == 0:
                missed.setdefault(q, []).append(f)
        return {"id": i, "type": types[i], "summary": summ, "words": words, "answerability": ans, "by_q": dq, "missed": missed,
                "score": ans * min(1.0, 1.1 * self.W / max(1, words))}

    def score_batch(self, instr: str, ids: list[str]) -> list[dict]:
        S, C = self.load("sets.json"), self.load("claims.json")

        async def run():
            sem = asyncio.Semaphore(self.conc)

            async def one(i):
                async with sem:
                    return await self.score_one(instr, i, C, S["types"])
            return await asyncio.gather(*(one(i) for i in ids))
        self.calls += len(ids)
        return asyncio.run(run())

    def feedback(self, r: dict) -> str:
        t = r["type"]
        qmap = {q["id"]: q["question"] for q in self.Q[t]}
        lines = [f"보고서 유형: {GENRE[t]}", f"요약 길이 {r['words']}어절 (상한 {self.W}). 점수 {r['score']:.2f}.",
                 "아래는 이 유형의 요약이 답해야 하는 질문(위에서 아래로 중요한 순)과, 요약이 그 답을 담은 비율입니다."]
        for q in self.rank[t]:
            if q in r["by_q"]:
                lines.append(f"- {qmap[q]}: {r['by_q'][q]:.2f}")       # 원문 문구는 넣지 않는다(지시문으로 새어 들어가 과적합을 만든다)
        return "\n".join(lines)

    # ── GEPA (공식 패키지)
    def gepa(self):
        import gepa
        from gepa.core.adapter import EvaluationBatch, GEPAAdapter
        S = self.ensure_val()
        me = self

        class Adapter(GEPAAdapter):
            def evaluate(self, batch, candidate, capture_traces=False):
                rs = me.score_batch(candidate["summary_instruction"], list(batch))
                return EvaluationBatch(outputs=[r["summary"] for r in rs], scores=[r["score"] for r in rs], trajectories=rs if capture_traces else None)

            def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
                recs = [{"Inputs": {"report_genre": GENRE[r["type"]]},
                         "Generated Outputs": r["summary"], "Feedback": me.feedback(r)} for r in eval_batch.trajectories]
                return {c: recs for c in components_to_update}

        def reflection_lm(prompt):
            text = prompt if isinstance(prompt, str) else "\n\n".join(m["content"] for m in prompt)
            tag = "gepa_reflect_" + hashlib.sha1(text.encode()).hexdigest()[:8]
            return asyncio.run(self.llm.call(P.SYSTEM, text + "\n\nReturn your full answer as a single string under the key \"response\".", S_TEXT, tag=tag)).data["response"]

        res = gepa.optimize(seed_candidate={"summary_instruction": SEED}, trainset=S["sets"]["dev"], valset=S["sets"]["val"], adapter=Adapter(),
                            reflection_lm=reflection_lm, reflection_minibatch_size=3, candidate_selection_strategy="pareto",
                            max_metric_calls=int(self.cfg.get("gepa_metric_calls", 90)), run_dir=str(self.out / "gepa_run"), seed=0,
                            display_progress_bar=False)
        out = {"best": res.best_candidate["summary_instruction"], "best_idx": res.best_idx, "val_scores": list(res.val_aggregate_scores),
               "candidates": [c["summary_instruction"] for c in res.candidates], "metric_calls": self.calls}
        self.save("gepa.json", out)
        print(f"[gepa] 후보 {len(out['candidates'])}개, val 점수 {[round(x, 3) for x in out['val_scores']]}, 채택 {out['best_idx']}, 채점 {self.calls}회", flush=True)

    # ── OPRO (공식 메타 프롬프트 문장)
    def opro(self):
        S = self.ensure_val()
        dev = S["sets"]["dev"]
        sc = lambda ins: float(np.mean([r["score"] for r in self.score_batch(ins, dev)]))
        hist = [(SEED, sc(SEED))]
        steps, k = int(self.cfg.get("opro_steps", 3)), int(self.cfg.get("opro_per_step", 2))
        for step in range(steps):
            top = sorted(hist, key=lambda x: x[1])[-20:]
            meta = "Your task is to generate the instruction <INS>. Below are some previous instructions with their scores. The score ranges from 0 to 100.\n\n"
            meta += "".join(f"text:\n{ins}\nscore:\n{round(s * 100)}\n\n" for ins, s in top)
            meta += ("Below is the problem.\n\nProblem:\n<INS>\n(a Korean research report from a bank research institute; the model must write a Korean summary of at most "
                     f"{self.W} space-separated words)\n\n"
                     "Generate an instruction that is different from all the instructions <INS> above, and has a higher score than all the instructions <INS> above. "
                     "The instruction should begin with <INS> and end with </INS>. The instruction should be concise, effective, and generally applicable to all problems above.")
            user = meta + f"\n\nGenerate {k} different instructions. Return them as a list under the key \"instructions\", each beginning with <INS> and ending with </INS>."
            d = asyncio.run(self.llm.call(P.SYSTEM, user, S_LIST, tag=f"opro_step{step}")).data
            for ins in d["instructions"][:k]:
                ins = re.sub(r"</?INS>", "", ins).strip()
                hist.append((ins, sc(ins)))
            print(f"[opro] step {step}: {[round(s, 3) for _, s in hist]}", flush=True)
        val = S["sets"]["val"]
        best = max(hist, key=lambda x: x[1])
        out = {"history": [{"instruction": i, "dev_score": s} for i, s in hist], "best": best[0],
               "best_val": float(np.mean([r["score"] for r in self.score_batch(best[0], val)])),
               "seed_val": float(np.mean([r["score"] for r in self.score_batch(SEED, val)])), "metric_calls": self.calls}
        self.save("opro.json", out)
        print(f"[opro] 채택 dev {best[1]:.3f}, val {out['best_val']:.3f} (seed val {out['seed_val']:.3f}), 채점 {self.calls}회", flush=True)

    def test(self):
        S = self.load("sets.json")
        ids = S["sets"]["test_has"] + S["sets"]["test_no"]
        for m in ("gepa", "opro"):
            if (self.out / f"{m}.json").exists():
                ins = self.load(f"{m}.json")["best"]
                if ins.strip() == SEED:
                    print(f"[test] {m}: 채택본이 v0 와 같아 다시 평가하지 않음", flush=True)
                    continue
                self.evaluate(f"test_{m}", ids, ins + TAIL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--method", required=True)
    a = ap.parse_args()
    getattr(Opt(load_yaml(a.config), a.config.parent), a.method)()


if __name__ == "__main__":
    main()
