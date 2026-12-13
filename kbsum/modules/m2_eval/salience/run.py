"""행동 기반 정보 중요도(Content Salience Map). Trienes et al. (Findings of ACL 2025) 의 절차를 KB 보고서에 적용한다.

  python -m kbsum.modules.m2_eval.salience.run --config module2_evaluation/configs/run_salience.yaml [--stage summarize|questions|qa|entail|rate|report|all]

논문 절차 → 여기서 한 것
  0 길이 제한 요약   10/20/50/100/200 단어, 문서·길이마다 따로 호출 (같음. 표본 수는 1, 일부 문서만 2)
  1 질문 생성       문서 5건씩 길이별 요약을 보여 주고 장르 공통 질문 생성 (같음, 프롬프트 원문)
  2 질문 군집       문장 임베딩 → UMAP → HDBSCAN(leaf), 군집 중심에 가장 가까운 질문이 대표 (임베딩만 한국어 모델로 교체, 수동 병합 없음)
  3 질의응답·주장 분해  원문에서 질문의 답을 얻고 원자 주장으로 분해 (프롬프트 지침 원문, 문서 단위로 묶어 호출)
  4 답변 가능성     요약이 함의하는 주장의 비율 (MiniCheck 대신 Claude 판정)
  + 사람 요약을 같은 방식으로 채점해 Content Salience Map 옆에 놓는다 (논문 부록 E 의 사람 요약 적용과 같은 생각)
  + 직접 평정(introspection): 질문 중요도 1~5 를 직접 물어 행동 기반 값과 비교 (프롬프트 원문)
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

from kbsum.core.config_file import load_yaml
from kbsum.modules.m2_eval.llm import ClaudeCLI, LLMError
from kbsum.modules.m2_eval.salience import prompts as P

GENRE = {
    "periodic_brief": "Monthly Korean real-estate market review reports by a bank research institute (housing prices, transactions, supply, land, commercial real estate, housing finance).",
    "issue_digest": "Korean research-institute issue reports that organize facts and trends on a financial, industrial or economic topic.",
    "issue_insight": "Korean research-institute issue reports that analyze a financial, industrial or economic topic and give implications or recommendations.",
}
TASK = ("You are a research expert in finance and the Korean economy. Imagine you are asked to summarize a research report of this genre "
        "({genre}) for a typical reader in a bank. The summary should provide enough context to stand alone, since the reader will only see your summary and no other parts of the report.")
NAME = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}
S_SUM = {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}
_Q = {"type": "array", "items": {"type": "object", "properties": {"question": {"type": "string"}, "example_answer": {"type": "string"}},
                                 "required": ["question", "example_answer"]}}
S_QGEN = {"type": "object", "properties": {f"questions_{n}_words": _Q for n in P.LENGTHS}, "required": [f"questions_{n}_words" for n in P.LENGTHS]}
S_QA = {"type": "object", "properties": {"answers": {"type": "array", "items": {"type": "object", "properties": {
    "id": {"type": "string"}, "answer": {"type": "string"}}, "required": ["id", "answer"]}}}, "required": ["answers"]}
S_CLAIM = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
    "id": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}}}, "required": ["id", "facts"]}}}, "required": ["items"]}
S_ENT = {"type": "object", "properties": {"labels": {"type": "array", "items": {"type": "object", "properties": {
    "id": {"type": "string"}, "label": {"type": "integer", "enum": [0, 1]}}, "required": ["id", "label"]}}}, "required": ["labels"]}
S_RATE = {"type": "object", "properties": {"ratings": {"type": "array", "items": {"type": "object", "properties": {
    "id": {"type": "string"}, "question": {"type": "string"}, "rationale": {"type": "string"}, "rating": {"type": "integer"}},
    "required": ["id", "question", "rationale", "rating"]}}}, "required": ["ratings"]}


def is_non_answer(a: str | None) -> bool:      # qa.py: is_non_answer (한국어 표현 추가)
    if not a:
        return True
    low = a.lower()
    return any(x in low for x in ["no answer", "no mention", "the text", "답변 없음", "답할 수 없", "언급되지 않", "언급이 없"])


async def gather(jobs, conc: int):
    sem = asyncio.Semaphore(conc)
    cost = [0.0]
    fails = []

    async def one(key, coro_fn):
        async with sem:
            try:
                r = await coro_fn()
                cost[0] += r.cost_usd
                return key, r.data
            except LLMError as e:
                fails.append((key, str(e)[:120]))
                return key, None
    out = dict(await asyncio.gather(*(one(k, f) for k, f in jobs)))
    return out, cost[0], fails


class Run:
    def __init__(self, cfg: dict, base: Path):
        rp = lambda x: Path(x) if Path(x).is_absolute() else (base / x).resolve()
        self.out = rp(cfg["out"])
        self.out.mkdir(parents=True, exist_ok=True)
        recs = {r["report_id"]: r for r in json.loads(rp(cfg["dataset"]).read_text(encoding="utf-8"))}
        prof = {r["report_id"]: r for r in csv.DictReader(rp(cfg["profile"]).open(encoding="utf-8-sig"))}
        self.docs = [{"id": i, "type": prof[i]["summary_type"], "text": recs[i]["body_text"], "human": recs[i]["summary_text"],
                      "title": recs[i]["title"]} for i in map(str, cfg["ids"])]
        self.cfg = cfg
        mk = lambda m: ClaudeCLI(model=m, cache_dir=self.out / "cache", timeout_s=int(cfg.get("timeout_s", 600)))
        self.m_sum, self.m_q, self.m_qa, self.m_nli = mk(cfg.get("summarizer", "opus")), mk(cfg.get("question_model", "opus")), \
            mk(cfg.get("qa_model", "sonnet")), mk(cfg.get("nli_model", "haiku"))
        self.conc = int(cfg.get("concurrency", 4))
        self.repeat_ids = set(map(str, cfg.get("repeat_ids", [])))
        self.log = []

    def save(self, name: str, obj) -> None:
        (self.out / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    def load(self, name: str):
        return json.loads((self.out / name).read_text(encoding="utf-8"))

    def note(self, stage: str, cost: float, fails: list) -> None:
        print(f"[{stage}] 비용 ${cost:.2f}, 실패 {len(fails)} {fails[:3]}", flush=True)

    # 0 ── 길이 제한 요약
    def summarize(self) -> None:
        jobs = []
        for d in self.docs:
            for rep in ([0, 1] if d["id"] in self.repeat_ids else [0]):
                for n in P.LENGTHS:
                    user = P.SUMMARIZE.format(text=d["text"], length_target=n) + P.KOREAN
                    jobs.append(((d["id"], rep, n), lambda u=user, t=f"sum_{d['id']}_{n}_r{rep}": self.m_sum.call(P.SYSTEM, u, S_SUM, tag=t)))
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        out = defaultdict(dict)
        for (i, rep, n), v in res.items():
            out[f"{i}|{rep}"][str(n)] = (v or {}).get("summary")
        self.save("summaries.json", out)
        self.note("summarize", cost, fails)

    # 1, 2 ── 질문 생성과 군집
    def questions(self) -> None:
        S = self.load("summaries.json")
        jobs = []
        for t in GENRE:
            ds = [d for d in self.docs if d["type"] == t and all(S.get(f"{d['id']}|0", {}).get(str(n)) for n in P.LENGTHS)]
            for b in range(0, len(ds), 5):
                body = ""
                for j, d in enumerate(ds[b:b + 5], 1):
                    body += f"\n## Document {j}\n\n" + "".join(f"### Summary {n} words\n{S[d['id'] + '|0'][str(n)]}\n\n" for n in P.LENGTHS)
                user = P.QGEN_HEAD + body + P.QGEN_TAIL.format(genre=GENRE[t]) + P.KOREAN
                jobs.append(((t, b), lambda u=user, tg=f"qgen_{t}_{b}": self.m_q.call(P.SYSTEM, u, S_QGEN, tag=tg)))
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        self.note("questions", cost, fails)
        raw = defaultdict(list)
        for (t, b), v in res.items():
            for n in P.LENGTHS:
                for q in (v or {}).get(f"questions_{n}_words", []):
                    raw[t].append({"question": q["question"], "example_answer": q["example_answer"], "length": n})
        self.save("questions_raw.json", raw)
        from sentence_transformers import SentenceTransformer
        import umap
        from sklearn.cluster import HDBSCAN
        enc = SentenceTransformer(self.cfg.get("encoder", "nlpai-lab/KURE-v1"), device=self.cfg.get("device", "cpu"))
        final = {}
        for t, qs in raw.items():
            Z = enc.encode([q["question"] for q in qs], normalize_embeddings=True, show_progress_bar=False)
            Y = umap.UMAP(n_neighbors=min(15, len(qs) - 1), n_components=5, min_dist=0.0, metric="cosine", n_jobs=1, random_state=42).fit_transform(Z)   # 공식 노트북 20-qgen 의 값
            lab = HDBSCAN(min_cluster_size=int(self.cfg.get("min_cluster_size", 4)), cluster_selection_method="leaf").fit_predict(Y)
            cl = []
            for c in sorted(set(lab) - {-1}):
                idx = np.where(lab == c)[0]
                mu = Z[idx].mean(0)
                rep = idx[int(np.argmax(Z[idx] @ mu))]
                cl.append({"id": f"Q{len(cl) + 1}", "question": qs[rep]["question"], "example_answer": qs[rep]["example_answer"], "size": int(len(idx)),
                           "first_length": float(st.mean(qs[i]["length"] for i in idx)), "members": [qs[i]["question"] for i in idx]})
            final[t] = cl
            print(f"[questions] {NAME[t]}: 원 질문 {len(qs)}개 → 군집 {len(cl)}개, 잡음 {int((lab == -1).sum())}개", flush=True)
        self.save("questions.json", final)

    # 3 ── 질의응답과 주장 분해
    def qa(self) -> None:
        Q = self.load("questions.json")
        jobs = []
        for d in self.docs:
            ql = "\n".join(f"[{q['id']}] {q['question']}" for q in Q[d["type"]])
            user = P.QA_BATCH.format(text=d["text"], questions=ql) + P.KOREAN
            jobs.append((d["id"], lambda u=user, t=f"qa_{d['id']}": self.m_qa.call(P.SYSTEM, u, S_QA, tag=t)))
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        self.note("qa", cost, fails)
        ans = {i: {a["id"].strip("[]"): a["answer"] for a in (v or {}).get("answers", [])} for i, v in res.items()}
        self.save("answers.json", ans)
        jobs = []
        for i, a in ans.items():
            items = "\n\n".join(f"[{q}] {t}" for q, t in a.items() if not is_non_answer(t))
            if items:
                user = P.CLAIM_BATCH.format(items=items) + P.KOREAN
                jobs.append((i, lambda u=user, t=f"claim_{i}": self.m_qa.call(P.SYSTEM, u, S_CLAIM, tag=t)))
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        self.note("claims", cost, fails)
        claims = {i: {x["id"].strip("[]"): [f for f in x["facts"] if f.strip()] for x in (v or {}).get("items", [])} for i, v in res.items()}
        self.save("claims.json", claims)

    # 4 ── 답변 가능성 (요약이 함의하는 주장의 비율)
    def entail(self) -> None:
        S, C = self.load("summaries.json"), self.load("claims.json")
        jobs, index = [], {}
        for d in self.docs:
            cl = [(q, k, f) for q, fs in C.get(d["id"], {}).items() for k, f in enumerate(fs)]
            if not cl:
                continue
            index[d["id"]] = cl
            ctext = "\n".join(f"[{j}] {f}" for j, (_, _, f) in enumerate(cl))
            targets = {f"r0_{n}": S.get(f"{d['id']}|0", {}).get(str(n)) for n in P.LENGTHS}
            if d["id"] in self.repeat_ids:
                targets.update({f"r1_{n}": S.get(f"{d['id']}|1", {}).get(str(n)) for n in P.LENGTHS})
            targets["human"] = d["human"]
            for name, text in targets.items():
                if text:
                    user = P.ENTAIL_BATCH.format(summary=text, claims=ctext)
                    jobs.append(((d["id"], name), lambda u=user, t=f"ent_{d['id']}_{name}": self.m_nli.call(P.SYSTEM, u, S_ENT, tag=t)))
        res, cost, fails = asyncio.run(gather(jobs, max(self.conc, 6)))
        self.note("entail", cost, fails)
        out = defaultdict(dict)
        for (i, name), v in res.items():
            lab = {int(str(x["id"]).strip("[]")): x["label"] for x in (v or {}).get("labels", []) if str(x["id"]).strip("[]").isdigit()}
            out[i][name] = [lab.get(j) for j in range(len(index[i]))]
        self.save("entail.json", {"index": {i: [(q, k) for q, k, _ in cl] for i, cl in index.items()}, "labels": out})

    # 직접 평정 (introspection)
    def rate(self) -> None:
        Q = self.load("questions.json")
        jobs = []
        for t, qs in Q.items():
            for rep in range(int(self.cfg.get("rating_repeats", 3))):
                order = qs[:]
                random.Random(rep).shuffle(order)
                ql = "\n".join(f"{j + 1}. {q['question']}" for j, q in enumerate(order))
                user = P.RANKING.format(task=TASK.format(genre=GENRE[t]), questions=ql,
                                        length_constraint="Remember that space in the summary is limited, so not everything can be included, and you CANNOT rate all questions as 5.")
                jobs.append(((t, rep, tuple(q["id"] for q in order)),
                             lambda u=user, tg=f"rate_{t}_{rep}": self.m_sum.call(P.SYSTEM, u + '\n\nReturn the list under the key "ratings".', S_RATE, tag=tg)))
        res, cost, fails = asyncio.run(gather(jobs, self.conc))
        self.note("rate", cost, fails)
        out = defaultdict(lambda: defaultdict(dict))
        for (t, rep, order), v in res.items():
            for x in (v or {}).get("ratings", []):
                j = int("".join(c for c in str(x["id"]) if c.isdigit()) or 0) - 1
                if 0 <= j < len(order):
                    out[t][str(rep)][order[j]] = x["rating"]
        self.save("ratings.json", out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--stage", default="all")
    a = ap.parse_args()
    r = Run(load_yaml(a.config), a.config.parent)
    stages = ["summarize", "questions", "qa", "entail", "rate"] if a.stage == "all" else [a.stage]
    for s in stages:
        getattr(r, s)()


if __name__ == "__main__":
    main()
