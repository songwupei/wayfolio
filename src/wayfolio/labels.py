"""标签覆盖：地点级 labels_override.yaml 的加载与校验。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import json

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
    offset: tuple[float, float] | None = None
    show: bool = True
    manual: bool = True


@dataclass
class LabelsOverride:
    version: int = 1
    labels: dict[str, LabelOverride] = field(default_factory=dict)
    poi_labels: dict[str, LabelOverride] = field(default_factory=dict)
    roads: list[dict[str, Any]] = field(default_factory=list)
    transit: list[dict[str, Any]] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.labels or self.poi_labels or self.roads or self.transit)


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
            offset = raw.get("offset")
            target[str(key)] = LabelOverride(
                id=str(key),
                text=raw.get("text"),
                lonlat=_lonlat(raw.get("lonlat")),
                angle=float(raw["angle"]) if raw.get("angle") is not None else None,
                size=float(size) if size is not None else None,
                offset=(
                    (float(offset[0]), float(offset[1]))
                    if isinstance(offset, (list, tuple)) and len(offset) == 2
                    else None
                ),
                show=bool(raw.get("show", True)),
                manual=bool(raw.get("manual", True)),
            )

    for section, target in (("roads", result.roads), ("transit", result.transit)):
        items = data.get(section) or []
        if not isinstance(items, list):
            raise ValueError(f"labels.{section} 不是数组")
        target.extend(dict(item) for item in items if isinstance(item, dict))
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
        "dpi": float(page.get("image", {}).get("dpi", 150.0)),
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


POI_CONFIG = Path(__file__).resolve().parents[2] / "config" / "poi_layers.yaml"


def label_catalog(place, ir: dict, overrides: LabelsOverride | None = None) -> list[dict]:
    """当前纸型下可编辑的点标签：水系/区域 + 有名称的 POI。"""
    overrides = overrides or LabelsOverride()
    data = yaml.safe_load(Path(place.pois).read_text(encoding="utf-8")) or {}
    poi_cfg = {}
    if POI_CONFIG.exists():
        poi_cfg = yaml.safe_load(POI_CONFIG.read_text(encoding="utf-8")).get("layers", {})
    geom = page_geometry(ir)
    dpi = geom.get("dpi", 150.0)
    out = []
    for item in data.get("pois", []):
        ft = item.get("feature_type", "poi")
        kind = item.get("kind", item.get("category", ""))
        if ft == "label":
            if kind not in POINT_LABEL_KINDS:
                continue
            section = "labels"
            override = overrides.labels.get(str(item.get("id", "")))
        else:
            style = poi_cfg.get(item.get("category", kind), {})
            if not style.get("label"):
                continue
            section = "poi_labels"
            override = overrides.poi_labels.get(str(item.get("id", "")))
        item_id = str(item.get("id", ""))
        base_lonlat = list(item.get("lonlat", []))
        base_text = item.get("name", "")
        base_angle = float(item.get("angle", 0))
        if ft == "label":
            base_size = float(item.get("label_size", 11))
        else:
            base_size = float(poi_cfg.get(item.get("category", kind), {}).get("label_size", 10))
        lonlat = list(override.lonlat) if override and override.lonlat else list(base_lonlat)
        if len(lonlat) != 2:
            continue
        text = (override.text if override and override.text else item.get("name", ""))
        angle = override.angle if override and override.angle is not None else float(item.get("angle", 0))
        if ft == "label":
            size = override.size if override and override.size is not None else float(item.get("label_size", 11))
        else:
            style = poi_cfg.get(item.get("category", kind), {})
            size = override.size if override and override.size is not None else float(style.get("label_size", 10))
        show = override.show if override else True
        x_mm, y_mm = lonlat_to_page_mm(lonlat[0], lonlat[1], geom)
        offset = [0.0, 1.15]
        if override and override.offset is not None:
            offset = list(override.offset)
        if ft != "label":
            x_mm += offset[0] * size * 25.4 / dpi
            y_mm += offset[1] * size * 25.4 / dpi
        out.append({
            "id": item_id,
            "kind": kind,
            "type": ft,
            "section": section,
            "text": text,
            "lonlat": lonlat,
            "angle": angle,
            "size": size,
            "offset": offset,
            "show": show,
            "manual": bool(override),
            "base_text": base_text,
            "base_lonlat": base_lonlat,
            "base_angle": base_angle,
            "base_size": base_size,
            "base_offset": [0.0, 1.15],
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


def road_catalog(ir: dict, overrides: LabelsOverride | None = None) -> list[dict]:
    """可编辑的道路名：自动标注过的 + 已 manual 的。"""
    overrides = overrides or LabelsOverride()
    page = ir["pages"][0]
    image = page.get("image", {}).get("path", "")
    roads_path = (Path(__file__).resolve().parents[2] / image).parent / "roads.geojson"
    names: set[str] = set()
    if roads_path.exists():
        try:
            data = json.loads(roads_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        for feat in data.get("features", []):
            props = feat.get("properties", {})
            if props.get("label_ok") and props.get("name"):
                names.add(str(props["name"]))
    manual = {str(spec.get("name")): spec for spec in overrides.roads if spec.get("name")}
    names.update(manual)
    return [
        {
            "name": name,
            "text": str(manual.get(name, {}).get("text") or name),
            "spacing": float(manual.get(name, {}).get("spacing", 250)),
            "size": float(manual.get(name, {}).get("size", 12)),
            "show": bool(manual.get(name, {}).get("show", True)),
            "manual": name in manual,
        }
        for name in sorted(names)
    ]


def transit_catalog(ir: dict, overrides: LabelsOverride | None = None) -> list[dict]:
    overrides = overrides or LabelsOverride()
    page = ir["pages"][0]
    image = page.get("image", {}).get("path", "")
    path = (Path(__file__).resolve().parents[2] / image).parent / "transit.geojson"
    names: set[str] = set()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        for feat in data.get("features", []):
            props = feat.get("properties", {})
            if props.get("kind") in ("line-auto", "line-label") and props.get("label"):
                names.add(str(props["label"]))
    manual = {str(spec.get("name")): spec for spec in overrides.transit if spec.get("name")}
    names.update(manual)
    return [
        {
            "name": name,
            "text": str(manual.get(name, {}).get("text") or name),
            "spacing": float(manual.get(name, {}).get("spacing", 400)),
            "size": float(manual.get(name, {}).get("size", 10)),
            "show": bool(manual.get(name, {}).get("show", True)),
            "manual": name in manual,
        }
        for name in sorted(names)
    ]
