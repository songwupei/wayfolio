"""网格、纸型与页面 bbox。

约定（见 docs/plan.md §4.4）：
- 网格在 Web Mercator 投影后等分，再反投影——保证打印图上视觉等分；
- 行优先：row 1 在最北，列 A 在最西；
- 页面 bbox 以格为中心、先放大 pad，再按版心比扩展，绝不拉伸。
"""

from __future__ import annotations

from dataclasses import dataclass

from .crs import (
    BBox,
    bbox_aspect,
    bbox_from_mercator,
    bbox_to_mercator,
)


@dataclass(frozen=True, slots=True)
class PaperProfile:
    """纸张档案：纸型、页边距、版心比。"""

    name: str
    width_mm: float
    height_mm: float
    margin_inside: float
    margin_outside: float
    margin_top: float
    margin_bottom: float
    mode: str = "booklet"
    visual_scale: float = 1.0

    @property
    def content_w_mm(self) -> float:
        return self.width_mm - self.margin_inside - self.margin_outside

    @property
    def content_h_mm(self) -> float:
        return self.height_mm - self.margin_top - self.margin_bottom

    @property
    def aspect(self) -> float:
        """版心宽高比（w/h）。"""
        return self.content_w_mm / self.content_h_mm

    @property
    def landscape(self) -> bool:
        return self.width_mm > self.height_mm


#: A4 册子：210×297，内 22 / 外 14 / 上 16 / 下 20 → 174×261（2:3）
A4 = PaperProfile(
    name="A4",
    width_mm=210.0,
    height_mm=297.0,
    margin_inside=22.0,
    margin_outside=14.0,
    margin_top=16.0,
    margin_bottom=20.0,
    mode="booklet",
)

#: A0 挂图：1189×841 横版，四边 25mm（普通纸 + 胶带防水）→ 1139×791
A0 = PaperProfile(
    name="A0",
    width_mm=1189.0,
    height_mm=841.0,
    margin_inside=25.0,
    margin_outside=25.0,
    margin_top=25.0,
    margin_bottom=25.0,
    mode="poster",
)

#: A3 挂图：420×297 横版，四边 15mm → 390×267
A3 = PaperProfile(
    name="A3",
    width_mm=420.0,
    height_mm=297.0,
    margin_inside=15.0,
    margin_outside=15.0,
    margin_top=15.0,
    margin_bottom=15.0,
    mode="poster",
    visual_scale=1.35,
)

PAPERS = {"a4": A4, "a0": A0, "a3": A3}


def get_paper(name: str) -> PaperProfile:
    try:
        return PAPERS[name.lower()]
    except KeyError:
        raise ValueError(f"未知纸型：{name}（可选 a4 / a0 / a3）") from None


def split_cells(
    park: BBox,
    cols: list[str] | tuple[str, ...],
    rows: list[int] | tuple[int, ...],
) -> dict[str, BBox]:
    """把公园 bbox 在 Mercator 下等分，返回 {格名: BBox}。

    行号 1 在最北，列 A 在最西。
    """
    if not cols or not rows:
        raise ValueError("cols / rows 不能为空")
    if len(set(cols)) != len(cols) or len(set(rows)) != len(rows):
        raise ValueError("cols / rows 不能重复")

    x0, y0, x1, y1 = bbox_to_mercator(park)
    dx = (x1 - x0) / len(cols)
    dy = (y1 - y0) / len(rows)

    cells: dict[str, BBox] = {}
    for j, row in enumerate(rows):
        north = y1 - j * dy
        south = y1 - (j + 1) * dy
        for i, col in enumerate(cols):
            west = x0 + i * dx
            east = x0 + (i + 1) * dx
            cells[f"{col}{row}"] = bbox_from_mercator(west, south, east, north)
    return cells


def cell_states(cells: dict[str, BBox], day: BBox) -> dict[str, str]:
    """三态：full（格完全在当日范围内）/ partial / out。"""
    states: dict[str, str] = {}
    for label, cell in cells.items():
        if day.contains_bbox(cell):
            states[label] = "full"
        elif day.intersects(cell):
            states[label] = "partial"
        else:
            states[label] = "out"
    return states


def expand_to_aspect(bbox: BBox, ratio: float, pad: float = 1.08) -> BBox:
    """以 bbox 中心为心，先放大 pad，再按 ratio 扩展较短的一边。"""
    if ratio <= 0:
        raise ValueError("ratio 必须为正")
    if pad <= 0:
        raise ValueError("pad 必须为正")

    x0, y0, x1, y1 = bbox_to_mercator(bbox)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = (x1 - x0) * pad
    h = (y1 - y0) * pad

    if w / h < ratio:
        w = h * ratio
    else:
        h = w / ratio

    return bbox_from_mercator(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def page_bbox(cell: BBox, paper: PaperProfile, pad: float = 1.08) -> BBox:
    """A4 册子：一个网格页的底图范围。"""
    return expand_to_aspect(cell, paper.aspect, pad=pad)


def poster_bbox(park: BBox, paper: PaperProfile, pad: float = 1.06) -> BBox:
    """A0 挂图：整张纸覆盖的范围。"""
    return expand_to_aspect(park, paper.aspect, pad=pad)


def overlap_fraction(inner: BBox, outer: BBox) -> float:
    """inner 被 outer 覆盖的面积比例（Mercator 平面）。"""
    ax0, ay0, ax1, ay1 = bbox_to_mercator(inner)
    bx0, by0, bx1, by1 = bbox_to_mercator(outer)
    w = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    h = max(0.0, min(ay1, by1) - max(ay0, by0))
    return (w * h) / ((ax1 - ax0) * (ay1 - ay0))


def locate_cell(cells: dict[str, BBox], lon: float, lat: float) -> str | None:
    """点落在哪个格；不在任何格（浮点边界）时返回 None。"""
    for label, cell in cells.items():
        if cell.contains(lon, lat):
            return label
    return None


def cell_order(labels: list[str], cols: list[str], rows: list[int]) -> list[str]:
    """按行优先（先北后南、先西后东）排序格名。"""
    col_index = {c: i for i, c in enumerate(cols)}
    row_index = {r: i for i, r in enumerate(rows)}
    return sorted(
        labels,
        key=lambda label: (row_index[int(label[1:])], col_index[label[0]]),
    )


def page_aspect_matches(bbox: BBox, paper: PaperProfile, tol: float = 1e-9) -> bool:
    return abs(bbox_aspect(bbox) - paper.aspect) < tol
