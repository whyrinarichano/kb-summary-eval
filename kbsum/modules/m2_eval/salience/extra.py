"""행동 기반 중요도 실험의 추가 지표. LLM 호출 없이 이미 나온 판정으로 계산한다.

  python -m kbsum.modules.m2_eval.salience.extra --out module2_evaluation/results/salience --dataset data_kb_reports/kb_dataset/all/dataset.json \
      --profile data_kb_reports/kb_dataset/all/profile.csv --emb module2_evaluation/results/skew_map/emb

논문 부록의 지표 (공식 노트북과 같은 정의)
  길이 준수율 TLR          실제 길이 / 목표 길이 (부록 A)
  점진적 일관성 IC         짧은 요약에 담긴 주장이 그보다 긴 요약에도 모두 담겼는가 (60-incremental-consistency.ipynb)
  Krippendorff α          같은 문서의 요약을 2회 만들었을 때 주장 선택의 일치 (40-agreement.ipynb, nominal)
  답 길이와 중요도의 상관   부록 D
우리가 추가한 것
  질문별 답의 본문 위치     답 주장을 본문 문장에 임베딩으로 대응시켜 위치(0~1) 평균. 핵심 질문의 답이 본문 어디에 있는가
  작성자 요약의 길이 환산   작성자 요약의 답변 가능성이 모델 요약 몇 어절 수준인가 (선형 보간)
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

L = [10, 20, 50, 100, 200]
NAME = {"periodic_brief": "정기 시황", "issue_digest": "이슈 정리형", "issue_insight": "이슈 제언형"}


def incremental_consistency(nli_matrix, normalize_entailed=False, entail_label=1):      # 공식 코드 그대로
    result = []
    for row in nli_matrix:
        try:
            first = list(row).index(entail_label)
        except ValueError:
            if normalize_entailed:
                result.append(np.nan)
                continue
            else:
                first = len(row)
        if all(label == entail_label for label in row[first + 1:]):
            result.append(True)
        else:
            result.append(False)
    result = np.array(result, dtype=float)
    return np.nanmean(result), result


def main() -> None:
    import krippendorff
    ap = argparse.ArgumentParser()
    for k in ("out", "dataset", "profile", "emb"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    ap.add_argument("--encoder", default="nlpai-lab/KURE-v1")
    ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    o = a.out
    ld = lambda n: json.loads((o / n).read_text(encoding="utf-8"))
    S, E, C, A, R = ld("summaries.json"), ld("entail.json"), ld("claims.json"), ld("answers.json"), ld("salience.json")
    types = {r["report_id"]: r["summary_type"] for r in csv.DictReader(a.profile.open(encoding="utf-8-sig"))}
    recs = {r["report_id"]: r for r in json.loads(a.dataset.read_text(encoding="utf-8"))}
    from sentence_transformers import SentenceTransformer
    from kbsum.modules.m2_eval.skew_map import body_sentences, embed
    enc = SentenceTransformer(a.encoder, device=a.device)
    res, md = {}, ["# 행동 기반 중요도: 추가 지표\n"]
    for t in NAME:
        ids = [i for i in E["labels"] if types.get(i) == t]
        r = {}
        r["tlr"] = {n: float(np.mean([len(S[f"{i}|0"][str(n)].split()) / n for i in ids])) for n in L}
        M = np.array([[E["labels"][i][f"r0_{n}"][j] for n in L] for i in ids for j in range(len(E["index"][i]))
                      if all(E["labels"][i][f"r0_{n}"][j] is not None for n in L)])
        r["ic"] = float(incremental_consistency(M, normalize_entailed=True)[0])
        r["n_claims"] = int(len(M))
        r["ever_entailed"] = float((M.max(1) == 1).mean())
        rep = [i for i in ids if "r1_200" in E["labels"][i]]
        r["alpha"] = {}
        for n in L:
            x = [(u, v) for i in rep for u, v in zip(E["labels"][i][f"r0_{n}"], E["labels"][i][f"r1_{n}"]) if u is not None and v is not None]
            u, v = [p[0] for p in x], [p[1] for p in x]
            r["alpha"][n] = float(krippendorff.alpha(reliability_data=[u, v], level_of_measurement="nominal")) if len(set(u + v)) > 1 else float("nan")
        # 답 길이와 답변 가능성 (문서×질문 단위, 부록 D)
        r["len_corr"] = {}
        for n in L:
            xs, ys = [], []
            for i in ids:
                acc = defaultdict(list)
                for (q, _), lab in zip(E["index"][i], E["labels"][i][f"r0_{n}"]):
                    if lab is not None:
                        acc[q].append(lab)
                for q, v in acc.items():
                    xs.append(len((A[i].get(q) or "").split()))
                    ys.append(np.mean(v))
            rho, p = spearmanr(xs, ys)
            r["len_corr"][n] = [float(rho), float(p)]
        # 질문별 답의 본문 위치
        pos = defaultdict(list)
        for i in ids:
            sents = body_sentences(recs[i]["body_text"])
            if len(sents) < 5:
                continue
            Zb = embed([s[0] for s in sents], enc, a.emb, f"{i}_b")
            cl = [(q, f) for q, fs in C[i].items() for f in fs]
            Zc = enc.encode([f for _, f in cl], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
            near = (Zc @ Zb.T).argmax(1)
            byq = defaultdict(list)
            for (q, _), j in zip(cl, near):
                byq[q].append(sents[j][1])
            for q, v in byq.items():
                pos[q].append(float(np.mean(v)))
        rows = R[t]["rows"]
        for x in rows:
            x["answer_pos"] = float(np.mean(pos[x["id"]])) if pos.get(x["id"]) else float("nan")
        ok = [x for x in rows if not np.isnan(x["answer_pos"])]
        r["pos_vs_salience"] = [float(v) for v in spearmanr([x["answer_pos"] for x in ok], [x["uniform"] for x in ok])]
        r["pos_vs_human"] = [float(v) for v in spearmanr([x["answer_pos"] for x in ok], [x["human"] for x in ok])]
        # 작성자 요약의 길이 환산
        avg = [R[t]["stat"]["model_mean"][str(n)] for n in L]
        act = [r["tlr"][n] * n for n in L]
        hm = R[t]["stat"]["human_mean"]
        r["human_equiv_words"] = float(np.interp(hm, avg, act)) if hm <= avg[-1] else float("nan")
        r["human_words"] = float(np.mean([len(recs[i]["summary_text"].split()) for i in ids]))
        r["rows"] = [{"question": x["question"], "uniform": x["uniform"], "human": x["human"], "answer_pos": x["answer_pos"]} for x in rows]
        res[t] = r
        md += [f"\n## {NAME[t]}\n", "| 지표 | " + " | ".join(map(str, L)) + " |", "|---|" + "---|" * 5,
               "| 길이 준수율 (실제/목표) | " + " | ".join(f"{r['tlr'][n]:.2f}" for n in L) + " |",
               "| Krippendorff α (2회 생성, 5건) | " + " | ".join(f"{r['alpha'][n]:.2f}" for n in L) + " |",
               "| 답 길이와 답변 가능성 상관 | " + " | ".join(f"{r['len_corr'][n][0]:+.2f}" for n in L) + " |",
               f"\n- 점진적 일관성: {r['ic']:.3f} (한 번이라도 담긴 주장 기준, 주장 {r['n_claims']}개 중 {r['ever_entailed']:.1%}가 어느 길이에선가 담김)",
               f"- 작성자 요약: 평균 {r['human_words']:.0f}어절, 답변 가능성은 모델 요약 {r['human_equiv_words']:.0f}어절 수준",
               f"- 답의 본문 위치와 모델 중요도의 상관 {r['pos_vs_salience'][0]:+.2f} (p {r['pos_vs_salience'][1]:.3f}), 작성자 요약 답변 가능성과의 상관 {r['pos_vs_human'][0]:+.2f} (p {r['pos_vs_human'][1]:.3f})\n",
               "| 질문 (모델 중요도 순) | 답의 본문 위치 (0 앞 ~ 1 뒤) | 모델 중요도 | 작성자 요약 |", "|---|---|---|---|"]
        md += [f"| {x['question']} | {x['answer_pos']:.2f} | {x['uniform']:.2f} | {x['human']:.2f} |" for x in rows]
    (o / "extra.md").write_text("\n".join(md), encoding="utf-8")
    (o / "extra.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
