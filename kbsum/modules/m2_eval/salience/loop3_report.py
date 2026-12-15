"""세 방법 비교 실험의 결과를 방법별 README 로 쓴다 (07loop_engineering/<방법>/README.md). 실행하지 않은 방법은 '미실행'으로 남긴다."""
from __future__ import annotations

import json
from pathlib import Path

from kbsum.modules.m2_eval.salience import gepa_author as G

METHOD = {
 "GEPA": dict(paper="Agrawal 외, GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning (arXiv 2507.19457)", impl="pip 패키지 `gepa` 의 `gepa.optimize`",
   target="요약 지시문 전체",
   how=["후보 지시문 가운데 하나를 고른다. 문서별로 가장 점수가 높은 후보만 남기고 그중에서 뽑는다(파레토 선택).", "개선용 문서 3건으로 요약을 만들고 채점한다. 점수와 함께 피드백 글을 받는다.",
        "반성 모델이 현재 지시문, 생성 요약, 피드백을 읽고 지시문을 새로 쓴다.", "새 지시문의 묶음 점수가 오르면 선택용 문서로 평가해 후보에 넣는다. 오르지 않으면 버린다."],
   ours="평가 함수, 피드백 글", official="후보 선택, 반성 프롬프트, 채택 판정", cfg=lambda c: f"채점 예산 {c['gepa_metric_calls']}회, 묶음 3건, 파레토 선택"),
 "MIPROv2": dict(paper="Opsahl-Ong 외, Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs (arXiv 2406.11695)", impl="pip 패키지 `dspy` 의 `dspy.teleprompt.MIPROv2`",
   target="지시문과 예시(few-shot)의 조합",
   how=["개선용 문서로 요약을 만들어 보고, 점수가 기준(0.5) 이상인 입출력을 예시 후보로 남긴다. 담당자 요약이 붙은 문서도 예시 후보가 된다.",
        "제안 모델이 데이터 요약, 과제 설명, 예시를 보고 지시문 후보를 쓴다.", "지시문 후보와 예시 묶음의 조합을 골라 선택용 문서로 채점한다. 다음 조합은 지금까지의 점수를 보고 고른다(베이지안 탐색).", "점수가 가장 높은 조합을 채택한다."],
   ours="평가 함수, 요약 과제 정의(입력: 본문과 길이 상한, 출력: 요약)", official="예시 만들기, 지시문 후보 제안, 조합 탐색",
   cfg=lambda c: f"지시문 후보 {c['mipro']['num_candidates']}개, 탐색 {c['mipro']['num_trials']}회, 성공 사례 예시 최대 {c['mipro']['max_bootstrapped_demos']}개, 정답 예시 최대 {c['mipro']['max_labeled_demos']}개"),
 "ACE": dict(paper="Zhang 외, Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models (arXiv 2510.04618)", impl="github.com/ace-agent/ace (Apache-2.0) 의 Generator, Reflector, Curator, 프롬프트, 메모장 병합",
   target="항목별 메모장 (항목마다 번호와 도움·방해 횟수)",
   how=["생성자가 메모장을 보고 요약을 쓴다. 참고한 메모 항목의 번호를 함께 낸다.", "요약을 채점하고 피드백 글을 만든다.",
        "반성자가 생성 요약, 담당자 요약, 피드백을 읽고 무엇이 달랐는지 진단한다. 참고한 항목마다 도움이 됐는지 표시한다.", "정리자가 진단에서 새 항목을 뽑는다. 메모장에 붙이는 일은 코드가 한다. 기존 항목은 지우지 않고 횟수만 갱신한다."],
   ours="평가 함수, 학습 순환 (공식 순환은 정답 일치 여부만 피드백으로 써서, 피드백 글을 넘기도록 다시 씀)", official="생성자·반성자·정리자와 그 프롬프트, 메모장 병합",
   cfg=lambda c: f"반복 {c['ace']['epochs']}회, 한 번에 문서 1건, 반성 {c['ace']['reflector_rounds']}회, 메모장 한도 {c['ace']['token_budget']}토큰"),
}

EXPECT = {
 "GEPA": dict(calls="약 55회 (요약 생성 24, 채점 24, 반성 5~7)", share="세션 한도의 7~8%",
   good=["형식(소제목, 명사형 종결, 항목 수)은 피드백에 값이 그대로 적히므로 한두 번의 수정으로 담당자 쪽에 가까워질 것으로 본다.", "질문별 비율도 '이 질문은 덜, 이 질문은 더'가 지시문에 규칙으로 들어가 개선용 문서에서는 가까워질 것으로 본다."],
   risk=["지시문이 회차마다 길어지는 현상(이전 실험 58자 → 2,535자)이 다시 나타날 수 있다.", "개선용 3건의 비율에 맞춘 규칙이 시험 문서에서는 맞지 않을 수 있다(예: 그 달에 없는 주제를 쓰라고 지시).", "채점 예산이 24회라 후보가 1~3개에 그칠 수 있다."]),
 "MIPROv2": dict(calls="약 40회 (예시 만들기 6, 지시문 제안 5, 조합 채점 약 28). 예시에 보고서 본문이 통째로 들어가 호출 1회의 입력이 2~3배 크다.", share="세션 한도의 7~9%",
   good=["담당자 요약이 예시로 직접 들어가므로 문체, 어조, 소제목 형식처럼 글로 설명하기 어려운 것이 가장 잘 옮겨질 것으로 본다.", "형식 거리는 세 방법 가운데 가장 크게 줄 것으로 본다."],
   risk=["예시의 문장과 수치를 시험 문서의 요약에 옮겨 쓸 수 있다. 정합성 검사가 필요한 이유이다.", "예시가 1~3건이라 그 달의 구성을 그대로 따라 할 수 있다(질문별 비율이 예시 문서에 치우침).", "지시문 후보 3개, 탐색 5회는 논문의 탐색량에 크게 못 미친다. 조합 탐색의 효과는 거의 보이지 않을 것으로 본다."]),
 "ACE": dict(calls="약 24회 (문서 6회 × 생성, 채점, 반성, 정리)", share="세션 한도의 3~4%",
   good=["피드백이 항목 단위로 쌓이므로 어떤 규칙이 언제 들어왔고 도움이 됐는지 추적할 수 있다. 지시문을 통째로 다시 쓰며 앞 회차의 내용이 사라지는 문제는 없을 것으로 본다.", "담는 정보, 구조, 문체가 구획별로 나뉘어 기록되어 사람이 읽고 고치기 쉽다."],
   risk=["문서를 6회만 보므로 메모 항목이 적고, 도움·방해 횟수가 의미를 갖기에는 회수가 부족하다.", "공식 프롬프트는 정답이 있는 문제 풀이용이다. 요약의 문체 차이를 반성자가 항목으로 잘 뽑아낼지는 확인된 바 없다.", "메모가 쌓이기 전인 앞 회차에서는 처음 지시문과 차이가 작을 것으로 본다."]),
}


def clip(t, a=700, b=350):
    t = t.strip()
    return t if len(t) <= a + b + 40 else t[:a].rstrip() + f"\n\n(중략: 전체 {len(t):,}자 중 {len(t) - a - b:,}자 생략)\n\n" + t[-b:].lstrip()


def write(c):
    root = c.report_dir; root.mkdir(parents=True, exist_ok=True); cfg = c.cfg; S = c.load("sets.json"); H = c.load("human.json"); R = c.R
    qmap = {q["id"]: q["question"] for q in R.Q}
    F = c.load("final.json") if c.has("final.json") else None
    tr, te = cfg["show_train"], S["test"][0]
    row = lambda name, i: next((r for r in (F["rows"].get(name) or []) if r["id"] == i), None) if F else None
    base = {i: c.score(i, c.summarize(G.SEED, i)) for i in (tr, te)}      # 캐시에서 읽음

    def eval_sec():
        L = ["## 1. 평가 방법", "", "요약 1건을 담당자 요약과 비교해 점수를 낸다. 세 방법에 같은 평가를 쓴다.", "",
             "```", "점수 = (0.5 × 질문별 일치도 + 0.5 × 형식 일치도) × 길이 벌점", "```", "",
             "| 항목 | 계산 | 뜻 |", "|---|---|---|",
             "| 질문별 일치도 | 1 − 평균 \\|담당자 요약이 질문의 답을 담은 비율 − 생성 요약이 담은 비율\\| | 담당자가 많이 담는 질문은 많이, 적게 담는 질문은 적게 담았는가 |",
             "| 형식 일치도 | 1 − min(1, 형식 거리) | 소제목 사용, 수치 밀도, 명사형 종결, 항목 수가 담당자와 가까운가 |",
             f"| 길이 벌점 | 상한({c.W}어절)의 1.1배를 넘으면 감점 | 길게 써서 점수를 올리는 것을 막음 |", "",
             f"- 평가 질문은 정기 시황의 {len(R.Q)}개로 고정한다. 문서마다 본문에서 질문의 답을 찾아 사실 단위로 나눈 정답 사실도 미리 만들어 고정한다.",
             "- 채점은 생성 요약이 정답 사실을 담았는지 판정하는 것이다(문서당 호출 1회). 형식 값은 코드로 계산한다.",
             "- 개선 단계에는 점수와 함께 피드백 글을 넘긴다. 질문마다 담당자 값과 생성 요약 값, 형식 항목별 값이 들어간다. 담당자 요약의 문장은 넣지 않는다.",
             "- 어조처럼 수치로 잡히지 않는 것은 점수에 들어가지 않는다. 정합성은 이 점수에 포함되지 않는다.", "",
             "| 구분 | 문서 | 쓰임 |", "|---|---|---|"]
        for k, n in (("train", "개선용"), ("val", "후보 선택용"), ("test", "시험")):
            L.append(f"| {n} | {', '.join(f'{i} ({R.recs[i]['pub_date'][:7]})' for i in S[k])} | " + {"train": "피드백과 예시", "val": "후보 채택 판정", "test": "개선 단계에서 보지 않음"}[k] + " |")
        return L

    def doc_sec():
        r = R.recs[tr]
        L = ["## 3. 학습 문서의 요약, 본문 (일부 생략)", "", f"개선용 문서 가운데 1건이다: {r['title']} ({r['pub_date']}), 문서 번호 {tr}, 본문 {r['body_chars']:,}자.", "",
             f"**담당자 요약** ({H[tr]['words']}어절)", "", "```text", r["summary_text"].strip(), "```", "", "**본문**", "", "```text", clip(r["body_text"]), "```", "",
             "**담당자 요약의 질문별 값** (질문의 답을 이루는 사실 중 요약이 담은 비율)", "", "| 평가 질문 | 담당자 요약 |", "|---|---|"]
        L += [f"| {qmap.get(q, q)} | {v:.2f} |" for q, v in sorted(H[tr]["by_q"].items(), key=lambda x: -x[1])]
        L += ["", "**담당자 요약의 형식 값**", "", "| 항목 | 값 |", "|---|---|"] + [f"| {n} | {H[tr]['style'][k]:.2f} |" for k, (n, _) in G.STYLE.items()]
        return L

    def result_sec(name, i, title, extra):
        b, m = base[i], row(name, i); h = H[i]
        L = [title, "", extra, ""]
        if not m:
            L += [f"**{name} 은 아직 실행하지 않았다.** 아래는 처음 지시문의 결과이다.", ""]
        L += ["| 지표 | 담당자 요약 | 처음 지시문 | " + (name if m else f"{name} (미실행)") + " |", "|---|---|---|---|"]
        f = lambda r, k: f"{r[k]:.3f}" if r else "-"
        L += [f"| 점수 | - | {f(b, 'score')} | {f(m, 'score')} |", f"| 질문별 일치도 | - | {f(b, 'closeness')} | {f(m, 'closeness')} |", f"| 형식 거리 (낮을수록 가까움) | 0 | {f(b, 'style_dist')} | {f(m, 'style_dist')} |",
              f"| 요약 길이 (어절) | {h['words']} | {b['words']} | {m['words'] if m else '-'} |", "", "| 평가 질문 | 담당자 요약 | 처음 지시문 | " + name + " |", "|---|---|---|---|"]
        for q, v in sorted(h["by_q"].items(), key=lambda x: -x[1]):
            L.append(f"| {qmap.get(q, q)} | {v:.2f} | {b['by_q'].get(q, float('nan')):.2f} | " + (f"{m['by_q'].get(q, float('nan')):.2f}" if m else "-") + " |")
        L += ["", "| 형식 항목 | 담당자 요약 | 처음 지시문 | " + name + " |", "|---|---|---|---|"]
        L += [f"| {n} | {h['style'][k]:.2f} | {b['style'][k]:.2f} | " + (f"{m['style'][k]:.2f}" if m else "-") + " |" for k, (n, _) in G.STYLE.items()]
        L += ["", f"**처음 지시문의 요약** ({b['words']}어절)", "", "```text", b["summary"].strip(), "```", ""]
        if m: L += [f"**{name} 의 요약** ({m['words']}어절)", "", "```text", m["summary"].strip(), "```", ""]
        return L

    def artifact(name):
        if name == "GEPA" and c.has("gepa.json"):
            g = c.load("gepa.json"); L = ["**개선 과정**", "", "| 후보 | 선택용 문서 점수 | 지시문 길이 |", "|---|---|---|"]
            L += [f"| {k}{' (채택)' if k == g['best_idx'] else ''} | {s:.3f} | {len(t):,}자 |" for k, (t, s) in enumerate(zip(g["candidates"], g["val_scores"]))]
            return L + ["", "**채택된 지시문**", "", "```text", g["candidates"][g["best_idx"]], "```", ""]
        if name == "MIPROv2" and c.has("mipro.json"):
            m = c.load("mipro.json")
            return ["**채택된 조합**", "", f"- 지시문 ({len(m['instruction']):,}자)", "", "```text", m["instruction"], "```", "",
                    "- 예시: " + (", ".join(f"문서 {d['id']} ({'성공 사례' if d['augmented'] else '담당자 요약'})" for d in m["demos"]) or "없음"), f"- 채점 {m['n_metric']}회", ""]
        if name == "ACE" and c.has("ace.json"):
            a = c.load("ace.json"); L = ["**학습 과정**", "", "| 순서 | 반복 | 문서 | 점수 | 참고한 항목 수 | 추가·수정 항목 수 | 메모장 길이 |", "|---|---|---|---|---|---|---|"]
            L += [f"| {h['step']} | {h['epoch'] + 1} | {h['id']} | {h['score']:.3f} | {len(h['bullets_used'])} | {len(h['ops'])} | {h['playbook_chars']:,}자 |" for h in a["history"]]
            return L + ["", "**최종 메모장**", "", "```text", a["playbook"], "```", ""]
        return ["실행 후 채워진다.", ""]

    for name, m in METHOD.items():
        done = bool(F and F["rows"].get(name))
        L = [f"# 루프 엔지니어링: {name}", "", f"정기 시황(KB 부동산시장 리뷰) 요약을 담당자의 요약 방식에 맞추는 실험이다. 모든 호출은 Claude Opus.", "",
             f"상태: {'실행 완료' if done else '**미실행** (평가 방법, 방법 설명, 학습 문서, 처음 지시문의 결과까지 작성됨)'}", ""]
        L += eval_sec() + ["", "## 2. 루프 엔지니어링 방법", "", f"- 논문: {m['paper']}", f"- 공식 구현: {m['impl']}", f"- 고치는 대상: {m['target']}", f"- 이번 설정: {m['cfg'](cfg)}", "",
                           "**순서**", ""] + [f"{k + 1}. {t}" for k, t in enumerate(m["how"])]
        L += ["", "| 구분 | 내용 |", "|---|---|", f"| 공식 구현을 그대로 쓴 부분 | {m['official']} |", f"| 직접 쓴 부분 | {m['ours']} |",
              "| 공통으로 쓴 부분 | `claude` 명령을 OpenAI 호환 주소로 내보내는 중계 서버 (이 컴퓨터 안에서만 동작) |", ""]
        e = EXPECT[name]
        L += ["**예상되는 효과 (실행 전의 가설이며 결과가 아니다)**", "", "| 구분 | 내용 |", "|---|---|"] + [f"| 기대 | {x} |" for x in e["good"]] + [f"| 우려 | {x} |" for x in e["risk"]]
        L += ["", f"- 예상 호출: {e['calls']}", f"- 예상 사용량: {e['share']} (이전 실행의 호출당 사용량으로 추정)", "- 세 방법이 끝난 뒤 같은 문서로 다시 비교하는 데 약 26회(3~4%)가 더 든다.", ""]
        L += doc_sec() + [""]
        L += result_sec(name, tr, "## 4. 학습 문서의 요약 결과", "개선 단계에서 본 문서이다. 여기서의 점수는 방법이 이 문서에 맞춰졌는지를 보여 줄 뿐, 일반화를 뜻하지 않는다.") + artifact(name)
        L += result_sec(name, te, "## 5. 시험 문서의 결과", f"개선 단계에서 보지 않은 문서이다: {R.recs[te]['title']} ({R.recs[te]['pub_date']}), 문서 번호 {te}. 1건이므로 통계 검정은 하지 않는다.")
        note = root / name / "시사점.md"
        L += ["## 6. 시사점", "", note.read_text(encoding="utf-8").strip() if note.exists() else "실행 결과를 확인한 뒤 작성한다.", ""]
        d = root / name; d.mkdir(exist_ok=True); (d / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    T = ["# 루프 엔지니어링 세 방법 비교 (정기 시황)", "", "같은 문서, 같은 평가로 GEPA, MIPROv2, ACE 를 실행해 요약이 담당자의 요약 방식에 가까워지는지 본다.", "",
         "| 방법 | 고치는 대상 | 공식 구현 | 상태 | 상세 |", "|---|---|---|---|---|"]
    T += [f"| {n} | {m['target']} | {m['impl']} | {'실행 완료' if F and F['rows'].get(n) else '미실행'} | [{n}/README.md]({n}/README.md) |" for n, m in METHOD.items()]
    T += ["", "## 문서와 설정", "", f"- 개선용 {len(S['train'])}건, 후보 선택용 {len(S['val'])}건, 시험 {len(S['test'])}건. 길이 상한 {c.W}어절, 평가 질문 {len(R.Q)}개.", "- 설정 파일: `run_loop3.yaml`. 실행 코드: `kb_summary_eval/kbsum/modules/m2_eval/salience/loop3.py`",
          "- 중간 산출물은 `_work/` 에 있다. KB 보고서의 본문과 요약이 들어 있으므로 공개 저장소에 올리지 않는다.", "", "## 결과", ""]
    if F:
        T += ["| 조건 | " + " | ".join(f"{i} ({'시험' if i in F['test'] else '개선용'})" for i in F["ids"]) + " | 개선용 평균 | 시험 |", "|---|" + "---|" * (len(F["ids"]) + 2)]
        for n, rs in F["rows"].items():
            sc = {r["id"]: r["score"] for r in rs}; trm = sum(sc[i] for i in F["train"]) / len(F["train"])
            T.append(f"| {n} | " + " | ".join(f"{sc[i]:.3f}" for i in F["ids"]) + f" | {trm:.3f} | {sum(sc[i] for i in F['test']) / len(F['test']):.3f} |")
    else:
        T += ["아직 실행하지 않았다. 처음 지시문의 점수만 있다.", "", "| 문서 | 구분 | 처음 지시문의 점수 |", "|---|---|---|"] + [f"| {i} | {'개선용 (전문 수록)' if i == tr else '시험'} | {base[i]['score']:.3f} |" for i in (tr, te)]
    if F and c.has("final_extra.json"):
        E = c.load("final_extra.json"); tids = sorted(F["test"] + E["ids"], key=lambda i: c.R.recs[i]["pub_date"]); Hh = {**F["human"], **E["human"]}
        T += ["", f"## 시험 문서 {len(tids)}건의 결과", "", f"개선 단계에서 보지 않은 문서 {len(tids)}건이다. 옛 형식은 항목을 한 단계로 나열(2015~2018년), 새 형식은 2단 구조(2019년 이후)이다. 개선에 쓴 문서 5건 중 옛 형식은 1건이다. 짝지은 Wilcoxon 검정(양측) 결과는 시사점 아래에 있다.", "",
              "| 조건 | " + " | ".join(f"{i} ({c.R.recs[i]['pub_date'][:7]}, {'옛' if c.R.recs[i]['pub_date'] < '2019' else '새'} 형식)" for i in tids) + " | 평균 |", "|---|" + "---|" * (len(tids) + 1)]
        for n in F["rows"]:
            sc = {r["id"]: r for r in F["rows"][n] + E["rows"].get(n, [])}; T.append(f"| {n} | " + " | ".join(f"{sc[i]['score']:.3f}" for i in tids) + f" | {sum(sc[i]['score'] for i in tids) / len(tids):.3f} |")
        for key, lab, fmt in (("closeness", "질문별 일치도", "{:.3f}"), ("style_dist", "형식 거리 (낮을수록 가까움)", "{:.3f}"), ("words", "요약 길이 (어절)", "{}")):
            T += ["", f"**{lab}**", "", "| 조건 | " + " | ".join(tids) + " |", "|---|" + "---|" * len(tids)]
            if key == "words": T.append("| 담당자 요약 | " + " | ".join(str(Hh[i]["words"]) for i in tids) + " |")
            for n in F["rows"]:
                sc = {r["id"]: r for r in F["rows"][n] + E["rows"].get(n, [])}; T.append(f"| {n} | " + " | ".join(fmt.format(sc[i][key]) for i in tids) + " |")
        T += ["", "**100자당 수치 개수**", "", "| 조건 | " + " | ".join(tids) + " |", "|---|" + "---|" * len(tids), "| 담당자 요약 | " + " | ".join(f"{Hh[i]['style']['num_per_100c']:.2f}" for i in tids) + " |"]
        for n in F["rows"]:
            sc = {r["id"]: r for r in F["rows"][n] + E["rows"].get(n, [])}; T.append(f"| {n} | " + " | ".join(f"{sc[i]['style']['num_per_100c']:.2f}" for i in tids) + " |")
    if (root / "시사점.md").exists(): T += ["", "## 시사점", "", (root / "시사점.md").read_text(encoding="utf-8").strip()]
    if F: T += ["", "## 실행 기록", "", "| 방법 | 회차별 요약문과 점수 |", "|---|---|"] + [f"| {n} | [{n}/20261214_v1]({n}/20261214_v1/README.md) |" for n in METHOD]
    T += ["", "## 한계", "", "- 시험 문서가 1건이라 개선 여부를 통계로 말할 수 없다. 요약이 실제로 어떻게 달라지는지 보는 시범이다.", "- 세 방법 모두 탐색량을 작게 잡았다. 방법 사이의 우열을 단정할 근거로는 약하다.", "- 정합성은 점수에 들어 있지 않다.", "- ACE 는 공식 프롬프트에서 추론 출력 항목을 빼고 실행하였다(사용 모델의 정책상 거부됨)."]
    (root / "README.md").write_text("\n".join(T) + "\n", encoding="utf-8")
    print("README 작성:", [str((root / n / "README.md").relative_to(root)) for n in METHOD], "README.md")
