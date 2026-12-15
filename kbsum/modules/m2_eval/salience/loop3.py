"""루프 엔지니어링 세 방법(GEPA, MIPROv2, ACE)을 같은 문서, 같은 평가로 실행한다. 모든 호출 opus (claude CLI).

  python -m kbsum.modules.m2_eval.salience.loop3 --config ../07loop_engineering/run_loop3.yaml --stage prep,base,gepa,mipro,ace,final,report

공식 구현을 그대로 쓴다.
  GEPA     pip 패키지 gepa 의 gepa.optimize
  MIPROv2  pip 패키지 dspy 의 dspy.teleprompt.MIPROv2
  ACE      github.com/ace-agent/ace (Apache-2.0) 의 Generator, Reflector, Curator, 프롬프트, 메모장 병합(playbook_utils)
직접 쓴 것은 (1) 평가 함수와 피드백 글, (2) claude CLI 를 OpenAI 호환 주소로 내보내는 중계 서버, (3) ACE 의 학습 순환(공식 순환은 정답 일치 여부만 피드백으로 써서 바꿈)이다.

점수(문서 1건) = (0.5 × 질문별 일치도 + 0.5 × 형식 일치도) × 길이 벌점
  질문별 일치도 = 1 − 평균 |담당자 요약이 질문의 답을 담은 비율 − 생성 요약이 담은 비율|
  형식 일치도   = 1 − min(1, 형식 거리)      (소제목 라벨, 수치 밀도, 명사형 종결, 항목 수)
"""
from __future__ import annotations

import argparse, asyncio, hashlib, json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import yaml

from kbsum.modules.m2_eval.salience import gepa_author as G
from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.report import doc_q
from kbsum.modules.m2_eval.salience.run import GENRE, S_ENT, S_SUM

TASK = "다음 보고서를 요약해 주세요. {W}어절 이내로 작성해 주세요."
WRAP = "\n\nReturn your full answer as a single string under the key \"response\"."
sha = lambda s: hashlib.sha1(s.encode()).hexdigest()[:10]


class Ctx:
    def __init__(self, cfg_path):
        p = Path(cfg_path).resolve(); self.cfg = c = yaml.safe_load(p.read_text(encoding="utf-8")); self.base = p.parent
        self.R = G.Run(c, p.parent, c.get("init_group", c["group"]))
        if c.get("init_group"):      # 새 그룹: 결과 폴더, 질문, 길이 상한을 설정값으로 바꾼다
            self.R.g = c["group"]; self.R.out = (p.parent / c["out"]).resolve() / c["group"]; self.R.out.mkdir(parents=True, exist_ok=True)
        if c.get("questions"): self.R.Q = json.loads((p.parent / c["questions"]).read_text(encoding="utf-8"))
        if c.get("W"): self.R.W = int(c["W"])
        self.out = self.R.out; self.W = self.R.W; self.genre = c.get("genre") or GENRE[G.QTYPE[c["group"]]]
        self.report_dir = (p.parent / c.get("report_dir", ".")).resolve()
        self.ids = c["train"] + c["val"] + c["test"]
        self.lock = threading.Lock(); self.calls = {}

    save = lambda self, n, o: (self.out / n).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    load = lambda self, n: json.loads((self.out / n).read_text(encoding="utf-8"))
    has = lambda self, n: (self.out / n).exists()

    def llm(self, system, user, schema, tag):
        return asyncio.run(self.R.llm.call(system, user, schema, tag=tag)).data

    def text(self, prompt, tag):      # 자유 글 응답
        return self.llm(P.SYSTEM, prompt + WRAP, G.S_TEXT, tag + "_" + sha(prompt))["response"]

    def count(self, k):
        with self.lock: self.calls[k] = self.calls.get(k, 0) + 1

    # ── 평가: 요약 1건을 담당자 요약과 비교
    def score(self, i, summ, who="eval"):
        C, H = self.load("claims.json")[i], self.load("human.json")[i]
        ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C))
        ent = self.llm(P.SYSTEM, P.ENTAIL_BATCH.format(summary=summ, claims=ctext), S_ENT, f"ent3_{i}_{sha(summ)}"); self.count(who)
        lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent["labels"] if str(x["id"]).strip("[]").isdigit()}
        dq = doc_q([(q, k) for k, (q, _) in enumerate(C)], [lab.get(j) for j in range(len(C))])
        r = {"id": i, "summary": summ, "words": len(summ.split()), "by_q": dq, "style": self.R.style(i, summ)}
        qs = [q for q in H["by_q"] if q in dq]
        r["gap"] = {q: dq[q] - H["by_q"][q] for q in qs}
        r["closeness"] = 1 - float(np.mean([abs(v) for v in r["gap"].values()])) if qs else 0.0
        r["style_dist"] = float(np.mean([abs(r["style"][k] - H["style"][k]) / s for k, (_, s) in G.STYLE.items()]))
        r["len_pen"] = min(1.0, 1.1 * self.W / max(1, r["words"]))
        r["score"] = (0.5 * r["closeness"] + 0.5 * (1 - min(1.0, r["style_dist"]))) * r["len_pen"]
        r["human_by_q"], r["human_style"], r["human_words"] = H["by_q"], H["style"], H["words"]
        return r

    def summarize(self, instr, i, who="gen"):     # 지시문 + 본문 → 요약
        user = (instr + G.TAIL).replace("{W}", str(self.W)).replace("{text}", self.R.recs[i]["body_text"]); self.count(who)
        return self.llm(P.SYSTEM, user, S_SUM, f"sum3_{sha(instr)}_{i}")["summary"]

    def feedback(self, r):
        return self.R.feedback(r)

    # ── 준비
    def prep(self):
        c = self.cfg; allc = json.loads((self.base / c["claims_from"]).read_text(encoding="utf-8")) if c.get("claims_from") else {}
        if self.has("claims.json"): allc = {**allc, **self.load("claims.json")}
        for i in self.ids:
            if i not in allc: allc[i] = self.make_claims(i); print(f"[prep] 문서 {i} 정답 사실 {len(allc[i])}개", flush=True)
        self.save("claims.json", {i: allc[i] for i in self.ids}); self.save("sets.json", {k: c[k] for k in ("train", "val", "test")})
        H = {}
        for i in self.ids:
            summ = self.R.recs[i]["summary_text"]; C = allc[i]
            ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C))
            ent = self.llm(P.SYSTEM, P.ENTAIL_BATCH.format(summary=summ, claims=ctext), S_ENT, f"ent3_h_{i}")
            lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent["labels"] if str(x["id"]).strip("[]").isdigit()}
            H[i] = {"id": i, "words": len(summ.split()), "by_q": doc_q([(q, k) for k, (q, _) in enumerate(C)], [lab.get(j) for j in range(len(C))]), "style": self.R.style(i, summ)}
        self.save("human.json", H)
        print(f"[prep] 문서 {len(self.ids)}건, 길이 상한 {self.W}어절, 질문 {len(self.R.Q)}개, 담당자 요약 어절 {[H[i]['words'] for i in self.ids]}", flush=True)

    def base_(self):
        self.save("base.json", {"instruction": G.SEED})
        print("[base]", {i: round(self.score(i, self.summarize(G.SEED, i))["score"], 3) for i in self.ids}, flush=True)

    # ── GEPA (공식 패키지)
    def gepa(self):
        import gepa
        from gepa.core.adapter import EvaluationBatch, GEPAAdapter
        me, log = self, []

        class Adapter(GEPAAdapter):
            def evaluate(self, batch, candidate, capture_traces=False):
                ins = candidate["summary_instruction"]; rs = [me.score(i, me.summarize(ins, i, "gepa_gen"), "gepa_eval") for i in batch]
                log.append({"ids": list(batch), "mean": float(np.mean([r["score"] for r in rs])), "instr": sha(ins)}); me.save("gepa_log.json", log)
                return EvaluationBatch(outputs=[r["summary"] for r in rs], scores=[r["score"] for r in rs], trajectories=rs if capture_traces else None)

            def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
                recs = [{"Inputs": {"report_genre": me.genre}, "Generated Outputs": r["summary"], "Feedback": me.feedback(r)} for r in eval_batch.trajectories]
                return {c: recs for c in components_to_update}

        def reflection_lm(prompt):
            me.count("gepa_reflect"); return me.text(prompt if isinstance(prompt, str) else "\n\n".join(m["content"] for m in prompt), "gepa_reflect")

        S = self.load("sets.json")
        res = gepa.optimize(seed_candidate={"summary_instruction": G.SEED}, trainset=S["train"], valset=S["val"], adapter=Adapter(), reflection_lm=reflection_lm,
                            reflection_minibatch_size=3, candidate_selection_strategy="pareto", max_metric_calls=int(self.cfg["gepa_metric_calls"]),
                            run_dir=str(self.out / "gepa_run"), seed=0, display_progress_bar=False)
        cands = [c["summary_instruction"] for c in res.candidates]
        self.save("gepa.json", {"candidates": cands, "val_scores": [float(x) for x in res.val_aggregate_scores], "best_idx": int(res.best_idx), "calls": dict(self.calls)})
        print(f"[gepa] 후보 {len(cands)}개, 검증 {[round(float(x), 3) for x in res.val_aggregate_scores]}, 채택 {res.best_idx}, 길이 {[len(c) for c in cands]}자", flush=True)

    # ── claude CLI 를 OpenAI 호환 주소로 내보내는 중계 서버 (DSPy, ACE 공식 코드가 붙는 곳)
    def serve(self):
        me = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                parts = []
                resp_api = self.path.rstrip("/").endswith("/responses")      # DSPy 3.5 는 Responses API, ACE 는 Chat Completions 로 부른다
                msgs = body.get("messages") or body.get("input") or []
                if isinstance(msgs, str): msgs = [{"role": "user", "content": msgs}]
                if body.get("instructions"): msgs = [{"role": "system", "content": body["instructions"]}] + list(msgs)
                for m in msgs:
                    c = m.get("content"); c = c if isinstance(c, str) else "\n".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))
                    parts.append(f"[{m.get('role', 'user')}]\n{c}")
                prompt = "\n\n".join(parts)
                if not prompt.strip():      # 빈 요청은 모델로 보내지 않는다
                    b = json.dumps({"error": {"message": "empty prompt", "type": "invalid_request_error"}}).encode(); self.send_response(400); self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
                me.count("srv_" + self.headers.get("X-Role", "call"))
                try:
                    out = me.text(prompt, "srv_" + sha(json.dumps([body.get("temperature"), body.get("n"), body.get("rollout_id")], default=str)))
                    res = {"id": "x", "object": "chat.completion", "created": 0, "model": body.get("model", "opus"),
                           "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": out}}],
                           "usage": {"prompt_tokens": len(prompt) // 2, "completion_tokens": len(out) // 2, "total_tokens": (len(prompt) + len(out)) // 2}}
                    if resp_api:
                        res = {"id": "resp_x", "object": "response", "created_at": 0, "status": "completed", "model": body.get("model", "opus"),
                               "output": [{"type": "message", "id": "msg_x", "status": "completed", "role": "assistant", "content": [{"type": "output_text", "text": out, "annotations": []}]}],
                               "usage": {"input_tokens": len(prompt) // 2, "output_tokens": len(out) // 2, "total_tokens": (len(prompt) + len(out)) // 2}}
                    code = 200
                except Exception as e:      # noqa: BLE001
                    res, code = {"error": {"message": str(e)[:300], "type": "server_error"}}, 500
                b = json.dumps(res, ensure_ascii=False).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{srv.server_address[1]}/v1"

    # ── MIPROv2 (공식 패키지 dspy)
    def _dspy(self):
        import dspy

        class Summ(dspy.Signature):
            __doc__ = G.SEED
            report: str = dspy.InputField(desc="보고서 본문")
            max_words: int = dspy.InputField(desc="요약 길이 상한 (어절)")
            summary: str = dspy.OutputField(desc="요약문")
        ex = lambda i: dspy.Example(id=i, report=self.R.recs[i]["body_text"], max_words=self.W, summary=self.R.recs[i]["summary_text"]).with_inputs("report", "max_words")
        return dspy, Summ, ex

    def mipro(self):
        dspy, Summ, ex = self._dspy(); c = self.cfg["mipro"]; S = self.load("sets.json")
        lm = dspy.LM("openai/kb-opus", api_base=self.serve(), api_key="local", cache=False, max_tokens=4000, num_retries=1)
        dspy.configure(lm=lm)
        hist = []

        def metric(example, pred, trace=None):
            r = self.score(example.id, pred.summary or "", "mipro_eval"); hist.append({"id": example.id, "score": r["score"]}); self.save("mipro_log.json", hist)
            return r["score"] >= 0.5 if trace is not None else r["score"]

        from dspy.teleprompt import MIPROv2
        tp = MIPROv2(metric=metric, prompt_model=lm, task_model=lm, auto=None, num_candidates=c["num_candidates"], max_bootstrapped_demos=c["max_bootstrapped_demos"],
                     max_labeled_demos=c["max_labeled_demos"], num_threads=self.R.conc, seed=0, verbose=False)
        prog = tp.compile(dspy.Predict(Summ), trainset=[ex(i) for i in S["train"]], valset=[ex(i) for i in S["val"]], num_trials=c["num_trials"],
                          max_bootstrapped_demos=c["max_bootstrapped_demos"], max_labeled_demos=c["max_labeled_demos"], minibatch=False, requires_permission_to_run=False)
        prog.save(str(self.out / "mipro_program.json"))
        demos = [{"id": getattr(d, "id", None) or d.get("id"), "augmented": bool(d.get("augmented")), "summary_chars": len(d.get("summary") or "")} for d in prog.demos]
        self.save("mipro.json", {"instruction": prog.signature.instructions, "demos": demos, "n_metric": len(hist), "calls": dict(self.calls),
                                 "trial_scores": [float(getattr(p, "score", float("nan"))) for p in getattr(prog, "candidate_programs", [])] if hasattr(prog, "candidate_programs") else []})
        print(f"[mipro] 지시문 {len(prog.signature.instructions)}자, 예시 {demos}, 채점 {len(hist)}회", flush=True)

    def mipro_summarize(self, i):
        dspy, Summ, ex = self._dspy()
        if not getattr(self, "_mp", None):
            lm = dspy.LM("openai/kb-opus", api_base=self.serve(), api_key="local", cache=False, max_tokens=4000, num_retries=1); dspy.configure(lm=lm)
            self._mp = dspy.Predict(Summ); self._mp.load(str(self.out / "mipro_program.json"))
        return self._mp(report=self.R.recs[i]["body_text"], max_words=self.W).summary

    # ── ACE (공식 코드의 Generator, Reflector, Curator, 프롬프트, 메모장 병합)
    def _ace(self):
        src = str((self.base / self.cfg["ace_src"]).resolve())
        if src not in sys.path: sys.path.insert(0, src)
        from openai import OpenAI
        from ace.core.generator import Generator
        from ace.core.reflector import Reflector
        from ace.core.curator import Curator
        import playbook_utils as PU
        from utils import extract_answer
        if not getattr(self, "_cli", None): self._cli = OpenAI(base_url=self.serve(), api_key="local", timeout=1200, max_retries=1)
        mk = lambda K: K(self._cli, "local", "kb-opus", 4096)
        return mk(Generator), mk(Reflector), mk(Curator), PU, extract_answer

    EMPTY = "## STRATEGIES & INSIGHTS\n\n## FORMULAS & CALCULATIONS\n\n## CODE SNIPPETS & TEMPLATES\n\n## COMMON MISTAKES TO AVOID\n\n## PROBLEM-SOLVING HEURISTICS\n\n## CONTEXT CLUES & INDICATORS\n\n## OTHERS"

    def ace_generate(self, gen, extract, pb, i, tag):
        q = TASK.replace("{W}", str(self.W)) + " 요약문 전체를 final_answer 에 넣으세요."
        resp, used, _ = gen.generate(question=q, playbook=pb, context=self.R.recs[i]["body_text"], reflection="(empty)", use_json_mode=False, call_id=tag)
        try:
            ans = json.loads(resp[resp.find("{"):resp.rfind("}") + 1])["final_answer"]
        except Exception:      # noqa: BLE001
            ans = extract(resp)
        return str(ans), used, resp

    def ace(self):
        gen, ref, cur, PU, extract = self._ace(); c = self.cfg["ace"]; S = self.load("sets.json")
        pb, nid, hist, step, total = self.EMPTY, 1, [], 0, len(S["train"]) * c["epochs"]
        for ep in range(c["epochs"]):
            for i in S["train"]:
                step += 1
                summ, used, resp = self.ace_generate(gen, extract, pb, i, f"train_gen_{ep}_{i}")
                r = self.score(i, summ, "ace_eval"); fb = self.feedback(r)
                bullets = PU.extract_playbook_bullets(pb, used) if used else "(no bullets used)"
                q = TASK.replace("{W}", str(self.W))
                refl, tags, _ = ref.reflect(question=q, reasoning_trace=resp, predicted_answer=summ, ground_truth=self.R.recs[i]["summary_text"],
                                            environment_feedback=fb, bullets_used=bullets, use_ground_truth=True, use_json_mode=False, call_id=f"train_reflect_{ep}_{i}")
                if tags: pb = PU.update_bullet_counts(pb, tags)
                before = pb
                pb, nid, ops, _ = cur.curate(current_playbook=pb, recent_reflection=refl, question_context=q, current_step=step, total_samples=total,
                                             token_budget=c["token_budget"], playbook_stats=PU.get_playbook_stats(pb), use_ground_truth=True, use_json_mode=False,
                                             call_id=f"train_curate_{ep}_{i}", next_global_id=nid)
                hist.append({"step": step, "epoch": ep, "id": i, "score": r["score"], "closeness": r["closeness"], "style_dist": r["style_dist"], "words": r["words"],
                             "bullets_used": used, "tags": tags, "ops": ops, "playbook_chars": len(pb), "playbook_before_chars": len(before)})
                self.save("ace.json", {"playbook": pb, "history": hist}); (self.out / "ace_playbook.md").write_text(pb, encoding="utf-8")
                print(f"[ace] {step}/{total} 문서 {i} 점수 {r['score']:.3f}, 추가·수정 {len(ops)}개, 메모장 {len(pb)}자", flush=True)

    # ── 같은 문서로 최종 비교
    def make_claims(self, i):      # 문서 1건의 정답 사실: 질문에 본문으로 답하고, 답을 사실 단위로 나눈다
        from kbsum.modules.m2_eval.salience.run import S_CLAIM, S_QA, is_non_answer
        ql = "\n".join(f"[{q['id']}] {q['question']}" for q in self.R.Q); g = self.cfg["group"]
        ans = self.llm(P.SYSTEM, P.QA_BATCH.format(text=self.R.recs[i]["body_text"], questions=ql) + P.KOREAN, S_QA, f"qa_{g}_{i}" if self.cfg.get("init_group") else f"qa_{i}")
        items = "\n\n".join(f"[{a['id'].strip('[]')}] {a['answer']}" for a in ans["answers"] if not is_non_answer(a["answer"]))
        cl = self.llm(P.SYSTEM, P.CLAIM_BATCH.format(items=items) + P.KOREAN, S_CLAIM, f"claim_{g}_{i}" if self.cfg.get("init_group") else f"claim_{i}")
        return [(x["id"].strip("[]"), f) for x in cl["items"] for f in x["facts"] if f.strip()]

    def extra(self):      # 시험 문서를 더 넣어 같은 조건으로 채점한다 (설정의 test_extra)
        ids = [str(i) for i in self.cfg.get("test_extra", [])]; allc = json.loads((self.base / self.cfg["claims_from"]).read_text(encoding="utf-8")) if self.cfg.get("claims_from") else {}
        C, H = self.load("claims.json"), self.load("human.json")
        for i in ids:
            if i in H: continue
            if i not in allc: allc[i] = self.make_claims(i)
            C[i] = allc[i]; summ = self.R.recs[i]["summary_text"]; ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C[i]))
            ent = self.llm(P.SYSTEM, P.ENTAIL_BATCH.format(summary=summ, claims=ctext), S_ENT, f"ent3_h_{i}")
            lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent["labels"] if str(x["id"]).strip("[]").isdigit()}
            H[i] = {"id": i, "words": len(summ.split()), "by_q": doc_q([(q, k) for k, (q, _) in enumerate(C[i])], [lab.get(j) for j in range(len(C[i]))]), "style": self.R.style(i, summ)}
            self.save("claims.json", C); self.save("human.json", H)
        self.final(ids=ids, fname="final_extra.json")

    def final(self, ids=None, fname="final.json"):
        S = self.load("sets.json"); ids = ids or (S["train"] + S["test"]); rows = {}
        H = self.load("human.json")
        conds = {"처음 지시문": lambda i: self.summarize(G.SEED, i)}
        if self.has("gepa.json"):
            g = self.load("gepa.json"); ins = g["candidates"][g["best_idx"]]; conds["GEPA"] = lambda i: self.summarize(ins, i)
        if self.has("mipro_program.json"): conds["MIPROv2"] = self.mipro_summarize
        if self.has("ace.json"):
            gen, _, _, _, extract = self._ace(); pb = self.load("ace.json")["playbook"]
            conds["ACE"] = lambda i: self.ace_generate(gen, extract, pb, i, f"test_gen_{i}")[0]
        for name, fn in conds.items():
            rows[name] = [{k: v for k, v in self.score(i, fn(i), "final").items() if not k.startswith("human_")} for i in ids]
            print(f"[final] {name}: " + ", ".join(f"{r['id']} {r['score']:.3f}" for r in rows[name]), flush=True)
        self.save(fname, {"ids": ids, "train": [i for i in ids if i in S["train"]], "test": [i for i in ids if i not in S["train"]], "rows": rows, "human": {i: H[i] for i in ids}})


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", required=True); ap.add_argument("--stage", required=True); a = ap.parse_args()
    c = Ctx(a.config)
    for s in a.stage.split(","):
        if s == "report":
            from kbsum.modules.m2_eval.salience import loop3_report; loop3_report.write(c)
        else:
            getattr(c, {"base": "base_"}.get(s, s))()


if __name__ == "__main__":
    main()
