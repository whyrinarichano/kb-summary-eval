"""상자 해석: figures.json → crops/*.png → figures_described.json.

LLM은 잘라낸 이미지만 보고 답한다(쪽 본문을 주지 않는다: 이미지에 없는 내용을 지어내지 않게).
사람이 적은 제목(label)은 참고로만 준다. 결과는 fig_id 를 키로 저장하고, split 이 레코드의 figures 에 붙인다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

from kbsum.core.config_file import ConfigError, check_keys, load_yaml
from kbsum.core.io.jsonl import write_json
from kbsum.core.logging import get_logger
from kbsum.modules.m2_eval.llm import ClaudeCLI, LLMError

log = get_logger("m1.figures")
KEYS = {"dataset", "pdf_root", "figures", "out", "crops_dir", "model", "concurrency", "dpi"}
PROMPT_VERSION = "0.1"
SYSTEM = ("너는 금융 연구보고서의 표·그래프·이미지를 읽어 텍스트로 옮기는 도구다. 이미지에 실제로 보이는 것만 쓴다. "
          "읽을 수 없는 값은 지어내지 말고 빼거나 '판독 불가'라고 쓴다. 출력은 지정한 JSON 스키마만 따른다.")
SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["표", "그래프", "이미지"]},
        "chart_type": {"type": "string"},
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "data": {"type": "array", "items": {"type": "object", "properties": {
            "label": {"type": "string"}, "value": {"type": "string"}, "unit": {"type": "string"}, "period": {"type": "string"}},
            "required": ["label", "value", "unit", "period"]}},
        "text": {"type": "string"},
        "source": {"type": "string"},
        "confidence": {"type": "string", "enum": ["상", "중", "하"]},
    },
    "required": ["kind", "chart_type", "title", "summary", "data", "text", "source", "confidence"],
}


SCHEMA_DENSE = {**SCHEMA, "properties": {**SCHEMA["properties"], "trend": {"type": "array", "items": {"type": "object", "properties": {
    "series": {"type": "string"}, "period": {"type": "string"}, "direction": {"type": "string", "enum": ["상승", "하락", "보합", "등락"]},
    "start": {"type": "string"}, "end": {"type": "string"}}, "required": ["series", "period", "direction", "start", "end"]}}},
    "required": SCHEMA["required"] + ["trend"]}
DENSE = """
이 그래프는 한 문장으로 뭉뚱그리지 말고 구간별로 촘촘하게 읽어라.
- summary: 첫 문장은 전체 흐름. 이어서 방향이 바뀌는 구간을 시간 순서대로 쓴다(언제부터 언제까지 상승/하락/보합이었고, 전환점의 값은 얼마인지). 계열이 여러 개면 계열끼리 엇갈리는 구간, 격차가 벌어지거나 좁혀지는 구간도 쓴다. 최대 6문장.
- trend: 계열마다 방향이 바뀌는 구간을 나눠 적는다. series(계열 이름), period(구간: 시작~끝 시점), direction(상승/하락/보합/등락), start(구간 시작 값), end(구간 끝 값). 최대 12개. 시계열이 아닌 그래프(항목 비교 막대, 원)는 빈 배열로 둔다.
- data: 각 계열의 시작 값, 최고점, 최저점, 전환점, 마지막 값을 반드시 포함한다. 최대 30개.
- 눈금으로 추정한 값은 값 뒤에 '(근사치)'를 붙인다. 읽을 수 없으면 지어내지 말고 뺀다.
"""


def prompt_dense(img: Path, box: dict) -> str:
    return prompt(img, box) + DENSE


def prompt(img: Path, box: dict) -> str:
    return f"""Read 도구로 이 이미지 파일을 열어라: {img}

이 이미지는 연구보고서의 한 쪽에서 사람이 '{box['type']}'(으)로 표시해 잘라낸 영역이다.{f" 사람이 적은 제목: {box['label']}" if box.get('label') else ""}

상자에 그림 바깥의 본문 문단이 섞여 들어왔으면 그 문단은 무시하고 그림·표 자체만 읽어라.

아래를 채워라.
- kind: 표 / 그래프 / 이미지. chart_type: 막대, 꺾은선, 원, 표, 지도, 사진, 도식 등.
- title: 이미지 안의 제목 그대로(없으면 빈 문자열).
- summary: 이 그림이 말하는 핵심 메시지 1~3문장. 추세·비교·최댓값처럼 이미지에서 읽히는 것만.
- data: 주요 수치 최대 20개. 각 항목은 label(대상·계열), value(값 그대로), unit(단위), period(시점). 표는 핵심 행 위주.
- text: 이미지 안의 글자 중 범례·축·주석을 짧게 옮김(200자 이내).
- source: 이미지 안의 출처 표기(없으면 빈 문자열).
- confidence: 판독 확신도 상/중/하.
"""


def crop(pdf: Path, box: dict, out: Path, dpi: int) -> Path:
    import pymupdf
    out.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(json.dumps([str(pdf.name), box["page"], box["bbox"], dpi]).encode()).hexdigest()[:10]
    p = out / f"{box['fig_id']}_{h}.png"
    if not p.exists():
        doc = pymupdf.open(pdf)
        doc[box["page"] - 1].get_pixmap(dpi=dpi, clip=pymupdf.Rect(*box["bbox"])).save(p)
    return p


async def _run(jobs: list[tuple[dict, Path]], llm: ClaudeCLI, conc: int, dense: bool = False) -> tuple[dict, list]:
    sem = asyncio.Semaphore(conc)
    out, fails = {}, []

    async def one(box, img):
        async with sem:
            try:
                r = await (llm.call(SYSTEM, prompt_dense(img, box), SCHEMA_DENSE, tag=box["fig_id"] + "_dense") if dense
                           else llm.call(SYSTEM, prompt(img, box), SCHEMA, tag=box["fig_id"]))
                out[box["fig_id"]] = {**r.data, "model": r.model, "prompt_version": "0.2-dense" if dense else PROMPT_VERSION, "crop": img.name}
            except LLMError as e:
                fails.append({"fig_id": box["fig_id"], "error": str(e)[:300]})
                log.error("실패 %s: %s", box["fig_id"], str(e)[:200])
    await asyncio.gather(*(one(b, i) for b, i in jobs))
    return out, fails


def describe(dataset: Path, pdf_root: Path, figures: Path, out: Path, crops_dir: Path, model: str, conc: int, dpi: int) -> int:
    recs = {r["report_id"]: r for r in json.loads(dataset.read_text(encoding="utf-8"))}
    figs = json.loads(figures.read_text(encoding="utf-8")) if figures.exists() else {}
    jobs = []
    for rid, v in figs.items():
        for b in v.get("boxes", []):
            jobs.append((b, crop(pdf_root / recs[rid]["pdf_path"], b, crops_dir, dpi)))
    log.info("상자 %d개 해석, 모델 %s", len(jobs), model)
    llm = ClaudeCLI(model=model, cache_dir=crops_dir / "cache", read_dir=crops_dir)
    res, fails = asyncio.run(_run(jobs, llm, conc))
    prev = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    prev.update(res)
    live = {b["fig_id"] for _, v in figs.items() for b in v.get("boxes", [])}
    write_json(out, {k: v for k, v in sorted(prev.items()) if k in live})   # 지운 상자의 해석은 버린다
    log.info("해석 완료 %d개, 실패 %d개 → %s", len(res), len(fails), out)
    return 0 if not fails else 1


def figures_from_config(path: Path) -> int:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("dataset", "pdf_root", "figures", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")
    base = path.parent

    def rp(x):
        return Path(x) if Path(x).is_absolute() else (base / x).resolve()
    out = rp(d["out"])
    return describe(rp(d["dataset"]), rp(d["pdf_root"]), rp(d["figures"]), out,
                    rp(d.get("crops_dir") or str(out.parent / "crops")), d.get("model", "sonnet"),
                    int(d.get("concurrency", 4)), int(d.get("dpi", 200)))
