"""수집 실행.

  1) 목록 1페이지에서 총 건수와 마지막 페이지를 읽는다.
  2) 분류별 1페이지에서 분류 건수를 읽어 합이 총 건수와 맞는지 본다.
  3) 목록 전 페이지를 돌아 reportId 를 모은다(중복 제거).
  4) 상세 페이지에서 메타·웹 목차·첨부를 읽는다.
  5) 첨부 PDF를 받고 MD5와 크기를 남긴다.
  6) manifest.json 에 기대 건수와 실제 건수를 나란히 적는다. 다르면 종료코드 1.

중간에 끊겨도 다시 돌리면 이미 받은 상세와 PDF는 건너뛴다.
"""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import unquote

from tqdm import tqdm

from kbsum import __version__
from kbsum.core.http import BlockedError, PoliteClient, PoliteConfig
from kbsum.core.io.jsonl import read_jsonl, write_json, write_jsonl
from kbsum.core.logging import get_logger, setup_logging
from kbsum.modules.m1_dataset.crawl import site
from kbsum.modules.m1_dataset.crawl.config import CrawlConfig, crawl_config_from_file
from kbsum.modules.m1_dataset.crawl.parse import (
    parse_detail, parse_last_page, parse_list, parse_total,
)

log = get_logger("m1.crawl")


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _list_page(c: PoliteClient, page: int, category: str = "") -> str:
    r = c.post(
        site.LIST_PATH,
        data={"pageIndex": page, "searchCategory": category,
              "searchCondition": "", "searchKeyword": "", "viewGbn": ""},
        referer=site.BASE_URL + site.LIST_PATH,
    )
    return r.text


def _filename_from(resp_headers: Any) -> str:
    cd = resp_headers.get("Content-Disposition", "")
    if "filename=" in cd:
        return unquote(cd.split("filename=")[-1].strip().strip('"').strip(";"))
    return ""


def run_crawl(cfg: CrawlConfig) -> int:
    out = cfg.out
    out.mkdir(parents=True, exist_ok=True)
    pdf_dir = out / "pdf"
    html_dir = out / "raw_html"
    started = _now()
    t0 = time.monotonic()

    pc = PoliteConfig(delay=cfg.delay, jitter=cfg.jitter, timeout=cfg.timeout,
                      max_retries=cfg.max_retries)
    errors: list[dict[str, str]] = []
    with PoliteClient(site.BASE_URL, pc) as c:
        # 1) 총 건수, 마지막 페이지
        first = _list_page(c, 1)
        total = parse_total(first)
        last_page = parse_last_page(first) or 1
        log.info("목록 1페이지: 총 %s건, 마지막 페이지 %s", total, last_page)

        # 2) 분류별 교차 확인
        cat_counts: dict[str, Optional[int]] = {}
        if cfg.verify_categories:
            for code, name in site.CATEGORIES.items():
                cat_counts[name] = parse_total(_list_page(c, 1, code))
            log.info("분류별 건수: %s (합 %s)", cat_counts,
                     sum(v or 0 for v in cat_counts.values()))

        # 3) 목록 전 페이지
        pages = last_page if cfg.max_pages is None else min(last_page, cfg.max_pages)
        rows: dict[str, dict] = {}
        page_counts: dict[int, int] = {}
        for p in tqdm(range(1, pages + 1), desc="목록", unit="쪽"):
            html = first if p == 1 else _list_page(c, p)
            got = parse_list(html)
            page_counts[p] = len(got)
            for r in got:
                d = r.__dict__.copy()
                d["list_page"] = p
                rows.setdefault(r.report_id, d)
        write_jsonl(out / "list.jsonl", rows.values())
        log.info("목록 수집: %d건 (%d쪽)", len(rows), pages)

        # 4) 상세, 5) PDF
        done: dict[str, dict] = {}
        rep_path = out / "reports.jsonl"
        if rep_path.exists():
            for d in read_jsonl(rep_path):
                done[d["report_id"]] = d

        records: list[dict] = []
        try:
            for rid, row in tqdm(rows.items(), desc="상세·PDF", unit="건"):
                rec = done.get(rid)
                if rec is None or rec.get("detail_error"):
                    rec = _fetch_detail(c, rid, row, html_dir if cfg.save_html else None, errors)
                if cfg.download_pdf:
                    _fetch_pdfs(c, rec, pdf_dir, errors)
                records.append(rec)
                # 매 건 저장: 중간에 끊겨도 다음 실행에서 이어 받는다
                if len(records) % 20 == 0:
                    write_jsonl(rep_path, records + [v for k, v in done.items()
                                                     if k not in {x["report_id"] for x in records}])
        except BlockedError as e:
            log.error("%s", e)
            errors.append({"stage": "blocked", "error": str(e)})
        write_jsonl(rep_path, records)
        n_requests = c.n_requests

    # 6) manifest
    n_pdf_expected = sum(len(r.get("attachments", [])) for r in records)
    n_pdf_ok = sum(1 for r in records for a in r.get("attachments", []) if a.get("md5"))
    ext_counts: dict[str, int] = {}
    for r in records:
        for a in r.get("attachments", []):
            ext = Path(a.get("file_name", "")).suffix.lower() or "(없음)"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
    manifest = {
        "tool": f"kbsum {__version__}",
        "source": site.BASE_URL + site.LIST_PATH,
        "started": started,
        "finished": _now(),
        "elapsed_sec": round(time.monotonic() - t0, 1),
        "n_requests": n_requests,
        "expected": {
            "total_on_site": total,
            "last_page": last_page,
            "category_counts": cat_counts,
            "category_sum": sum(v or 0 for v in cat_counts.values()) if cat_counts else None,
        },
        "collected": {
            "pages_crawled": pages,
            "list_rows": len(rows),
            "details": sum(1 for r in records if not r.get("detail_error")),
            "reports_without_attachment": sum(1 for r in records if not r.get("attachments")),
            "reports_with_multiple_attachments": sum(1 for r in records if len(r.get("attachments", [])) > 1),
            "attachments": n_pdf_expected,
            "attachments_downloaded": n_pdf_ok,
            "attachment_extensions": ext_counts,
            "rows_per_page": page_counts,
        },
        "files": [
            {"report_id": r["report_id"], "file_sn": a["file_sn"], "path": a.get("path"),
             "bytes": a.get("bytes"), "md5": a.get("md5")}
            for r in records for a in r.get("attachments", [])
        ],
        "errors": errors,
    }
    full = cfg.max_pages is None
    ok = (not full) or (total is not None and len(rows) == total
                        and manifest["collected"]["details"] == total
                        and (not cfg.download_pdf or n_pdf_ok == n_pdf_expected))
    manifest["complete"] = ok
    write_json(out / "manifest.json", manifest)
    log.info("완료: 사이트 %s건 / 목록 %d건 / 상세 %d건 / PDF %d/%d, 요청 %d회, 오류 %d건",
             total, len(rows), manifest["collected"]["details"], n_pdf_ok, n_pdf_expected,
             n_requests, len(errors))
    return 0 if ok else 1


def _fetch_detail(c: PoliteClient, rid: str, row: dict, html_dir: Optional[Path],
                  errors: list) -> dict:
    url = site.view_url(rid)
    try:
        html = c.get(url, referer=site.BASE_URL + site.LIST_PATH).text
        if html_dir is not None:
            html_dir.mkdir(parents=True, exist_ok=True)
            (html_dir / f"{rid}.html").write_text(html, encoding="utf-8")
        d = parse_detail(rid, html).to_dict()
    except BlockedError:
        raise
    except Exception as e:  # 한 건의 실패가 전체를 멈추지 않게 한다
        log.warning("상세 실패 %s: %s", rid, e)
        errors.append({"stage": "detail", "report_id": rid, "error": str(e)})
        d = {"report_id": rid, "attachments": [], "detail_error": str(e)}
    # 목록 값은 상세가 비었을 때의 대체값으로 남긴다
    for k in ("category", "title", "author", "date", "views"):
        if not d.get(k):
            d[k] = row.get(k)
    d["list_page"] = row.get("list_page")
    d["url"] = site.BASE_URL + url
    return d


def _fetch_pdfs(c: PoliteClient, rec: dict, pdf_dir: Path, errors: list) -> None:
    rid = rec["report_id"]
    for a in rec.get("attachments", []):
        suffix = Path(a.get("file_name", "")).suffix.lower() or ".bin"
        path = pdf_dir / f"{rid}_{a['file_sn']}{suffix}"
        rel = f"pdf/{path.name}"
        if path.exists() and a.get("md5"):
            continue
        if path.exists() and path.stat().st_size > 0:
            data = path.read_bytes()
        else:
            try:
                r = c.get(site.file_url(a["atch_file_id"], a["file_sn"]),
                          referer=site.BASE_URL + site.view_url(rid))
            except BlockedError:
                raise
            except Exception as e:
                log.warning("첨부 실패 %s/%s: %s", rid, a["file_sn"], e)
                errors.append({"stage": "file", "report_id": rid, "file_sn": a["file_sn"], "error": str(e)})
                continue
            data = r.content
            a["content_type"] = r.headers.get("Content-Type", "")
            a["server_file_name"] = _filename_from(r.headers)
            pdf_dir.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        a["path"] = rel
        a["bytes"] = len(data)
        a["md5"] = hashlib.md5(data).hexdigest()
        a["is_pdf"] = data[:5] == b"%PDF-"
        if suffix == ".pdf" and not a["is_pdf"]:
            errors.append({"stage": "file", "report_id": rid, "file_sn": a["file_sn"],
                           "error": "확장자는 pdf 인데 내용이 PDF가 아닙니다"})


def crawl_from_config(path: Path) -> int:
    cfg = crawl_config_from_file(path)
    setup_logging(log_file=cfg.out / "crawl.log")
    return run_crawl(cfg)
