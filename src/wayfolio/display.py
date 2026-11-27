"""place 级显示开关：A4/A0 分开控制 POI、AMap POI、路线和边界。"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULTS = {
    "card": True,
    "pois": True,
    "amap_pois": True,
    "amap_labels": True,
    "amap_poi_levels": [1, 2, 3],
    "amap_poi_categories": None,
    "transit_lines": None,
    "rail": False,
    "rail_lines": None,
    "rail_stations": False,
    "transit": True,
    "transit_stations": True,
    "trip": False,
    "boundary": False,
    "grid": True,
    "grid_style": "solid",
    "legend": True,
}


def load_display(path: Path | str | None, paper: str) -> dict[str, bool]:
    result = dict(DEFAULTS)
    if not path:
        return result
    file = Path(path)
    if not file.exists():
        return result
    data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    root = data.get("display", data) or {}
    section = dict(root.get(paper.lower(), {}) or {})
    # 旧配置兼容：display.<paper>.poster → card
    if "card" not in section and "poster" in section:
        section["card"] = section["poster"]
    for key in DEFAULTS:
        if key not in section:
            continue
        value = section[key]
        if key == "grid_style":
            if value not in ("solid", "dashed", "dotted"):
                raise ValueError(f"{file.name} {paper}.grid_style 只能是 solid / dashed / dotted")
        elif key == "amap_poi_levels":
            if not isinstance(value, list) or not all(isinstance(v, int) and 1 <= v <= 3 for v in value):
                raise ValueError(f"{file.name} {paper}.amap_poi_levels 必须是 [1,2,3] 的子集")
        elif key in ("amap_poi_categories", "transit_lines", "rail_lines"):
            if value is not None and (
                not isinstance(value, list) or not all(isinstance(v, str) for v in value)
            ):
                raise ValueError(f"{file.name} {paper}.{key} 必须是字符串数组或 null")
        elif not isinstance(value, bool):
            raise ValueError(f"{file.name} {paper}.{key} 必须是布尔值")
        result[key] = value
    return result
