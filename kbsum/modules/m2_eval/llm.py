"""LLM 호출. 기본은 claude CLI headless(-p): 도구 없음, 세션 저장 없음, 설정·MCP 미적용, JSON 스키마 강제.

응답은 (모델, 시스템 프롬프트, 사용자 프롬프트, 스키마) 해시로 캐시한다. 같은 입력은 다시 부르지 않는다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kbsum.core.logging import get_logger

log = get_logger("m2.llm")


@dataclass
class LLMResult:
    data: dict[str, Any]
    cost_usd: float
    model: str
    cached: bool


class LLMError(RuntimeError):
    pass


class ClaudeCLI:
    def __init__(self, model: str, cache_dir: Path, timeout_s: int = 600, retries: int = 2, cli: str = "claude",
                 read_dir: Path | None = None):
        self.model, self.cache_dir, self.timeout_s, self.retries, self.cli = model, cache_dir, timeout_s, retries, cli
        self.read_dir = read_dir      # 주면 이 폴더의 파일(이미지)만 Read 도구로 읽게 한다
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._cwd = tempfile.mkdtemp(prefix="kbsum_llm_")     # 프로젝트 CLAUDE.md 등을 읽지 않도록 빈 폴더에서 실행

    def _key(self, system: str, user: str, schema: dict) -> str:
        h = hashlib.sha256(json.dumps([self.model, system, user, schema], ensure_ascii=False).encode()).hexdigest()
        return h[:24]

    async def call(self, system: str, user: str, schema: dict, tag: str = "") -> LLMResult:
        key = self._key(system, user, schema)
        cp = self.cache_dir / f"{tag}_{key}.json" if tag else self.cache_dir / f"{key}.json"
        if cp.exists():
            d = json.loads(cp.read_text(encoding="utf-8"))
            return LLMResult(d["data"], 0.0, d.get("model", self.model), True)
        tools = ["--tools", "Read", "--allowedTools", "Read", "--add-dir", str(self.read_dir)] if self.read_dir else ["--tools", ""]
        args = [self.cli, "-p", "--model", self.model, "--output-format", "json", *tools,
                "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "",
                "--system-prompt", system, "--json-schema", json.dumps(schema, ensure_ascii=False)]
        last = None
        for attempt in range(self.retries + 1):
            proc = None
            try:
                proc = await asyncio.create_subprocess_exec(*args, cwd=self._cwd, stdin=asyncio.subprocess.PIPE,
                                                            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                out, err = await asyncio.wait_for(proc.communicate(user.encode()), timeout=self.timeout_s)
                env = json.loads(out.decode() or "{}")
                if env.get("is_error") or not isinstance(env.get("structured_output"), dict):
                    raise LLMError(f"응답 오류: {str(env.get('result') or err.decode())[:200]}")
                model = next(iter(env.get("modelUsage") or {self.model: 0}))
                res = LLMResult(env["structured_output"], float(env.get("total_cost_usd") or 0), model, False)
                cp.write_text(json.dumps({"data": res.data, "model": model, "cost_usd": res.cost_usd}, ensure_ascii=False), encoding="utf-8")
                return res
            except (asyncio.TimeoutError, json.JSONDecodeError, LLMError) as e:
                last = e
                if proc is not None and proc.returncode is None:
                    proc.kill()
                log.warning("LLM 호출 실패 %s (시도 %d): %s", tag, attempt + 1, str(e)[:160])
                await asyncio.sleep(3 * (attempt + 1))
        raise LLMError(f"{tag}: {last}")
