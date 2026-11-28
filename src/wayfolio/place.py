"""地点注册表：按 国家/省/市/公园 定位一套数据。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .paths import ROOT
REGISTRY = ROOT / "data" / "places.yaml"
PRIVATE_REGISTRY = ROOT / "data" / "places.private.yaml"


@dataclass(frozen=True)
class Place:
    id: str
    name: str
    dir: Path
    park: Path
    trip: Path
    boundary: Path
    pois: Path
    display: Path
    card: Path
    footer: Path
    transit: Path
    legend: Path
    layout: Path
    transit_label: Path
    theme_override: Path
    labels_override: Path


def _registry_places() -> dict:
    merged: dict = {}
    for path in (REGISTRY, PRIVATE_REGISTRY):
        if not path.exists():
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        merged.update(data.get("places") or {})
    return merged


def available_places() -> list[Place]:
    out = []
    for pid, item in _registry_places().items():
        base = ROOT / item["dir"]
        out.append(Place(
            id=pid,
            name=item.get("name", pid),
            dir=base,
            park=base / item.get("park", "place.yaml"),
            trip=base / item.get("trip", "trip.yaml"),
            boundary=base / item.get("boundary", "boundary.geojson"),
            pois=base / item.get("pois", "pois_amap.yaml"),
            display=base / item.get("display", "display.yaml"),
            card=base / item.get("card", "card.yaml"),
            footer=base / item.get("footer", "footer.yaml"),
            transit=base / item.get("transit", "transit.yaml"),
            legend=base / item.get("legend", "legend.yaml"),
            layout=base / item.get("layout", "layout.yaml"),
            transit_label=base / item.get("transit_label", "transit_label.yaml"),
            theme_override=base / item.get("theme_override", "theme_override.yaml"),
            labels_override=base / item.get("labels_override", "labels_override.yaml"),
        ))
    return out


def resolve_place(place_id: str) -> Place:
    for place in available_places():
        if place.id == place_id:
            if not place.park.exists():
                raise ValueError(f"地点 {place_id} 缺少 {place.park}")
            return place
    known = ", ".join(p.id for p in available_places())
    raise ValueError(f"未知地点：{place_id}（可选：{known}）")
