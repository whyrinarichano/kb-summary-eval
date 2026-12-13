"""수집 설정. module1_dataset_build/configs/run_crawl.yaml 이 입력의 전부다."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml

KEYS = {
    "out", "max_pages", "download_pdf", "save_html", "verify_categories",
    "delay", "jitter", "timeout", "max_retries",
}


@dataclass
class CrawlConfig:
    out: Path
    max_pages: Optional[int] = None     # 시험용. 없으면 마지막 페이지까지
    download_pdf: bool = True
    save_html: bool = True              # 상세 HTML 원본 보관(재파싱용, 저장소에는 안 올림)
    verify_categories: bool = True      # 분류별 건수 합이 전체와 맞는지 교차 확인
    delay: float = 1.5
    jitter: float = 0.8
    timeout: float = 60.0
    max_retries: int = 4


def crawl_config_from_file(path: Path) -> CrawlConfig:
    data = load_yaml(path)
    check_keys(data, KEYS, str(path))
    if "out" not in data:
        raise ConfigError(f"{path}: out 이 필요합니다")
    out = Path(data.pop("out"))
    if not out.is_absolute():
        out = (path.parent / out).resolve()
    cfg = CrawlConfig(out=out, **data)
    if cfg.delay < 1.0:
        raise ConfigError("delay 는 1.0초 이상이어야 합니다. 서버에 부담을 주지 않기 위해서입니다")
    return cfg
