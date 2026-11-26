"""标签覆盖：地点级 labels_override.yaml 的加载与校验。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .crs import BBox, lonlat_to_mercator, mercator_to_lonlat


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


def labels_from_doc(data: dict) -> LabelsOverride:
    """把 editor 的 labels 文档（或 YAML 内容）转成 LabelsOverride。"""
    data = data or {}
    result = LabelsOverride(version=int(data.get("version", 1)))

    for section, target in (("labels", result.labels), ("poi_labels", result.poi_labels)):
        items = data.get(section) or {}
        if not isinstance(items, dict):
            raise ValueError(f"labels.{section} 不是映射")
        for key, raw in items.items():
            if not isinstance(raw, dict):
                raise ValueError(f"labels.{section}.{key} 不是映射")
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
        raise ValueError("labels.roads 不是数组")
    result.roads = [dict(item) for item in roads if isinstance(item, dict)]
    return result


POINT_LABEL_KINDS = ("water", "area")


def page_geometry(ir: dict) -> dict:
    """取当前 poster 页的经纬度 bbox 与版心 mm。"""
    page = ir["pages"][0]
    bbox = BBox.from_sequence(page["image"]["bbox"])
    paper = ir["meta"]["config"]["paper"]
    margin = float(paper.get("margins_mm", {}).get("inside", 15.0))
    content = paper.get("content", [390.0, 267.0])
    return {
        "bbox": bbox,
        "margin_mm": margin,
        "content_mm": (float(content[0]), float(content[1])),
    }


def lonlat_to_page_mm(lon: float, lat: float, geom: dict) -> tuple[float, float]:
    bbox: BBox = geom["bbox"]
    x0, y0 = lonlat_to_mercator(bbox.west, bbox.south)
    x1, y1 = lonlat_to_mercator(bbox.east, bbox.north)
    mx, my = lonlat_to_mercator(lon, lat)
    nx = (mx - x0) / (x1 - x0)
    ny = (y1 - my) / (y1 - y0)
    margin = geom["margin_mm"]
    w, h = geom["content_mm"]
    return margin + nx * w, margin + ny * h


def page_mm_to_lonlat(x_mm: float, y_mm: float, geom: dict) -> tuple[float, float]:
    bbox: BBox = geom["bbox"]
    x0, y0 = lonlat_to_mercator(bbox.west, bbox.south)
    x1, y1 = lonlat_to_mercator(bbox.east, bbox.north)
    margin = geom["margin_mm"]
    w, h = geom["content_mm"]
    nx = (x_mm - margin) / w
    ny = (y_mm - margin) / h
    mx = x0 + nx * (x1 - x0)
    my = y1 - ny * (y1 - y0)
    return mercator_to_lonlat(mx, my)


def label_catalog(place, ir: dict, overrides: LabelsOverride | None = None) -> list[dict]:
    """当前纸型下可编辑的点标签；只列水系/区域（L1）。"""
    overrides = overrides or LabelsOverride()
    data = yaml.safe_load(Path(place.pois).read_text(encoding="utf-8")) or {}
    geom = page_geometry(ir)
    out = []
    for item in data.get("pois", []):
        if item.get("feature_type", "poi") != "label":
            continue
        kind = item.get("kind", item.get("category", ""))
        if kind not in POINT_LABEL_KINDS:
            continue
        item_id = str(item.get("id", ""))
        ov = overrides.labels.get(item_id)
        lonlat = list(ov.lonlat) if ov and ov.lonlat else list(item.get("lonlat", []))
        if len(lonlat) != 2:
            continue
        text = (ov.text if ov and ov.text else item.get("name", ""))
        angle = ov.angle if ov and ov.angle is not None else float(item.get("angle", 0))
        size = ov.size if ov and ov.size is not None else float(item.get("label_size", 11))
        show = ov.show if ov else True
        x_mm, y_mm = lonlat_to_page_mm(lonlat[0], lonlat[1], geom)
        out.append({
            "id": item_id,
            "kind": kind,
            "text": text,
            "lonlat": lonlat,
            "angle": angle,
            "size": size,
            "show": show,
            "manual": bool(ov),
            "x_mm": round(x_mm, 2),
            "y_mm": round(y_mm, 2),
        })
    return out


def load_labels_override(path: Path | str | None) -> LabelsOverride:
    if not path:
        return LabelsOverride()
    p = Path(path)
    if not p.exists():
        return LabelsOverride()
    return labels_from_doc(yaml.safe_load(p.read_text(encoding="utf-8")) or {})
