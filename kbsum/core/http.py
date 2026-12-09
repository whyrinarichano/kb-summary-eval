"""예의 있는 HTTP 클라이언트.

서버에 부담을 주지 않고, 차단당하지 않을 만큼 천천히 받는다.
  - 요청 사이 간격(기본 1.5초)에 무작위 흔들림을 더한다. 일정한 박자로 두드리지 않는다.
  - 세션(쿠키)을 유지한다. 사이트가 주는 JSESSIONID 를 그대로 쓴다.
  - 일반 브라우저와 같은 헤더(User-Agent, Accept-Language, Referer)를 보낸다.
  - 429·5xx·타임아웃은 지수 백오프로 재시도하고, Retry-After 를 따른다.
  - 403 이 연달아 나오면 더 밀어붙이지 않고 멈춘다. 우회하지 않는다.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from kbsum.core.logging import get_logger

log = get_logger("http")

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}


class BlockedError(RuntimeError):
    """서버가 계속 거부한다. 수집을 멈춰야 한다."""


@dataclass
class PoliteConfig:
    delay: float = 1.5          # 요청 사이 최소 간격(초)
    jitter: float = 0.8         # 간격에 더할 무작위 최대값(초)
    timeout: float = 60.0
    max_retries: int = 4
    backoff: float = 5.0        # 재시도 대기 시작값(초), 매번 2배
    max_consecutive_403: int = 3


class PoliteClient:
    def __init__(self, base_url: str, cfg: Optional[PoliteConfig] = None):
        self.cfg = cfg or PoliteConfig()
        self.client = httpx.Client(
            base_url=base_url,
            headers=BROWSER_HEADERS,
            timeout=self.cfg.timeout,
            follow_redirects=True,
        )
        self._last = 0.0
        self._n403 = 0
        self.n_requests = 0

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def _wait(self) -> None:
        gap = self.cfg.delay + random.uniform(0, self.cfg.jitter)
        elapsed = time.monotonic() - self._last
        if elapsed < gap:
            time.sleep(gap - elapsed)

    def request(self, method: str, url: str, *, referer: Optional[str] = None, **kw: Any) -> httpx.Response:
        headers = dict(kw.pop("headers", {}) or {})
        if referer:
            headers["Referer"] = referer
        wait = self.cfg.backoff
        for attempt in range(self.cfg.max_retries + 1):
            self._wait()
            self._last = time.monotonic()
            self.n_requests += 1
            try:
                r = self.client.request(method, url, headers=headers, **kw)
            except (httpx.TimeoutException, httpx.TransportError) as e:
                log.warning("네트워크 오류 %s %s (%s), %.0f초 후 재시도", method, url, e, wait)
                time.sleep(wait)
                wait *= 2
                continue
            if r.status_code == 403:
                self._n403 += 1
                if self._n403 >= self.cfg.max_consecutive_403:
                    raise BlockedError(f"403 이 {self._n403}번 연달아 나왔습니다. 수집을 멈춥니다: {url}")
                log.warning("403 %s, %.0f초 쉬고 다시 시도", url, wait * 2)
                time.sleep(wait * 2)
                wait *= 2
                continue
            self._n403 = 0
            if r.status_code == 429 or r.status_code >= 500:
                ra = r.headers.get("Retry-After")
                pause = float(ra) if ra and ra.isdigit() else wait
                log.warning("%s %s, %.0f초 후 재시도", r.status_code, url, pause)
                time.sleep(pause)
                wait *= 2
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"재시도 {self.cfg.max_retries}회 실패: {method} {url}")

    def get(self, url: str, **kw: Any) -> httpx.Response:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw: Any) -> httpx.Response:
        return self.request("POST", url, **kw)
