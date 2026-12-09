from kbsum.modules.m1_dataset.profile.classify import classify, no_summary_reason
from kbsum.modules.m1_dataset.profile.features import compute, extractive_ratio, heading_family

BODY = "1. 시장 동향\n주택 매매가격은 전월 대비 0.2% 상승하며 상승세가 지속되었다.\n2. 전망\n금리 인하로 거래가 늘어날 전망이다."


def _rec(summary, series="일반", heading="[Executive Summary]", flags=()):
    return {"report_id": "x", "pub_date": "2024-01-01", "series": series, "category": "c", "title": "t",
            "summary_heading": heading, "summary_page_start": 2, "summary_page_end": 2,
            "summary_text": summary, "body_text": BODY, "body_chars": len(BODY), "compression_ratio": 0.1,
            "quality_flags": list(flags)}


def test_heading_family():
    assert heading_family("[Executive Summary]") == "executive_summary"
    assert heading_family("부동산시장 동향 <Summary>") == "market_summary_box"
    assert heading_family("< 요 약 >") == "yoyak"
    assert heading_family("주택시장 개요") == "overview"
    assert heading_family(None) == "no_heading"


def test_extractive_ratio_copy_vs_rewrite():
    assert extractive_ratio("주택 매매가격은 전월 대비 0.2% 상승하며 상승세가 지속되었다", BODY) > 0.9
    assert extractive_ratio("집값이 조금 올랐고 앞으로도 오를 것 같다는 이야기", BODY) == 0.0


def test_periodic_series_is_brief_regardless_of_text():
    f = compute(_rec("• 시장 회복이 필요\n• 대응 전략 마련", series="주택·부동산시장리뷰"))
    assert classify(f)["summary_type"] == "periodic_brief"


def test_issue_insight_vs_digest():
    ins = compute(_rec("• 시장이 커지고 있음\n• 사례가 늘고 있음\n• 금융회사는 대응 전략을 마련할 필요"))
    dig = compute(_rec("• 시장이 커지고 있음\n• 사례가 늘고 있음\n• 거래량은 감소세로 전환"))
    assert classify(ins)["summary_type"] == "issue_insight"
    assert classify(dig)["summary_type"] == "issue_digest"


def test_relation_unmeasured_when_spacing_lost():
    f = compute(_rec("• 주택매매가격은상승", flags=["spacing_lost"]))
    assert classify(f)["relation_type"] == "unmeasured"


def test_no_summary_reason():
    assert no_summary_reason({"report_id": "1", "series": "FOCUS ISSUE", "title": "", "body_text": ""}) == "short_format"
    assert no_summary_reason({"report_id": "1", "series": "일반", "title": "7월 금통위 리뷰", "body_text": ""}) == "short_format"
    assert no_summary_reason({"report_id": "1", "series": "일반", "title": "a", "body_text": "Contents\n1."}) == "contents_only"
    assert no_summary_reason({"report_id": "1", "series": "일반", "title": "a", "body_text": "x",
                              "separate_summary_pdf": "pdf/1_2.pdf"}) == "separate_pdf"
