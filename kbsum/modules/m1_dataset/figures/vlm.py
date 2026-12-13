"""DLA 영역 해석(VLM): regions.json → 영역 이미지 → regions_described.json.

백엔드
  openai  OpenAI 호환 서버. GPU 서버(RunPod·Colab)에서 vLLM 으로 띄운 오픈 VLM(Qwen2.5-VL 등)에 붙는다.
          사내 문서 파싱 엔진의 해석 단계(DLA 뒤 VLM)와 같은 구조다
  claude  claude CLI (describe.py 와 같은 방식). GPU 없이 소량 비교·검증용

프롬프트와 출력 스키마는 describe.py 와 같다(사람 상자 해석과 결과를 같은 형식으로 비교하려고).
영역 글자층(text)은 VLM에 주지 않는다. 글자층은 이후 fig_eval 에서 VLM이 읽은 수치를 검증하는 정답으로 쓴다.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger
from kbsum.modules.m1_dataset.figures.describe import PROMPT_VERSION, SCHEMA, SYSTEM

log = get_logger("m1.vlm")
KEYS = {"dataset", "pdf_root", "regions", "out", "crops_dir", "backend", "base_url", "model", "api_key_env",
        "concurrency", "dpi", "ids", "max_regions", "timeout_s", "detail", "kinds"}


def user_prompt(reg: dict) -> str:
    cap = f" 쪽 위 캡션: {reg['caption']}" if reg.get("caption") else ""
    return f"""이 이미지는 금융 연구보고서 한 쪽에서 자동으로 찾은 '{reg['kind']}' 영역이다.{cap}
영역에 본문 문단이 섞여 있으면 무시하고 그림·표 자체만 읽어라.
아래 JSON 스키마를 채워 JSON 하나만 출력하라.
- kind: 표 / 그래프 / 이미지. chart_type: 막대, 꺾은선, 원, 표, 지도, 사진, 도식 등
- title: 이미지 안 제목 그대로(없으면 빈 문자열)
- summary: 핵심 메시지 1~3문장. 이미지에서 읽히는 추세·비교·최댓값만
- data: 주요 수치 최대 20개. label, value(보이는 그대로), unit, period. 눈금으로 추정한 값은 value 뒤에 '(근사치)'
- text: 범례·축·주석을 짧게(200자 이내). source: 출처 표기. confidence: 상/중/하
스키마: {json.dumps(SCHEMA, ensure_ascii=False)}"""


def crop_region(pdf: Path, reg: dict, out: Path, dpi: int) -> Path:
    import pymupdf
    out.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(json.dumps([pdf.name, reg["page"], reg["bbox"], dpi]).encode()).hexdigest()[:10]
    p = out / f"{reg['region_id']}_{h}.png"
    if not p.exists():
        doc = pymupdf.open(pdf)
        doc[reg["page"] - 1].get_pixmap(dpi=dpi, clip=pymupdf.Rect(*reg["bbox"])).save(p)
        doc.close()
    return p


def _parse(text: str) -> Optional[dict]:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{"):]
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < 0:
        return None
    try:
        return json.loads(t[i:j + 1])
    except json.JSONDecodeError:
        return None


class OpenAIVLM:
    """OpenAI 호환 /v1/chat/completions. vLLM 은 response_format json_schema 로 출력 형식을 강제할 수 있다."""

    def __init__(self, base_url: str, model: str, api_key: Optional[str], timeout_s: float, cache_dir: Path):
        import httpx
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.cache = model, cache_dir
        self.cache.mkdir(parents=True, exist_ok=True)
        self.client = httpx.AsyncClient(timeout=timeout_s, headers={"Authorization": f"Bearer {api_key or 'EMPTY'}"})

    async def call(self, img: Path, prompt: str) -> dict[str, Any]:
        key = hashlib.sha256(json.dumps([self.model, PROMPT_VERSION, img.name, prompt]).encode()).hexdigest()[:24]
        cp = self.cache / f"{key}.json"
        if cp.exists():
            return json.loads(cp.read_text(encoding="utf-8"))
        b64 = base64.b64encode(img.read_bytes()).decode()
        body = {"model": self.model, "temperature": 0, "max_tokens": 1200,
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": [
                                 {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                                 {"type": "text", "text": prompt}]}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "figure", "schema": SCHEMA}}}
        last = None
        for attempt in range(3):
            try:
                r = await self.client.post(self.url, json=body)
                r.raise_for_status()
                j = r.json()
                data = _parse(j["choices"][0]["message"]["content"])
                if data is None:
                    raise ValueError("JSON 파싱 실패")
                out = {**data, "model": self.model, "usage": j.get("usage", {})}
                cp.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
                return out
            except Exception as e:      # noqa: BLE001 - 서버 오류·파싱 오류 모두 재시도
                last = e
                await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"VLM 호출 실패: {last}")


async def _run(jobs, vlm, conc: int):
    sem = asyncio.Semaphore(conc)
    out, fails = {}, []

    async def one(reg, img):
        async with sem:
            try:
                r = await vlm.call(img, user_prompt(reg))
                out[reg["region_id"]] = {**r, "prompt_version": PROMPT_VERSION, "crop": img.name}
            except Exception as e:      # noqa: BLE001
                fails.append({"region_id": reg["region_id"], "error": str(e)[:300]})
    await asyncio.gather(*(one(r, i) for r, i in jobs))
    return out, fails


def run_vlm(dataset: Path, pdf_root: Path, regions: Path, out: Path, crops_dir: Path, backend: str, base_url: Optional[str],
            model: str, api_key: Optional[str], conc: int, dpi: int, ids: Optional[list[str]], max_regions: Optional[int],
            timeout_s: float, dense: bool = False, kinds: Optional[list[str]] = None) -> int:
    import time
    recs = {r["report_id"]: r for r in json.loads(dataset.read_text(encoding="utf-8"))}
    regs = json.loads(regions.read_text(encoding="utf-8"))
    jobs = []
    for rid, rs in regs.items():
        if ids and rid not in ids:
            continue
        for g in rs:
            if kinds and g["kind"] not in kinds:
                continue
            jobs.append((g, crop_region(pdf_root / recs[rid]["pdf_path"], g, crops_dir, dpi)))
    if max_regions:
        jobs = jobs[:max_regions]
    log.info("영역 %d개 해석, 백엔드 %s, 모델 %s", len(jobs), backend, model)
    t0 = time.time()
    if backend == "openai":
        if not base_url:
            raise ConfigError("backend: openai 는 base_url 이 필요합니다 (예: https://<pod>-8000.proxy.runpod.net/v1)")
        res, fails = asyncio.run(_run(jobs, OpenAIVLM(base_url, model, api_key, timeout_s, crops_dir / "cache_vlm"), conc))
    elif backend == "claude":
        from kbsum.modules.m1_dataset.figures.describe import _run as claude_run
        from kbsum.modules.m2_eval.llm import ClaudeCLI
        boxes = [({**g, "fig_id": g["region_id"], "type": g["kind"], "label": g.get("caption", "")}, img) for g, img in jobs]
        res, fails = asyncio.run(claude_run(boxes, ClaudeCLI(model=model, cache_dir=crops_dir / "cache", read_dir=crops_dir, timeout_s=int(timeout_s)), conc, dense))
    else:
        raise ConfigError("backend 는 openai 또는 claude")
    el = time.time() - t0
    prev = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    prev.update(res)
    write_json(out, prev)
    log.info("해석 %d개, 실패 %d개, %.0f초 (영역당 %.2f초) → %s", len(res), len(fails), el, el / max(1, len(jobs)), out)
    if fails:
        write_json(out.with_name(out.stem + "_failed.json"), fails)
    return 0 if not fails else 1


def vlm_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "pdf_root", "regions", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (path.parent / x).resolve()
    out = rp(d["out"])
    ids = d.get("ids")
    return run_vlm(rp(d["dataset"]), rp(d["pdf_root"]), rp(d["regions"]), out, rp(d.get("crops_dir") or str(out.parent / "crops_dla")),
                   d.get("backend", "openai"), d.get("base_url") or os.getenv("VLM_BASE_URL"),
                   d.get("model", "Qwen/Qwen2.5-VL-7B-Instruct"), os.getenv(d.get("api_key_env", "VLM_API_KEY")),
                   int(d.get("concurrency", 16)), int(d.get("dpi", 200)), None if ids in (None, "all") else [str(x) for x in ids],
                   d.get("max_regions"), float(d.get("timeout_s", 180)), d.get("detail") == "dense", d.get("kinds"))
