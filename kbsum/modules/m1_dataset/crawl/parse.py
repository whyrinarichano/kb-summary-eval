"""목록·상세 HTML 파싱. 네트워크 없이 테스트할 수 있게 순수 함수로 둔다."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Optional

from bs4 import BeautifulSoup

_ID_RE = re.compile(r"reportId=(\d+)")
_LAST_RE = re.compile(r"fn_linkPage\((\d+)\);return false;\"\s*class=\"next_paging\"")
_PAGE_RE = re.compile(r"fn_linkPage\((\d+)\)")
_DOWN_RE = re.compile(r"fn_downFile\('([^']+)'\s*,\s*'(\d+)'\)")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass
class ListRow:
    report_id: str
    category: str
    title: str
    author: str
    date: str
    views: Optional[int]


@dataclass
class Attachment:
    atch_file_id: str
    file_sn: str
    file_name: str


@dataclass
class Detail:
    report_id: str
    category: str
    title: str
    date: str
    author: str
    views: Optional[int]
    web_toc: str
    attachments: list[Attachment] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _int(s: str) -> Optional[int]:
    s = re.sub(r"[^\d]", "", s or "")
    return int(s) if s else None


def parse_list(html: str) -> list[ListRow]:
    """리스트형 표(table tbody tr)의 행을 읽는다.

    응답에는 카드형과 리스트형이 함께 들어 있다. 표만 읽고, reportId 로 중복을 뺀다.
    "번호" 열은 페이지마다 다시 시작하므로 쓰지 않는다.
    """
    sp = BeautifulSoup(html, "html.parser")
    rows: list[ListRow] = []
    seen: set[str] = set()
    for tr in sp.select("table tbody tr"):
        tds = tr.find_all("td")
        a = tr.select_one("td.tit a") or tr.find("a")
        if len(tds) < 6 or a is None:
            continue
        m = _ID_RE.search(a.get("href", ""))
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        rows.append(ListRow(
            report_id=m.group(1),
            category=tds[1].get_text(strip=True),
            title=a.get_text(strip=True),
            author=tds[3].get_text(strip=True),
            date=tds[4].get_text(strip=True),
            views=_int(tds[5].get_text(strip=True)),
        ))
    return rows


def parse_total(html: str) -> Optional[int]:
    """1페이지 첫 행의 "번호"가 총 건수다(내림차순 번호)."""
    sp = BeautifulSoup(html, "html.parser")
    tr = sp.select_one("table tbody tr")
    if tr is None:
        return None
    td = tr.find("td")
    return _int(td.get_text(strip=True)) if td else None


def parse_last_page(html: str) -> Optional[int]:
    m = _LAST_RE.search(html)
    if m:
        return int(m.group(1))
    pages = [int(x) for x in _PAGE_RE.findall(html)]
    return max(pages) if pages else None


def parse_detail(report_id: str, html: str) -> Detail:
    sp = BeautifulSoup(html, "html.parser")
    tit = sp.select_one(".viewWrap .viewTit") or sp.select_one(".viewTit")
    if tit is None:
        raise ValueError(f"상세 페이지 구조가 다릅니다(.viewTit 없음): reportId={report_id}")
    cat = tit.find("span")
    h3 = tit.find("h3")
    dl = tit.find("dl")
    date, author, views = "", "", None
    if dl is not None:
        dd = [d.get_text(" ", strip=True) for d in dl.find_all("dd")]
        dt = dl.find("dt")
        author = dt.get_text(strip=True) if dt else ""
        for t in dd:
            if _DATE_RE.fullmatch(t):
                date = t
            elif "조회" in t:
                views = _int(t)
    cont = sp.select_one(".viewWrap .viewCont") or sp.select_one(".viewCont")
    toc = ""
    if cont is not None:
        lines = [ln.strip().replace("\xa0", " ") for ln in cont.get_text("\n").split("\n")]
        toc = "\n".join(ln for ln in lines if ln)
    atts: list[Attachment] = []
    for a in sp.select(".viewWrap .attaFile a") or sp.select(".attaFile a"):
        m = _DOWN_RE.search(a.get("href", ""))
        if m:
            atts.append(Attachment(m.group(1), m.group(2), a.get_text(strip=True)))
    return Detail(
        report_id=report_id,
        category=cat.get_text(strip=True) if cat else "",
        title=h3.get_text(strip=True) if h3 else "",
        date=date,
        author=author,
        views=views,
        web_toc=toc,
        attachments=atts,
    )
