from pathlib import Path

from kbsum.modules.m1_dataset.crawl.parse import (
    parse_detail, parse_last_page, parse_list, parse_total,
)

FX = Path(__file__).parent / "fixtures"


def _read(name: str) -> str:
    return (FX / name).read_text(encoding="utf-8")


def test_list_page_rows():
    rows = parse_list(_read("list_p2_post.html"))
    assert len(rows) == 9
    assert rows[0].report_id == "2001360"
    assert rows[0].category == "고객/디지털"
    assert rows[0].date == "2026-08-31"
    assert len({r.report_id for r in rows}) == 9


def test_total_and_last_page():
    html = _read("list_p2_post.html")
    assert parse_total(html) == 419
    assert parse_last_page(html) == 47


def test_last_page_has_five():
    assert len(parse_list(_read("list_p47_post.html"))) == 5


def test_detail_with_nonzero_file_sn():
    d = parse_detail("2001367", _read("view_2001367.html"))
    assert d.title == "KB주택시장리뷰-2026년 11월호"
    assert d.category == "부동산"
    assert d.date == "2026-11-16"
    assert d.author == "부동산연구팀"
    assert d.views == 3314
    assert len(d.attachments) == 1
    assert d.attachments[0].atch_file_id == "FILE_000000002001594"
    assert d.attachments[0].file_sn == "1"
    assert "주택 매매시장 동향" in d.web_toc
    # 관련 보고서 영역이 섞이지 않는다
    assert "10월호" not in d.title


def test_detail_old_report():
    d = parse_detail("1002968", _read("view_1002968.html"))
    assert d.date.startswith("2015-")
    assert d.attachments
