"""图例可见性掩码与图层一致性。

`legend_hidden` 存的是图层 key，例如：
  poi.category.sight / poi.level.1 / transit.line.M4 / transit.stations
它只覆盖图例的 show，不复制图例内容。
"""

from __future__ import annotations

import copy
import re
from pathlib import Path

import yaml

_LINE_RE = re.compile(r"(\d+)\s*号线")


def _icon_stem(item: dict) -> str:
    return Path(str(item.get("icon", ""))).stem.lower()


def category_key(item: dict) -> str | None:
    if item.get("layer"):
        return str(item["layer"])
    if item.get("category"):
        return f"poi.category.{item['category']}"
    stem = _icon_stem(item)
    if stem == "metro":
        return "transit.stations"
    if stem:
        return f"poi.category.{stem}"
    return None


def transit_key(item: dict) -> str | None:
    if item.get("layer"):
        return str(item["layer"])
    if item.get("line"):
        return f"transit.line.{item['line']}"
    m = _LINE_RE.search(str(item.get("label", "")))
    if m:
        return f"transit.line.M{m.group(1)}"
    return None


def level_key(item: dict) -> str | None:
    if item.get("layer"):
        return str(item["layer"])
    levels = item.get("levels")
    if isinstance(levels, list) and levels:
        if levels == [1]:
            return "poi.level.1"
        if any(x in (2, 3) for x in levels):
            return "poi.level.2-3"
    return None


def legend_layer_keys(legend: dict, only_visible: bool = False) -> list[tuple[str, str]]:
    """返回 (layer_key, label) 列表，按图例显示顺序。"""
    out: list[tuple[str, str]] = []
    if legend.get("show", True) is False:
        return out

    def add(key: str | None, label: str, show: bool) -> None:
        if key and (show or not only_visible):
            out.append((key, label))

    levels = legend.get("levels") or {}
    level_show = levels.get("show", True)
    for index, item in enumerate(levels.get("items") or []):
        fallback = "poi.level.1" if index == 0 else "poi.level.2-3"
        add(level_key(item) or fallback, item.get("label", ""), level_show and item.get("show", True))
    cats = legend.get("categories") or {}
    cat_show = cats.get("show", True)
    for item in cats.get("items") or []:
        add(category_key(item), item.get("label", ""), cat_show and item.get("show", True))
    transit = legend.get("transit") or {}
    transit_show = transit.get("show", True)
    for item in transit.get("items") or []:
        add(transit_key(item), item.get("label", ""), transit_show and item.get("show", True))
    grid = legend.get("grid") or {}
    if grid.get("show", True):
        add("grid", grid.get("label", "网格格线"), True)
    boundary = legend.get("boundary") or {}
    if boundary.get("show", False):
        add("boundary", boundary.get("label", "公园边界"), True)
    return out


def layer_visible(key: str, display: dict) -> bool:
    if key == "grid":
        return bool(display.get("grid", True))
    if key == "boundary":
        return bool(display.get("boundary", False))
    if key.startswith("poi.category."):
        if not display.get("amap_pois", True):
            return False
        cats = display.get("amap_poi_categories")
        if cats is None:
            return True
        return key.split(".", 2)[2] in cats
    if key == "poi.level.1":
        return 1 in (display.get("amap_poi_levels") or [1, 2, 3])
    if key == "poi.level.2-3":
        levels = display.get("amap_poi_levels") or [1, 2, 3]
        return 2 in levels or 3 in levels
    if key == "transit.stations":
        return bool(display.get("transit", True)) and bool(display.get("transit_stations", True))
    if key.startswith("transit.line."):
        if not display.get("transit", True):
            return False
        lines = display.get("transit_lines")
        if lines is None:
            return True
        return key.split(".", 2)[2] in lines
    return True


def apply_hidden(legend: dict, hidden: list[str] | set[str] | None) -> dict:
    hidden = set(hidden or [])
    out = copy.deepcopy(legend)
    if not hidden:
        return out
    levels = out.get("levels") or {}
    for item in levels.get("items") or []:
        key = level_key(item)
        if key in hidden:
            item["show"] = False
    cats = out.get("categories") or {}
    for item in cats.get("items") or []:
        key = category_key(item)
        if key in hidden:
            item["show"] = False
    transit = out.get("transit") or {}
    for item in transit.get("items") or []:
        key = transit_key(item)
        if key in hidden:
            item["show"] = False
    if "grid" in hidden:
        out.setdefault("grid", {})["show"] = False
    if "boundary" in hidden:
        out.setdefault("boundary", {})["show"] = False
    return out


def conflicts(
    legend: dict,
    displays: dict[str, dict],
    hidden: list[str] | set[str] | None = None,
) -> list[str]:
    """基础图例可见项中，任一纸型的图层不可见、且未被 mask 隐藏的 key。"""
    hidden_keys = set(hidden or [])
    visible = []
    for key, _label in legend_layer_keys(legend, only_visible=True):
        if key in hidden_keys:
            continue
        if any(not layer_visible(key, display) for display in displays.values()):
            visible.append(key)
    return sorted(set(visible))


def load_legend(path: Path | str | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return data.get("legend", data) or {}
