"""YAML 설정 파일 읽기.

모르는 키는 오류로 멈춘다. 오타가 조용히 기본값으로 도는 것을 막기 위해서다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml


class ConfigError(ValueError):
    pass


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigError(f"설정 파일이 없습니다: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"설정 파일의 최상위는 key: value 여야 합니다: {path}")
    return data


def check_keys(data: Mapping[str, Any], allowed: Iterable[str], where: str) -> None:
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise ConfigError(f"{where}: 모르는 키 {unknown}. 쓸 수 있는 키: {sorted(allowed)}")
