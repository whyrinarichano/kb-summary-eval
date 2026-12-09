"""KB 경영연구소 연구보고서 탭의 주소와 분류 코드.

2026-12-09 사전조사(00기획/02_KB_데이터_사전조사.md)에서 확인한 값이다.
"""

BASE_URL = "https://www.kbfg.com"
LIST_PATH = "/kbresearch/report/reportList.do"
VIEW_PATH = "/kbresearch/report/reportView.do"
FILE_PATH = "/kbresearch/cmm/fms/FileDown.do"

PAGE_SIZE = 9

# searchCategory 코드 → 분류명
CATEGORIES = {
    "106": "거시/경제",
    "107": "글로벌",
    "103": "부동산",
    "102": "산업일반",
    "105": "고객/디지털",
}


def view_url(report_id: str) -> str:
    return f"{VIEW_PATH}?reportId={report_id}"


def file_url(atch_file_id: str, file_sn: str) -> str:
    return f"{FILE_PATH}?atchFileId={atch_file_id}&fileSn={file_sn}"
