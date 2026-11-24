"""公园边界线：GeoJSON → 每页归一化折线。"""

from __future__ import annotations

import json
from pathlib import Path

from shapely.geometry import box, shape
from shapely.ops import transform

from .crs import BBox, wgs84_to_gcj02


def _rings(geom) -> list[list[list[float]]]:
    out: list[list[list[float]]] = []
    if geom.is_empty:
        return out
    if geom.geom_type == "Polygon":
        out.append([[x, y] for x, y in geom.exterior.coords])
        for interior in geom.interiors:
            out.append([[x, y] for x, y in interior.coords])
    elif geom.geom_type == "MultiPolygon":
        for poly in geom.geoms:
            out.extend(_rings(poly))
    elif geom.geom_type == "GeometryCollection":
        for part in geom.geoms:
            out.extend(_rings(part))
    return out


def attach_boundary(plan, path: Path | str, crs_name: str = "wgs84") -> None:
    file = Path(path)
    if not file.exists():
        return
    data = json.loads(file.read_text(encoding="utf-8"))
    geom = shape(data["features"][0]["geometry"] if "features" in data else data)
    if crs_name == "gcj02":
        geom = transform(lambda x, y: wgs84_to_gcj02(x, y), geom)
    for page in plan.pages:
        if page.bbox is None:
            continue
        b = page.bbox
        clipped = geom.intersection(box(b.west, b.south, b.east, b.north))
        rings = _rings(clipped)
        norm = []
        w, h = b.east - b.west, b.north - b.south
        for ring in rings:
            pts = [[(x - b.west) / w, (b.north - y) / h] for x, y in ring]
            if len(pts) > 1:
                norm.append(pts)
        if norm:
            page.extra["boundary"] = norm
