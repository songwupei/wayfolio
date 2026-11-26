"""标签覆盖：地点级 labels_override.yaml 的加载与校验。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def _lonlat(value: Any) -> tuple[float, float] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"lonlat 需要 [lon, lat]：{value}")
    lon, lat = float(value[0]), float(value[1])
    if not (-180 <= lon <= 180 and -90 < lat < 90):
        raise ValueError(f"lonlat 超出范围：{value}")
    return lon, lat


@dataclass(frozen=True)
class LabelOverride:
    id: str
    text: str | None = None
    lonlat: tuple[float, float] | None = None
    angle: float | None = None
    size: float | None = None
    show: bool = True
    manual: bool = True


@dataclass
class LabelsOverride:
    version: int = 1
    labels: dict[str, LabelOverride] = field(default_factory=dict)
    poi_labels: dict[str, LabelOverride] = field(default_factory=dict)
    roads: list[dict[str, Any]] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.labels or self.poi_labels or self.roads)


def load_labels_override(path: Path | str | None) -> LabelsOverride:
    if not path:
        return LabelsOverride()
    p = Path(path)
    if not p.exists():
        return LabelsOverride()
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    result = LabelsOverride(version=int(data.get("version", 1)))

    for section, target in (("labels", result.labels), ("poi_labels", result.poi_labels)):
        items = data.get(section) or {}
        if not isinstance(items, dict):
            raise ValueError(f"{p} 的 {section} 不是映射")
        for key, raw in items.items():
            if not isinstance(raw, dict):
                raise ValueError(f"{p} 的 {section}.{key} 不是映射")
            size = raw.get("size")
            target[str(key)] = LabelOverride(
                id=str(key),
                text=raw.get("text"),
                lonlat=_lonlat(raw.get("lonlat")),
                angle=float(raw["angle"]) if raw.get("angle") is not None else None,
                size=float(size) if size is not None else None,
                show=bool(raw.get("show", True)),
                manual=bool(raw.get("manual", True)),
            )

    roads = data.get("roads") or []
    if not isinstance(roads, list):
        raise ValueError(f"{p} 的 roads 不是数组")
    result.roads = [dict(item) for item in roads if isinstance(item, dict)]
    return result
