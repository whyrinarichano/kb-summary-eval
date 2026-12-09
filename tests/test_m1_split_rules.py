"""분리 규칙 단위 테스트. PDF 없이 합성한 줄로 돌린다."""

from kbsum.modules.m1_dataset.split.boundary import SUMMARY_HEAD_RE, find_boundary
from kbsum.modules.m1_dataset.split.clean import BULLET_RE, fix_pua, is_chart_line, join_lines, norm
from kbsum.modules.m1_dataset.split.extract import Line
from kbsum.modules.m1_dataset.split.process import series_of


def L(page, y, text, size=11.0, bold=False, end_space=False):
    return Line(page, y, y + size, 70, 500, size, bold, text, end_space)


def test_summary_heading_variants():
    for t in ["< 요   약 >", "[Executive Summary]", "【요  약】", "요 약", "부동산시장 동향  <Summary>",
              "[ Executive Summary ]", "【Summary】"]:
        assert SUMMARY_HEAD_RE.search(t), t
    for t in ["요약하면 다음과 같다", "1. 서론"]:
        assert not SUMMARY_HEAD_RE.search(t), t


def test_pua_and_bullets():
    t, n = fix_pua(" 항목  가운데")
    assert t == "■ 항목 · 가운데" and n == 2
    assert BULLET_RE.match("• 항목")
    assert BULLET_RE.match("· 항목")
    assert not BULLET_RE.match("·인권·환경 등")       # 줄 첫머리 가운뎃점은 이어지는 글


def test_chart_line():
    assert is_chart_line(L(3, 100, "-0.04 -0.09 -0.09 0.12"), 11.0)
    assert is_chart_line(L(3, 100, "전국 서울 경기", size=8.0), 11.0)
    assert not is_chart_line(L(3, 100, "주택가격은 전월 대비 0.5% 하락하며 하락폭이 둔화됨"), 11.0)


def test_join_lines_hangul_wrap():
    lines = [L(2, 100, "• 공급망 리스크가 원자재와 납기 문제를 넘어 비재무적 영역으로 확대되면서 그리"),
             L(2, 113, "스 사례처럼 관리 대상이 넓어짐"),
             L(2, 126, "• 둘째 항목", end_space=True)]
    assert join_lines(lines, 11.0) == ("• 공급망 리스크가 원자재와 납기 문제를 넘어 비재무적 영역으로 확대되면서 그리스 사례처럼 관리 대상이 넓어짐\n"
                                       "• 둘째 항목")


def _doc(pages):
    return [list(p) for p in pages]


def test_boundary_heading_then_chapter():
    pages = _doc([
        [L(1, 100, "보고서 제목", 20, True), L(1, 300, "□ 공급망 관리의 중요성", 13.8, True)],
        [L(2, 90, "< 요  약 >", 13, True), L(2, 120, "❑ 요약 첫 항목입니다 확대가 필요")],
        [L(3, 90, "❑ 요약 둘째 항목입니다")],
        [L(4, 90, "1. 공급망 관리의 중요성", 14, True), L(4, 120, "본문 문장입니다.")],
        [L(5, 90, "본문 계속입니다.")],
    ])
    b = find_boundary(pages, 11.0)
    assert (b.has_summary, b.method, b.summary_start, b.summary_end, b.body_start) == (True, "heading", 2, 3, 4)


def test_boundary_toc_repeat_without_heading():
    pages = _doc([
        [L(1, 100, "제목", 20, True), L(1, 300, "□ AI 네이티브 알파세대의 등장", 13.8, True),
         L(1, 320, "□ 알파세대 이해의 필요성", 13.8, True), L(1, 340, "□ 미래 금융의 재정의", 13.8, True)],
        [L(2, 90, "◼ AI 네이티브 알파세대의 등장", 13.8, True), L(2, 120, "요약 문장"),
         L(2, 300, "◼ 알파세대 이해의 필요성", 13.8, True)],
        [L(3, 90, "◼ 미래 금융의 재정의", 13.8, True), L(3, 120, "요약 문장")],
        [L(4, 90, "1. AI 네이티브 알파세대의 등장", 13.8, True), L(4, 120, "본문")],
    ])
    b = find_boundary(pages, 12.0)
    assert b.method == "toc_repeat" and (b.summary_start, b.summary_end, b.body_start) == (2, 3, 4)


def test_boundary_no_summary():
    pages = _doc([
        [L(1, 100, "CEO MEMO", 20, True)],
        [L(2, 90, "1. 3월 FOMC의 주요 변화", 14, True), L(2, 120, "본문")],
        [L(3, 90, "2. 시사점", 14, True)],
    ])
    b = find_boundary(pages, 11.0)
    assert not b.has_summary and b.body_start == 2


def test_series_and_norm():
    assert series_of("[KB지식비타민] 무엇") == "지식비타민"
    assert series_of("공급망금융의 진화", "[KB지식비타민] 공급망금융의 진화.pdf") == "지식비타민"
    assert series_of("KB주택시장 리뷰 - 2024년 3월호") == "주택·부동산시장리뷰"
    assert series_of("KB상업용부동산시장 리뷰 - 2023년 4분기") == "상업용부동산리뷰"
    assert norm("3 월 FOMC 의") == "3월FOMC의"
