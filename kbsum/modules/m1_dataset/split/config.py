"""분리·정제 설정. module1_dataset_build/configs/run_split_*.yaml 이 입력의 전부다."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from kbsum.core.config_file import ConfigError, check_keys, load_yaml

KEYS = {"reports_dir", "out", "ids", "sample", "write_individual", "overrides", "figures", "figure_descriptions",
        "layout", "layout_table_min_score", "inline_figures"}
SAMPLE_KEYS = {"n", "seed", "exclude"}


@dataclass
class SampleSpec:
    n: int
    seed: int = 42
    exclude: list[Path] = field(default_factory=list)   # 이미 쓴 표본(dataset.json)의 보고서는 뺀다


@dataclass
class SplitConfig:
    reports_dir: Path
    out: Path
    ids: Optional[list[str]] = None
    sample: Optional[SampleSpec] = None
    write_individual: bool = True
    overrides: Optional[Path] = None             # 경계 검수 결과 (review/boundary.json)
    figures: Optional[Path] = None               # 표·그래프·이미지 상자 (review/figures.json)
    figure_descriptions: Optional[Path] = None   # 상자 해석 결과 (kbsum figures 출력)
    layout: Optional[Path] = None                # 레이아웃 탐지 결과 (kbsum dla, layout: all). 있으면 DLA 기반 정제
    layout_table_min_score: float = 0.65         # 이 값 미만 표 상자는 쓰지 않는다 (fig-refine 과 같은 기준)
    inline_figures: str = "none"                 # 본문에 도표 메타데이터 줄을 끼워 넣기: none / text(글자층) / described(해석 결과)


def _abs(base: Path, p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else (base / q).resolve()


def split_config_from_file(path: Path) -> SplitConfig:
    d = load_yaml(path)
    check_keys(d, KEYS, str(path))
    for k in ("reports_dir", "out"):
        if k not in d:
            raise ConfigError(f"{path}: {k} 가 필요합니다")
    if bool(d.get("ids")) == bool(d.get("sample")):
        raise ConfigError(f"{path}: ids 와 sample 중 하나만 주세요")
    base = path.parent
    sample = None
    if d.get("sample"):
        s = d["sample"]
        check_keys(s, SAMPLE_KEYS, f"{path}: sample")
        sample = SampleSpec(n=int(s["n"]), seed=int(s.get("seed", 42)),
                            exclude=[_abs(base, x) for x in s.get("exclude", [])])
    return SplitConfig(
        reports_dir=_abs(base, d["reports_dir"]),
        out=_abs(base, d["out"]),
        ids=(["all"] if d["ids"] == "all" else [str(x) for x in d["ids"]]) if d.get("ids") else None,
        sample=sample,
        write_individual=bool(d.get("write_individual", True)),
        overrides=_abs(base, d["overrides"]) if d.get("overrides") else None,
        figures=_abs(base, d["figures"]) if d.get("figures") else None,
        figure_descriptions=_abs(base, d["figure_descriptions"]) if d.get("figure_descriptions") else None,
        layout=_abs(base, d["layout"]) if d.get("layout") else None,
        layout_table_min_score=float(d.get("layout_table_min_score", 0.65)),
        inline_figures=str(d.get("inline_figures", "none")),
    )
