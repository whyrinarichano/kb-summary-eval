import json

from kbsum.modules.m1_dataset.review.store import Store
from kbsum.modules.m1_dataset.split.boundary import Boundary, apply_override


def test_store_boundary_json_and_csv(tmp_path):
    s = Store(tmp_path)
    r = s.save_boundary("1", {"status": "수정", "has_summary": True, "summary_start": "2", "summary_end": "3", "body_start": "4", "body_end": ""})
    assert r["summary_start"] == 2 and r["body_end"] is None
    assert json.loads((tmp_path / "boundary.json").read_text())["1"]["status"] == "수정"
    assert "1,수정,True,2,3,4" in (tmp_path / "boundary.csv").read_text(encoding="utf-8-sig")


def test_store_no_summary_clears_pages(tmp_path):
    r = Store(tmp_path).save_boundary("1", {"status": "확인", "has_summary": False, "summary_start": 2, "summary_end": 3, "body_start": 1})
    assert r["summary_start"] is None and r["summary_end"] is None


def test_store_figures_drops_unknown_type(tmp_path):
    r = Store(tmp_path).save_figures("9", {"boxes": [{"page": 3, "type": "그래프", "bbox": [1, 2, 3, 4]},
                                                     {"page": 3, "type": "기타", "bbox": [1, 2, 3, 4]}], "reviewed_pages": [3, 3]})
    assert [b["fig_id"] for b in r["boxes"]] == ["9_p3_1"] and r["reviewed_pages"] == [3]
    assert "9_p3_1" in (tmp_path / "figures.csv").read_text(encoding="utf-8-sig")


def test_apply_override():
    auto = Boundary(has_summary=True, method="heading", summary_heading="[Summary]", summary_start=2, summary_end=2,
                    body_start=3, toc_pages=[1], has_cover=True, flags=["end_guessed"])
    b = apply_override(auto, {"status": "수정", "has_summary": True, "summary_start": 2, "summary_end": 4, "body_start": 5, "body_end": 10}, 12)
    assert (b.method, b.summary_start, b.summary_end, b.body_start) == ("manual", 2, 4, 5)
    assert b.summary_heading == "[Summary]" and b.ref_start == (11, -1.0) and b.toc_pages == [1]
    assert "end_guessed" not in b.flags and "manual_boundary" in b.flags
    nb = apply_override(auto, {"status": "확인", "has_summary": False, "body_start": 1}, 12)
    assert not nb.has_summary and nb.summary_start is None and nb.ref_start is None
