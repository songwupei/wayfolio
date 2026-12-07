"""英文版（作品集）的文案本地化。

只改「人写的文案」，不动地图坐标与几何：

- 标题卡：`title.text_en` / `subtitle.text_en`，回退到公园 `name_en`；
- 图例：分类名、地铁线名、地铁站/边界/网格等固定文案；
- 数据里可以逐条给 `label_en`，优先级最高。

中文版原样返回，不做任何改动。
"""

from __future__ import annotations

import copy
import re

CATEGORY_EN = {
    "entrance": "Entrance",
    "sight": "Sights",
    "bridge": "Bridge",
    "service": "Visitor Center",
    "dock": "Boat Dock",
    "playground": "Playground",
    "food": "Food",
    "parking": "Parking",
    "bus": "Bus Stop",
    "toilet": "Restroom",
    "shop": "Shop",
    "metro": "Metro Station",
}
LEVEL_EN = {"1": "Level 1 POIs", "2-3": "Level 2–3 POIs"}
LINE_RE = re.compile(r"^\s*(\d+)\s*号线\s*$")


def line_label_en(item: dict) -> str | None:
    """地铁线名：`label_en` > `Line N`（从 label/line id 推）。"""
    if item.get("label_en"):
        return str(item["label_en"])
    label = str(item.get("label") or "")
    match = LINE_RE.match(label)
    if match:
        return f"Line {match.group(1)}"
    line = str(item.get("line") or item.get("id") or "")
    match = re.match(r"^M(\d+)$", line)
    if match:
        return f"Line {match.group(1)}"
    return None


def localize_card(card: dict, park_name_en: str | None) -> dict:
    out = copy.deepcopy(card)
    for key in ("title", "subtitle", "brand", "notes", "coordinates"):
        block = out.get(key)
        if not isinstance(block, dict):
            continue
        if "show_en" in block:
            block["show"] = bool(block["show_en"])
        text_en = block.get("text_en")
        if text_en:
            block["text"] = text_en
        elif key == "title" and park_name_en:
            block["text"] = park_name_en
    return out


def localize_legend(legend: dict) -> dict:
    out = copy.deepcopy(legend)
    out["title_en"] = out.get("title_en") or "Legend"
    out["title"] = out.get("title_en") or "Legend"

    categories = out.get("categories")
    if isinstance(categories, dict):
        categories["title"] = categories.get("title_en") or "Categories"
        for item in categories.get("items") or []:
            if item.get("label_en"):
                item["label"] = item["label_en"]
                continue
            key = item.get("category")
            if key in CATEGORY_EN:
                item["label"] = CATEGORY_EN[key]
            elif str(item.get("layer", "")).endswith("transit.stations"):
                item["label"] = "Metro Station"

    transit = out.get("transit")
    if isinstance(transit, dict):
        transit["title"] = transit.get("title_en") or "Metro"
        transit["station_label"] = transit.get("station_label_en") or "Metro Station"
        for item in transit.get("items") or []:
            label = line_label_en(item)
            if label:
                item["label"] = label

    boundary = out.get("boundary")
    if isinstance(boundary, dict):
        boundary["label"] = boundary.get("label_en") or "Park boundary"

    grid = out.get("grid")
    if isinstance(grid, dict):
        grid["label"] = grid.get("label_en") or "Grid lines"

    levels = out.get("levels")
    if isinstance(levels, dict):
        for item in levels.get("items") or []:
            level = "-".join(str(value) for value in item.get("levels") or [])
            item["label"] = item.get("label_en") or LEVEL_EN.get(level, item.get("label"))

    return out
