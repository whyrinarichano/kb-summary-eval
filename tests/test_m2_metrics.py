import asyncio
import json

from kbsum.modules.m2_eval import metrics as M
from kbsum.modules.m2_eval.llm import ClaudeCLI
from kbsum.modules.m2_eval.sections import split_sections

KF = [
    {"id": "K1", "text": "a", "section": "S1", "importance": "상", "type": "현황"},
    {"id": "K2", "text": "b", "section": "S1", "importance": "중", "type": "현황"},
    {"id": "K3", "text": "c", "section": "S2", "importance": "하", "type": "전망"},
    {"id": "K4", "text": "d", "section": "S3", "importance": "상", "type": "시사점"},
]
FACTS = [
    {"unit": "U1", "fact": "x", "supported": True, "evidence_section": "S1", "evidence": "", "error_type": "없음"},
    {"unit": "U2", "fact": "y", "supported": True, "evidence_section": "S1", "evidence": "", "error_type": "없음"},
    {"unit": "U3", "fact": "z", "supported": False, "evidence_section": "없음", "evidence": "", "error_type": "수치"},
]
COVER = [
    {"id": "K1", "covered": True, "detail_missing": False, "units": ["U1"]},
    {"id": "K2", "covered": True, "detail_missing": True, "units": ["U1"]},
    {"id": "K3", "covered": False, "detail_missing": False, "units": []},
    {"id": "K4", "covered": False, "detail_missing": False, "units": []},
]


def _m():
    return M.compute(KF, FACTS, COVER, ["u1", "u2", "u3"], ["S1", "S2", "S3"], {"S1": 0.0, "S2": 0.4, "S3": 0.8}, 0.1)


def test_faithfulness_and_errors():
    m = _m()
    assert m["faithfulness"] == round(2 / 3, 4)
    assert m["error_types"] == {"수치": 1}


def test_coverage_variants():
    m = _m()
    assert m["coverage"] == 0.5
    assert m["coverage_strict"] == 0.25
    assert m["coverage_weighted"] == round(5 / 9, 4)
    assert m["coverage_by_type"]["현황"] == 1.0 and m["coverage_by_type"]["시사점"] == 0.0


def test_conciseness_counts_units_with_facts():
    assert _m()["conciseness"] == round(1 / 3, 4)    # U1만 핵심 사실에 대응


def test_imbalance_all_from_first_section():
    m = _m()
    assert m["missing_section_ratio"] == round(2 / 3, 4)   # S2, S3 미반영
    assert m["balance_entropy"] == 0.0                      # 요약 사실이 S1 한 곳에 몰림
    assert m["front_share"] == 1.0
    assert m["last_section_coverage"] == 0.0                # 결론 절(S3) 미반영
    assert 0 < m["js_distance"] <= 1


def test_summary_units_split_long_paragraph():
    long = "가" * 200 + "다. " + "나" * 200 + "다."
    assert len(M.summary_units("◦ 짧은 줄\n" + long)) == 3


def test_sections_heading_and_thirds():
    body = "1. 시장 동향\n" + "가" * 400 + "\n2. 전망과 시사점\n" + "나" * 400
    secs, mode = split_sections(body)
    assert mode == "heading" and [s.sid for s in secs] == ["S1", "S2"]
    secs, mode = split_sections("\n".join(["다" * 100] * 30))
    assert mode == "thirds" and len(secs) == 3


def test_llm_cache_hit(tmp_path):
    llm = ClaudeCLI(model="m", cache_dir=tmp_path, cli="/nonexistent")
    key = llm._key("s", "u", {"type": "object"})
    (tmp_path / f"t_{key}.json").write_text(json.dumps({"data": {"ok": 1}, "model": "m"}), encoding="utf-8")
    r = asyncio.run(llm.call("s", "u", {"type": "object"}, tag="t"))
    assert r.cached and r.data == {"ok": 1}
