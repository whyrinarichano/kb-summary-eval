from kbsum.modules.m1_dataset.figures.dla import _merge, iou
from kbsum.modules.m1_dataset.figures.fig_eval import detection, values
from kbsum.modules.m1_dataset.figures.vlm import _parse


def test_iou_and_merge():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    bars = [[0, 0, 5, 50], [8, 10, 13, 50], [16, 20, 21, 50], [200, 0, 210, 10]]
    m = sorted(_merge(bars, gap=6))
    assert m == [[0, 0, 21, 50], [200, 0, 210, 10]]


def test_detection_counts_only_reviewed_pages():
    human = {"1": {"boxes": [{"page": 2, "type": "그래프", "bbox": [0, 0, 100, 100]},
                             {"page": 3, "type": "표", "bbox": [0, 0, 100, 100]}], "reviewed_pages": [2]}}
    regs = {"1": [{"page": 2, "bbox": [5, 5, 100, 100]}, {"page": 2, "bbox": [300, 300, 400, 400]},
                  {"page": 3, "bbox": [0, 0, 100, 100]}]}
    d = detection(regs, human)
    assert (d["tp"], d["fp"], d["fn"], d["pages"]) == (1, 1, 0, 1)


def test_values_against_text_layer():
    regs = {"1": [{"region_id": "a", "numbers": ["0.20", "0.14", "1,200", "5"]},
                  {"region_id": "b", "numbers": []}]}
    desc = {"a": {"data": [{"value": "0.2"}, {"value": "1200"}, {"value": "9"}, {"value": "3 (근사치)"}]},
            "b": {"data": [{"value": "10"}]}}
    v = values(regs, desc)
    assert v["regions_with_text_numbers"] == 1 and v["regions_image_only"] == 1
    assert v["value_precision"] == round(2 / 3, 4) and v["value_recall"] == 0.5


def test_parse_json_from_fenced_text():
    assert _parse('```json\n{"kind": "표"}\n```') == {"kind": "표"}
    assert _parse("no json") is None


def test_auto_type_order():
    from kbsum.modules.m1_dataset.review.types import auto_type, auto_form, issue_sub
    assert auto_type({"series": "주택·부동산시장리뷰", "n_pages": 40}, None)[0] == "정기 시황"
    assert auto_type({"series": "일반", "n_pages": 62}, None)[0] == "이슈"
    assert issue_sub({"summary_type": "issue_digest"}) == "정리형"
    assert auto_form({"pdf_creator": "Microsoft PowerPoint", "n_pages": 20}, False)[0] == "PPT 보고"
    assert auto_form({"n_pages": 62, "summary_page_start": 3, "summary_page_end": 9}, False)[0] == "장편(책)"
    assert auto_form({"n_pages": 15}, False)[0] == "리포트"
