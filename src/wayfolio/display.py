"""place 级显示开关：A4/A0 分开控制 POI、AMap POI、路线和边界。"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULTS = {
    "poster": True,
    "pois": True,
    "amap_pois": True,
    "amap_labels": True,
    "transit": True,
    "transit_stations": True,
    "trip": False,
    "boundary": False,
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
    section = root.get(paper.lower(), {}) or {}
    for key in DEFAULTS:
        if key in section:
            if not isinstance(section[key], bool):
                raise ValueError(f"{file.name} {paper}.{key} 必须是布尔值")
            result[key] = section[key]
    return result
