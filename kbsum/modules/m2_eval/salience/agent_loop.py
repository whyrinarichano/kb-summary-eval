"""요약 에이전트 + 루프 엔지니어링 실험. 모든 호출은 한 모델(opus)로 한다.

  python -m kbsum.modules.m2_eval.salience.agent_loop --config module4_loop_engineering/configs/run_agent_loop.yaml --stage select|qa|loop|test|report|all

  select  개발 9건(요약 있음, 유형별 3) · 시험 12건(요약 있음, 유형별 4) · 시험 12건(요약 없음) 선정, 요약 없는 문서의 유형 판별
  qa      유형 공통 질문(salience/questions.json)으로 원문에서 답 추출 → 원자 주장 분해
  loop    개발 셋에서 v0(간단한 프롬프트) 평가 → 원인 진단 → 프롬프트 재작성 → 재평가 (rounds 회)
  test    시험 셋(개발에 쓰지 않은 문서)에서 v0 · 채택본 · 작성자 요약 평가
  report  짝 비교 검정과 표

평가 지표
  답변 가능성(Trienes et al. 2025): 유형 공통 질문의 답 주장 중 요약이 함의하는 비율
  정합성 · 커버리지 · 간결성 · 쏠림(기존 m2 평가, eval_one)
길이는 모든 버전에서 같은 상한(max_words 어절)으로 고정한다. 진단기는 길이 상한과 {text} 를 바꿀 수 없다.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
from pathlib import Path

import numpy as np

from kbsum.core.config_file import load_yaml
from kbsum.modules.m2_eval import run as E
from kbsum.modules.m2_eval.llm import ClaudeCLI
from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.report import doc_q
from kbsum.modules.m2_eval.salience.run import GENRE, NAME, S_CLAIM, S_ENT, S_QA, S_SUM, gather, is_non_answer

V0 = "다음 보고서를 요약해 주세요. {max_words}어절 이내로 작성해 주세요.\n\n## 보고서\n{text}"
S_TYPE = {"type": "object", "properties": {"type": {"type": "string", "enum": list(GENRE)}, "reason": {"type": "string"}}, "required": ["type", "reason"]}
TYPE_PROMPT = """다음 보고서의 유형을 하나 고르세요.
- periodic_brief: 매달·매분기 같은 틀로 시장 지표(가격, 거래, 공급, 금융 등)를 부문별로 점검하는 정기 시황 보고서
- issue_digest: 특정 주제의 사실, 동향, 제도 내용을 정리해 전달하는 것이 중심인 이슈 보고서
- issue_insight: 특정 주제를 분석하고 시사점이나 대응 방향을 제언하는 것이 중심인 이슈 보고서

제목: {title}

## 보고서
{text}"""
S_DIAG = {"type": "object", "properties": {
    "symptoms": {"type": "array", "items": {"type": "string"}},
    "root_causes": {"type": "array", "items": {"type": "object", "properties": {
        "cause": {"type": "string"}, "evidence": {"type": "string"}, "fix": {"type": "string"}}, "required": ["cause", "evidence", "fix"]}},
    "new_prompt": {"type": "string"}}, "required": ["symptoms", "root_causes", "new_prompt"]}
DIAG = """당신은 요약 에이전트의 평가 결과에서 근본 원인을 찾아 프롬프트를 고치는 엔지니어입니다.

## 현재 프롬프트
```
{prompt}
```

## 평가 방법
- 답변 가능성: 유형별 "요약이 답해야 하는 질문"의 답(원문에서 추출한 원자 주장) 중 요약이 담은 비율. 질문은 위에서 아래로 중요한 순서(길이를 줄여도 남는 순서)입니다.
- 정합성: 요약의 사실 중 본문이 뒷받침하는 비율. 커버리지: 본문 핵심 사실 중 요약이 담은 비율. 간결성: 요약 문장 중 핵심 사실을 담은 비율.

## 개발 셋 결과 (문서 {n}건)
{table}

## 요약 예시 (유형별 1건)
{examples}

## 할 일
1. 증상을 수치로 적으세요.
2. 증상마다 프롬프트의 어떤 구조적 결함이 원인인지 진단하세요. 특정 문서에만 맞는 문장 덧붙이기는 금지합니다. 모든 보고서에 적용되는 원인만 적으세요.
3. 원인을 고친 새 프롬프트 전문을 쓰세요.

제약
- 새 프롬프트에는 `{{text}}` 가 정확히 한 번 들어가야 합니다 (보고서 본문 자리).
- 길이 상한 "{max_words}어절 이내" 는 그대로 유지합니다. 더 길게 쓰도록 바꿀 수 없습니다.
- 보고서 유형은 주어지지 않습니다. 유형별로 다르게 써야 한다면 프롬프트 안에서 유형을 판별하도록 지시하세요.
- 본문에 없는 내용을 쓰게 만들면 안 됩니다."""


class Loop:
    def __init__(self, cfg: dict, base: Path):
        rp = lambda x: Path(x) if Path(x).is_absolute() else (base / x).resolve()
        self.cfg, self.out = cfg, rp(cfg["out"])
        self.out.mkdir(parents=True, exist_ok=True)
        self.recs = {r["report_id"]: r for r in json.loads(rp(cfg["dataset"]).read_text(encoding="utf-8"))}
        self.prof = {r["report_id"]: r for r in csv.DictReader(rp(cfg["profile"]).open(encoding="utf-8-sig"))}
        self.sal = rp(cfg["salience"])
        self.Q = json.loads((self.sal / "questions.json").read_text(encoding="utf-8"))
        order = json.loads((self.sal / "salience.json").read_text(encoding="utf-8"))
        self.rank = {t: [r["id"] for r in d["rows"]] for t, d in order.items()}          # 중요한 순서
        self.sal_ids = [str(i) for i in load_yaml(rp(cfg["salience_config"]))["ids"]]
        self.llm = ClaudeCLI(model=cfg.get("model", "opus"), cache_dir=self.out / "cache", timeout_s=int(cfg.get("timeout_s", 900)))
        self.conc, self.W = int(cfg.get("concurrency", 3)), int(cfg.get("max_words", 300))

    def save(self, name, obj):
        (self.out / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    def load(self, name):
        return json.loads((self.out / name).read_text(encoding="utf-8"))

    def go(self, stage, jobs, conc=None):
        res, cost, fails = asyncio.run(gather(jobs, conc or self.conc))
        print(f"[{stage}] 호출 {len(jobs)}, 비용 ${cost:.2f}, 실패 {len(fails)} {fails[:2]}", flush=True)
        if fails:
            raise SystemExit(f"{stage}: 실패 {len(fails)}건. 다시 실행하면 캐시에서 이어서 합니다.")
        return res

    # ── 선정
    def select(self):
        sets = {"dev": [], "test_has": [], "test_no": []}
        types = {}
        for t in GENRE:
            v = [i for i in self.sal_ids if self.prof[i]["summary_type"] == t]
            sets["dev"] += v[:3]
            sets["test_has"] += v[3:7]
            types.update({i: t for i in v[:7]})
        no = sorted(i for i, r in self.recs.items() if not (r.get("summary_text") or "").strip() and 3000 <= len(r.get("body_text") or "") <= 15000)
        sets["test_no"] = random.Random(int(self.cfg.get("seed", 0))).sample(no, int(self.cfg.get("n_no_summary", 12)))
        jobs = [(i, lambda u=TYPE_PROMPT.format(title=self.recs[i]["title"], text=self.recs[i]["body_text"]), t=f"type_{i}": self.llm.call(P.SYSTEM, u, S_TYPE, tag=t))
                for i in sets["test_no"]]
        for i, v in self.go("select", jobs).items():
            types[i] = v["type"]
        self.save("sets.json", {"sets": sets, "types": types})
        print({k: len(v) for k, v in sets.items()}, {t: sum(1 for i in sets["test_no"] if types[i] == t) for t in GENRE}, flush=True)

    # ── 질의응답, 주장 분해 (원문 기준, 버전과 무관)
    def qa(self):
        S = self.load("sets.json")
        ids = [i for v in S["sets"].values() for i in v]
        jobs = []
        for i in ids:
            ql = "\n".join(f"[{q['id']}] {q['question']}" for q in self.Q[S["types"][i]])
            jobs.append((i, lambda u=P.QA_BATCH.format(text=self.recs[i]["body_text"], questions=ql) + P.KOREAN, t=f"qa_{i}": self.llm.call(P.SYSTEM, u, S_QA, tag=t)))
        ans = {i: {a["id"].strip("[]"): a["answer"] for a in v["answers"]} for i, v in self.go("qa", jobs).items()}
        self.save("answers.json", ans)
        jobs = []
        for i, a in ans.items():
            items = "\n\n".join(f"[{q}] {t}" for q, t in a.items() if not is_non_answer(t))
            jobs.append((i, lambda u=P.CLAIM_BATCH.format(items=items) + P.KOREAN, t=f"claim_{i}": self.llm.call(P.SYSTEM, u, S_CLAIM, tag=t)))
        cl = {i: [(x["id"].strip("[]"), f) for x in v["items"] for f in x["facts"] if f.strip()] for i, v in self.go("claims", jobs).items()}
        self.save("claims.json", cl)

    # ── 한 버전(또는 작성자 요약) 평가
    def evaluate(self, name: str, ids: list[str], prompt: str | None) -> dict:
        S, C = self.load("sets.json"), self.load("claims.json")
        if prompt is None:
            summ = {i: self.recs[i]["summary_text"] for i in ids}
        else:
            jobs = [(i, lambda u=prompt.replace("{max_words}", str(self.W)).replace("{text}", self.recs[i]["body_text"]), t=f"sum_{name}_{i}": self.llm.call(P.SYSTEM, u, S_SUM, tag=t))
                    for i in ids]
            summ = {i: v["summary"] for i, v in self.go(f"{name}:summarize", jobs).items()}
        jobs = []
        for i in ids:
            ctext = "\n".join(f"[{j}] {f}" for j, (_, f) in enumerate(C[i]))
            jobs.append((i, lambda u=P.ENTAIL_BATCH.format(summary=summ[i], claims=ctext), t=f"ent_{name}_{i}": self.llm.call(P.SYSTEM, u, S_ENT, tag=t)))
        ent = self.go(f"{name}:entail", jobs)

        async def ev():
            sem = asyncio.Semaphore(self.conc)

            async def one(i):
                async with sem:
                    r = self.recs[i]
                    return i, await E.eval_one({"report_id": i, "body_text": r["body_text"], "summary_text": summ[i], "body_chars": len(r["body_text"]),
                                                "compression_ratio": len(summ[i]) / max(1, len(r["body_text"]))}, self.llm)
            return dict(await asyncio.gather(*(one(i) for i in ids)))
        m2 = asyncio.run(ev())
        print(f"[{name}:m2] 비용 ${sum(r['cost_usd'] for r in m2.values()):.2f}", flush=True)
        rows = {}
        for i in ids:
            lab = {int(str(x["id"]).strip("[]")): x["label"] for x in ent[i]["labels"] if str(x["id"]).strip("[]").isdigit()}
            dq = doc_q([(q, k) for k, (q, _) in enumerate(C[i])], [lab.get(j) for j in range(len(C[i]))])
            t = S["types"][i]
            top = [dq[q] for q in self.rank[t][:3] if q in dq]
            rows[i] = {"type": t, "summary": summ[i], "words": len(summ[i].split()), "by_q": dq,
                       "answerability": float(np.mean(list(dq.values()))) if dq else None, "answerability_top3": float(np.mean(top)) if top else None,
                       "claims_entailed": int(sum(v or 0 for v in lab.values())), "n_claims": len(C[i]),
                       **{k: m2[i].get(k) for k in E.METRICS + ["n_summary_facts", "n_supported", "n_keyfacts", "n_covered", "error_types"]}}
        self.save(f"eval_{name}.json", rows)
        return rows

    @staticmethod
    def mean(rows, k):
        v = [r[k] for r in rows.values() if isinstance(r.get(k), (int, float))]
        return float(np.mean(v)) if v else float("nan")

    def table(self, rows, human) -> str:
        out = ["| 지표 | 현재 프롬프트 | 작성자 요약(참고) |", "|---|---|---|"]
        for k in ["words", "answerability", "answerability_top3", "faithfulness", "coverage", "conciseness", "last_section_coverage", "front_share"]:
            out.append(f"| {k} | {self.mean(rows, k):.3f} | {self.mean(human, k):.3f} |")
        for t in GENRE:
            ids = [i for i, r in rows.items() if r["type"] == t]
            out += [f"\n유형 {t} ({GENRE[t]}) 질문별 답변 가능성", "| 질문 | 현재 프롬프트 | 작성자 요약 |", "|---|---|---|"]
            qmap = {q["id"]: q["question"] for q in self.Q[t]}
            for q in self.rank[t]:
                a = [rows[i]["by_q"][q] for i in ids if q in rows[i]["by_q"]]
                h = [human[i]["by_q"][q] for i in ids if q in human[i]["by_q"]]
                if a:
                    out.append(f"| {qmap[q]} | {np.mean(a):.2f} | {np.mean(h):.2f} |")
        return "\n".join(out)

    # ── 루프
    def loop(self):
        S = self.load("sets.json")
        dev = S["sets"]["dev"]
        human = self.evaluate("dev_human", dev, None)
        prompts, hist = [V0], []
        for k in range(int(self.cfg.get("rounds", 2)) + 1):
            rows = self.evaluate(f"dev_v{k}", dev, prompts[k])
            score = {m: self.mean(rows, m) for m in ["words", "answerability", "answerability_top3", "faithfulness", "coverage", "conciseness"]}
            over = sum(1 for r in rows.values() if r["words"] > self.W * 1.1)
            hist.append({"version": k, "prompt": prompts[k], "dev": score, "over_length": over})
            print(f"[loop] v{k} {json.dumps(score, ensure_ascii=False)} 길이초과 {over}", flush=True)
            if k == int(self.cfg.get("rounds", 2)):
                break
            ex = "\n\n".join(f"[{t}] {next(r['summary'] for r in rows.values() if r['type'] == t)}" for t in GENRE)
            user = DIAG.format(prompt=prompts[k], n=len(dev), table=self.table(rows, human), examples=ex, max_words=self.W)
            d = asyncio.run(self.llm.call(P.SYSTEM, user, S_DIAG, tag=f"diag_v{k}")).data
            if d["new_prompt"].count("{text}") != 1:
                raise SystemExit("진단기가 {text} 제약을 지키지 않았습니다")
            hist[-1]["diagnosis"] = {"symptoms": d["symptoms"], "root_causes": d["root_causes"]}
            prompts.append(d["new_prompt"])
        # 채택 기준: 정합성이 v0 보다 0.02 넘게 떨어지지 않고 길이 초과가 없는 버전 중 답변 가능성이 가장 높은 것
        ok = [h for h in hist if h["dev"]["faithfulness"] >= hist[0]["dev"]["faithfulness"] - 0.02 and h["over_length"] == 0] or [hist[0]]
        best = max(ok, key=lambda h: h["dev"]["answerability"])
        self.save("loop.json", {"history": hist, "adopted": best["version"], "human_dev": {m: self.mean(human, m) for m in hist[0]["dev"]}})
        print(f"[loop] 채택 v{best['version']}", flush=True)

    def test(self):
        S, Lp = self.load("sets.json"), self.load("loop.json")
        has, no = S["sets"]["test_has"], S["sets"]["test_no"]
        best = Lp["history"][Lp["adopted"]]["prompt"]
        self.evaluate("test_human", has, None)
        self.evaluate("test_v0", has + no, V0)
        self.evaluate("test_best", has + no, best)

    def report(self):
        from scipy.stats import ttest_rel, wilcoxon
        S, Lp = self.load("sets.json"), self.load("loop.json")
        a, b, h = self.load("eval_test_v0.json"), self.load("eval_test_best.json"), self.load("eval_test_human.json")
        keys = ["words", "answerability", "answerability_top3", "faithfulness", "coverage", "coverage_weighted", "conciseness", "js_distance", "balance_entropy", "last_section_coverage", "front_share"]
        md = [f"# 요약 에이전트 루프 엔지니어링 결과 (모델 {self.cfg.get('model', 'opus')}, 길이 상한 {self.W}어절)\n", "## 개발 셋 (9건)\n",
              "| 버전 | 어절 | 답변 가능성 | 상위 3개 질문 | 정합성 | 커버리지 | 간결성 | 길이 초과 |", "|---|---|---|---|---|---|---|---|"]
        for x in Lp["history"]:
            d = x["dev"]
            md.append(f"| v{x['version']}{' (채택)' if x['version'] == Lp['adopted'] else ''} | {d['words']:.0f} | {d['answerability']:.3f} | {d['answerability_top3']:.3f} | {d['faithfulness']:.3f} | {d['coverage']:.3f} | {d['conciseness']:.3f} | {x['over_length']} |")
        d = Lp["human_dev"]
        md.append(f"| 작성자 요약 | {d['words']:.0f} | {d['answerability']:.3f} | {d['answerability_top3']:.3f} | {d['faithfulness']:.3f} | {d['coverage']:.3f} | {d['conciseness']:.3f} | |")
        res = {}
        for label, ids in [("시험 전체", S["sets"]["test_has"] + S["sets"]["test_no"]), ("요약 있는 보고서", S["sets"]["test_has"]), ("요약 없는 보고서", S["sets"]["test_no"])]:
            md += [f"\n## {label} ({len(ids)}건): v0 대 채택본 v{Lp['adopted']}\n", "| 지표 | v0 | 채택본 | 차이 | 95% CI | t 검정 p | Wilcoxon p |" + (" 작성자 요약 |" if label == "요약 있는 보고서" else ""),
                   "|---|---|---|---|---|---|---|" + ("---|" if label == "요약 있는 보고서" else "")]
            res[label] = {}
            for k in keys:
                pairs = [(a[i][k], b[i][k]) for i in ids if isinstance(a[i].get(k), (int, float)) and isinstance(b[i].get(k), (int, float))]
                if len(pairs) < 5:
                    continue
                x, y = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
                dlt = y - x
                rng = np.random.default_rng(0)
                bs = [rng.choice(dlt, len(dlt)).mean() for _ in range(5000)]
                pt = float(ttest_rel(y, x).pvalue) if dlt.std() > 0 else float("nan")
                pw = float(wilcoxon(y, x).pvalue) if np.any(dlt != 0) else float("nan")
                res[label][k] = {"n": len(pairs), "v0": float(x.mean()), "best": float(y.mean()), "diff": float(dlt.mean()),
                                 "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "p_t": pt, "p_w": pw}
                hm = f" {np.mean([h[i][k] for i in ids if isinstance(h[i].get(k), (int, float))]):.3f} |" if label == "요약 있는 보고서" else ""
                md.append(f"| {k} | {x.mean():.3f} | {y.mean():.3f} | {dlt.mean():+.3f} | {np.percentile(bs, 2.5):+.3f} ~ {np.percentile(bs, 97.5):+.3f} | {pt:.3f} | {pw:.3f} |{hm}")
        md.append("\n## 유형별 질문 답변 가능성 (시험 전체)\n")
        allids = S["sets"]["test_has"] + S["sets"]["test_no"]
        for t in GENRE:
            ids = [i for i in allids if S["types"][i] == t]
            qmap = {q["id"]: q["question"] for q in self.Q[t]}
            md += [f"\n### {NAME[t]} ({len(ids)}건)\n", "| 질문 (중요한 순) | v0 | 채택본 | 작성자 요약(있는 문서만) |", "|---|---|---|---|"]
            for q in self.rank[t]:
                f = lambda R, I: (f"{np.mean([R[i]['by_q'][q] for i in I if q in R[i]['by_q']]):.2f}" if any(q in R[i]["by_q"] for i in I) else "-")
                md.append(f"| {qmap[q]} | {f(a, ids)} | {f(b, ids)} | {f(h, [i for i in ids if i in h])} |")
        md.append("\n## 진단과 프롬프트\n")
        for x in Lp["history"]:
            md.append(f"### v{x['version']} 프롬프트\n\n```text\n{x['prompt']}\n```\n")
            if "diagnosis" in x:
                md.append("진단 (다음 버전의 근거)\n")
                md += [f"- 증상: {s}" for s in x["diagnosis"]["symptoms"]]
                md += [f"- 원인: {c['cause']} / 근거: {c['evidence']} / 수정: {c['fix']}" for c in x["diagnosis"]["root_causes"]]
                md.append("")
        (self.out / "agent_loop.md").write_text("\n".join(md), encoding="utf-8")
        self.save("agent_loop.json", res)
        print("\n".join(md[:60]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--stage", default="all")
    a = ap.parse_args()
    lp = Loop(load_yaml(a.config), a.config.parent)
    for s in (["select", "qa", "loop", "test", "report"] if a.stage == "all" else [a.stage]):
        getattr(lp, s)()


if __name__ == "__main__":
    main()
