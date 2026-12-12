from kbsum.modules.m2_eval.salience import prompts as P
from kbsum.modules.m2_eval.salience.report import doc_q
from kbsum.modules.m2_eval.salience.run import is_non_answer


def test_non_answer():
    assert is_non_answer(None) and is_non_answer("no answer") and is_non_answer("No answer.") and is_non_answer("본문에 언급되지 않음")
    assert not is_non_answer("전국 주택 매매가격은 0.25% 하락했다.")


def test_doc_q_ratio():
    index = [("Q1", 0), ("Q1", 1), ("Q2", 0), ("Q2", 1)]
    assert doc_q(index, [1, 0, 1, None]) == {"Q1": 0.5, "Q2": 1.0}


def test_prompts_keep_original_wording():
    assert "Please summarize the above document. Use up to 50 words." in P.SUMMARIZE.format(text="x", length_target=50)
    assert "answerable with most documents in this genre" in P.QGEN_TAIL
    assert "Make each fact as atomic as possible" in P.CLAIM_BATCH
    assert "5 - Most important; One of the first questions to be answered in the summary." in P.RANKING
