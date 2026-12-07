"""页序规划：日 × 网格 → 页面列表、导航、索引。

两遍回填（见 docs/plan.md §4.6）：
1. 先排页面并分配物理页 / 显示页；
2. 再填所有跨页引用，缺失写 None。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from .crs import BBox, bbox_to_mercator, transform_bbox, wgs84_to_gcj02
from .i18n import build_i18n
from .grid import (
    PaperProfile,
    cell_order,
    cell_states,
    expand_to_aspect,
    locate_cell,
    overlap_fraction,
    page_bbox,
    poster_bbox,
    split_cells,
)
from .models import ParkFile, TripFile
from .routing import StraightRouter


@dataclass
class Page:
    type: str
    title: str
    page_no: int = 0
    display_no: int | None = None
    day: int | None = None
    cell: str | None = None
    bbox: BBox | None = None
    cells: list[dict] = field(default_factory=list)
    pois: list[dict] = field(default_factory=list)
    route: list[dict] = field(default_factory=list)
    minimap: dict | None = None
    nav: dict = field(default_factory=dict)
    image: dict | None = None
    extra: dict = field(default_factory=dict)

    @property
    def numbered(self) -> bool:
        return self.type not in ("cover", "blank")


@dataclass
class Plan:
    meta: dict
    pages: list[Page]
    cells: dict[str, BBox]


def _prepare_geometry(park: ParkFile, trip: TripFile, crs_name: str):
    fn = wgs84_to_gcj02 if crs_name == "gcj02" else (lambda lon, lat: (lon, lat))
    park_bbox = transform_bbox(park.bbox_obj, fn)
    pois = {p.id: fn(p.lon, p.lat) for p in park.pois}
    days = []
    for day in trip.trip.days:
        days.append(
            {
                "day": day.day,
                "bbox": transform_bbox(day.bbox_obj, fn),
                "pois": list(day.pois),
                "route": list(day.route),
            }
        )
    return park_bbox, pois, days


def _norm_rect(inner: BBox, outer: BBox) -> dict:
    ox0, oy0, ox1, oy1 = bbox_to_mercator(outer)
    ix0, iy0, ix1, iy1 = bbox_to_mercator(inner)
    return {
        "x": (ix0 - ox0) / (ox1 - ox0),
        "y": (oy1 - iy1) / (oy1 - oy0),
        "w": (ix1 - ix0) / (ox1 - ox0),
        "h": (iy1 - iy0) / (oy1 - oy0),
    }


def _norm_point(lon: float, lat: float, outer: BBox) -> tuple[float, float]:
    from .crs import lonlat_to_mercator

    ox0, oy0, ox1, oy1 = bbox_to_mercator(outer)
    x, y = lonlat_to_mercator(lon, lat)
    return (x - ox0) / (ox1 - ox0), (oy1 - y) / (oy1 - oy0)


def _clip_rect(rect: dict) -> dict:
    x0 = max(0.0, rect["x"])
    y0 = max(0.0, rect["y"])
    x1 = min(1.0, rect["x"] + rect["w"])
    y1 = min(1.0, rect["y"] + rect["h"])
    return {"x": x0, "y": y0, "w": max(0.0, x1 - x0), "h": max(0.0, y1 - y0)}


MIN_CELL_OVERLAP = 0.05


def _cell_overlays(
    cells: dict[str, BBox],
    page_box: BBox,
    states: dict[str, str] | None,
    current: str | None = None,
    day_box: BBox | None = None,
) -> list[dict]:
    out = []
    for label, cell in cells.items():
        if not cell.intersects(page_box):
            continue
        state = "full" if states is None else states[label]
        if state == "out":
            continue
        if (
            state == "partial"
            and day_box is not None
            and label != current
            and overlap_fraction(cell, day_box) < MIN_CELL_OVERLAP
        ):
            continue
        rect = _clip_rect(_norm_rect(cell, page_box))
        if rect["w"] <= 0 or rect["h"] <= 0:
            continue
        if label != current and (rect["w"] < 0.04 or rect["h"] < 0.04):
            continue
        out.append(
            {
                "label": label,
                "x": rect["x"],
                "y": rect["y"],
                "w": rect["w"],
                "h": rect["h"],
                "state": state,
                "current": label == current,
            }
        )
    return out


def _poi_overlays(
    park: ParkFile,
    coords: dict[str, tuple[float, float]],
    page_box: BBox,
    max_level: int,
    lang: str = "zh",
    name_level1: bool = False,
) -> list[dict]:
    out = []
    for poi in park.pois:
        if (not poi.show_icon and not poi.show_label) or poi.level > max_level:
            continue
        lon, lat = coords[poi.id]
        if not page_box.contains(lon, lat):
            continue
        x, y = _norm_point(lon, lat, page_box)
        name = (poi.name_en or poi.name) if lang == "en" else poi.name
        if poi.label_mode == "name":
            label = name
        elif poi.label_mode == "id":
            label = poi.id
        else:
            # 默认：出入口是“位置即语义”的点，挂图上编号没有索引可查；
            # 挂图（name_level1）上一级点也直接上名字，避免 P45 这类空编号。
            label = name if (poi.kind == "entrance" or (name_level1 and poi.level == 1)) else poi.id
        off = poi.label_offset or (0.0, 0.0)
        out.append(
            {
                "id": poi.id,
                "name": name,
                "label": label,
                "level": poi.level,
                "kind": poi.kind,
                "show_icon": poi.show_icon,
                "show_label": poi.show_label,
                "x": x,
                "y": y,
                "anchor": poi.label_side or ("right" if x > 0.72 else "left"),
                "label_dx": float(off[0]),
                "label_dy": float(off[1]),
            }
        )
    return out


def _clip_segment(p0: tuple[float, float], p1: tuple[float, float]):
    """Liang-Barsky：把归一化线段裁到 [0,1]²；完全在外返回 None。"""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0), (dx, 1 - x0), (-dy, y0), (dy, 1 - y0)):
        if p == 0:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def _clip_polyline(points, page_box: BBox) -> list[list[tuple[float, float]]]:
    """把折线按页面边界裁成若干段，返回归一化后的点列。"""
    norm = [_norm_point(lon, lat, page_box) for lon, lat in points]
    pieces: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    for a, b in zip(norm, norm[1:]):
        seg = _clip_segment(a, b)
        if seg is None:
            if len(current) >= 2:
                pieces.append(current)
            current = []
            continue
        if not current or abs(current[-1][0] - seg[0][0]) > 1e-9 or abs(current[-1][1] - seg[0][1]) > 1e-9:
            if len(current) >= 2:
                pieces.append(current)
            current = [seg[0]]
        current.append(seg[1])
    if len(current) >= 2:
        pieces.append(current)
    return pieces


def _route_overlays(segments: list[dict], page_box: BBox) -> list[dict]:
    out = []
    for seg in segments:
        for piece in _clip_polyline(seg["points"], page_box):
            out.append(
                {
                    "from": seg["from"],
                    "to": seg["to"],
                    "source": seg.get("source", "straight"),
                    "points": [list(p) for p in piece],
                }
            )
    return out


def _minimap(global_box: BBox, day_box: BBox, cell_box: BBox) -> dict:
    day_raw = _norm_rect(day_box, global_box)
    cell_raw = _norm_rect(cell_box, global_box)
    clipped = any(
        r["x"] < 0 or r["y"] < 0 or r["x"] + r["w"] > 1 or r["y"] + r["h"] > 1
        for r in (day_raw, cell_raw)
    )
    return {
        "frame": _clip_rect(day_raw),
        "cell_frame": _clip_rect(cell_raw),
        "clipped": clipped,
    }


def build_plan(
    park: ParkFile,
    trip: TripFile,
    paper: PaperProfile,
    crs_name: str = "wgs84",
    router=None,
    lang: str = "zh",
    labels: str = "default",
) -> Plan:
    if labels not in ("default", "all"):
        raise ValueError(f"未知 labels：{labels}（可选 default / all）")
    overview_level = 3 if labels == "all" else 1
    detail_level = 3 if labels == "all" else 2

    park_box, coords, days = _prepare_geometry(park, trip, crs_name)
    router = router or StraightRouter()
    for day in days:
        day["route_geo"] = router.route_sequence(day["route"], coords, crs_name)
    cols, rows = park.grid.cols, park.grid.rows
    cells = split_cells(park_box, cols, rows)

    global_box = poster_bbox(park_box, paper, pad=1.06)
    day_states = {d["day"]: cell_states(cells, d["bbox"]) for d in days}
    day_cells = {
        d["day"]: cell_order(
            [
                label
                for label, state in day_states[d["day"]].items()
                if state == "full"
                or (state == "partial" and overlap_fraction(cells[label], d["bbox"]) >= MIN_CELL_OVERLAP)
            ],
            cols,
            rows,
        )
        for d in days
    }

    def poi_name(poi_id: str) -> str:
        poi = park.poi_map()[poi_id]
        return (poi.name_en or poi.name) if lang == "en" else poi.name

    # 每一天的详情页标题：用当天 POI 的首尾名，没有就用格号
    day_titles = {}
    for d in days:
        names = [poi_name(pid) for pid in d["pois"] if pid in park.poi_map()]
        day_titles[d["day"]] = f"{names[0]} — {names[-1]}" if len(names) >= 2 else ""

    pages: list[Page] = [
        Page(
            type="cover",
            title=(park.park.name_en or park.park.name) if lang == "en" else park.park.name,
            bbox=global_box,
        ),
        Page(type="blank", title=""),
        Page(type="global_overview", title="Global Overview" if lang == "en" else "全局概览", bbox=global_box),
    ]
    global_page = pages[2]
    global_page.cells = _cell_overlays(cells, global_box, None)
    global_page.pois = _poi_overlays(park, coords, global_box, max_level=overview_level, lang=lang)
    global_page.extra["day_labels"] = {
        label: [d["day"] for d in days if day_states[d["day"]][label] != "out"]
        for label in cells
    }

    for d in days:
        day_box = expand_to_aspect(d["bbox"], paper.aspect, pad=1.06)
        overview = Page(
            type="day_overview",
            title=f"Day {d['day']} Overview" if lang == "en" else f"Day {d['day']} 概览",
            day=d["day"],
            bbox=day_box,
            extra={"subtitle": day_titles[d["day"]]},
        )
        overview.cells = _cell_overlays(
            cells, day_box, day_states[d["day"]], current=None, day_box=d["bbox"]
        )
        overview.pois = _poi_overlays(park, coords, day_box, max_level=overview_level, lang=lang)
        overview.route = _route_overlays(d["route_geo"], day_box)
        pages.append(overview)

        for label in day_cells[d["day"]]:
            cell_box = page_bbox(cells[label], paper)
            names = [
                poi_name(pid)
                for pid in d["pois"]
                if pid in park.poi_map()
                and locate_cell(cells, *coords[pid]) == label
            ]
            cell_title = f"{label} {names[0]}" if names else label
            detail = Page(
                type="detail",
                title=f"Day {d['day']} · {cell_title}",
                day=d["day"],
                cell=label,
                bbox=cell_box,
                minimap=_minimap(global_box, d["bbox"], cells[label]),
            )
            detail.cells = _cell_overlays(
                cells, cell_box, day_states[d["day"]], current=label, day_box=d["bbox"]
            )
            detail.pois = _poi_overlays(park, coords, cell_box, max_level=detail_level, lang=lang)
            detail.route = _route_overlays(d["route_geo"], cell_box)
            detail.extra["same_area_days"] = [
                other["day"]
                for other in days
                if other["day"] != d["day"] and label in day_cells[other["day"]]
            ]
            detail.extra["subtitle"] = day_titles[d["day"]]
            pages.append(detail)

    pages.append(Page(type="index", title="Index" if lang == "en" else "交叉索引"))
    pages.append(Page(type="manual", title="Manual" if lang == "en" else "使用说明"))
    while len(pages) % 2:
        pages.append(Page(type="blank", title=""))

    # 第一遍：物理页 + 显示页
    offset = None
    display = 0
    for i, page in enumerate(pages, 1):
        page.page_no = i
        if page.numbered:
            display += 1
            page.display_no = display
            if offset is None:
                offset = i - display
    assert offset is not None

    # 第二遍：导航与索引
    def page_of(kind: str, **match) -> Page:
        for page in pages:
            if page.type != kind:
                continue
            if all(getattr(page, k) == v for k, v in match.items()):
                return page
        raise KeyError(f"找不到页面：{kind} {match}")

    day_pages = {d["day"]: page_of("day_overview", day=d["day"]) for d in days}
    cell_pages = {
        (d["day"], label): page_of("detail", day=d["day"], cell=label)
        for d in days
        for label in day_cells[d["day"]]
    }
    global_display = global_page.display_no
    assert global_display is not None

    for page in pages:
        if page.type == "day_overview":
            day = page.day
            assert day is not None
            idx = [d["day"] for d in days].index(day)
            page.nav = {
                "prev_day": (
                    {"day": days[idx - 1]["day"], "page": day_pages[days[idx - 1]["day"]].display_no}
                    if idx > 0
                    else None
                ),
                "next_day": (
                    {"day": days[idx + 1]["day"], "page": day_pages[days[idx + 1]["day"]].display_no}
                    if idx + 1 < len(days)
                    else None
                ),
                "global_page": global_display,
                "cell_pages": {
                    label: cell_pages[(day, label)].display_no
                    for label in day_cells[day]
                },
            }
        elif page.type == "detail":
            day = page.day
            assert day is not None and page.cell is not None
            order = day_cells[day]
            i = order.index(page.cell)
            page.nav = {
                "prev_cell": (
                    {"cell": order[i - 1], "page": cell_pages[(day, order[i - 1])].display_no}
                    if i > 0
                    else None
                ),
                "next_cell": (
                    {"cell": order[i + 1], "page": cell_pages[(day, order[i + 1])].display_no}
                    if i + 1 < len(order)
                    else None
                ),
                "global_page": global_display,
                "day_overview_page": day_pages[day].display_no,
                "same_area_days": page.extra.get("same_area_days", []),
            }
        elif page.type == "global_overview":
            first = days[0]["day"] if days else None
            page.nav = {
                "next_day": (
                    {"day": first, "page": day_pages[first].display_no} if first else None
                ),
            }
        elif page.type == "index":
            page.nav = {"global_page": global_display}
        elif page.type == "manual":
            page.nav = {
                "global_page": global_display,
                "index_page": page_of("index").display_no,
            }

    index_page = page_of("index")
    index_page.extra["matrix"] = {
        "columns": [f"Day {d['day']}" for d in days],
        "rows": [
            {
                "cell": label,
                "pages": {
                    str(d["day"]): (
                        cell_pages[(d["day"], label)].display_no
                        if (d["day"], label) in cell_pages
                        else None
                    )
                    for d in days
                },
            }
            for label in cell_order(list(cells), cols, rows)
        ],
    }
    poi_index: dict[str, list[dict]] = {}
    for poi in park.pois:
        if poi.parent:
            continue
        entries = []
        for d in days:
            if poi.id not in d["pois"]:
                continue
            cell = locate_cell(cells, *coords[poi.id])
            if cell is None or (d["day"], cell) not in cell_pages:
                continue
            entries.append(
                {
                    "day": d["day"],
                    "cell": cell,
                    "page": cell_pages[(d["day"], cell)].display_no,
                }
            )
        if entries:
            poi_index.setdefault(poi.kind, []).append(
                {"id": poi.id, "name": poi_name(poi.id), "entries": entries}
            )
    index_page.extra["poi_groups"] = poi_index

    w, s_ = park.bbox_obj.west, park.bbox_obj.south
    e, n = park.bbox_obj.east, park.bbox_obj.north
    clon, clat = (w + e) / 2, (s_ + n) / 2
    center_label = (
        f"{abs(clat):.4f}°{'N' if clat >= 0 else 'S'} / "
        f"{abs(clon):.4f}°{'E' if clon >= 0 else 'W'}"
    )

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    i18n = build_i18n(
        lang,
        days=len(days),
        cols=cols,
        rows=rows,
        body_pages=display,
        generated_at=generated_at,
    )

    meta = {
        "schema_version": 1,
        "park": (park.park.name_en or park.park.name) if lang == "en" else park.park.name,
        "center_label": center_label,
        "trip": (trip.trip.name_en or trip.trip.name) if lang == "en" else trip.trip.name,
        "paper": paper.name,
        "duplex": True,
        "binding": "left",
        "crs": crs_name,
        "grid": {"cols": cols, "rows": rows},
        "attribution": None,
        "lang": lang,
        "labels": labels,
        "i18n": i18n,
        "generated_at": generated_at,
        "route_source": (
            "mixed"
            if len({seg["source"] for d in days for seg in d["route_geo"]}) > 1
            else next(iter({seg["source"] for d in days for seg in d["route_geo"]}), "straight")
        ),
        "page_count": len(pages),
        "body_page_count": display,
        "page_offset": offset,
    }
    return Plan(meta=meta, pages=pages, cells=cells)


def build_poster_plan(
    park: ParkFile,
    trip: TripFile,
    paper: PaperProfile,
    crs_name: str = "wgs84",
    lang: str = "zh",
    labels: str = "default",
    router=None,
) -> Plan:
    """A0 单张挂图：一页，所有格子、天标签与一级 POI（labels=all 时收全部等级）。"""
    if labels not in ("default", "all"):
        raise ValueError(f"未知 labels：{labels}（可选 default / all）")
    poster_level = 3 if labels == "all" else 1
    park_box, coords, days = _prepare_geometry(park, trip, crs_name)
    router = router or StraightRouter()
    for day in days:
        day["route_geo"] = router.route_sequence(day["route"], coords, crs_name)
    cols, rows = park.grid.cols, park.grid.rows
    cells = split_cells(park_box, cols, rows)
    box = poster_bbox(park_box, paper, pad=1.04)

    page = Page(type="poster", title=(park.park.name_en or park.park.name) if lang == "en" else park.park.name, page_no=1, display_no=1, bbox=box)
    page.cells = _cell_overlays(cells, box, None)
    page.pois = _poi_overlays(park, coords, box, max_level=poster_level, lang=lang, name_level1=True)
    page.route = []
    for day in days:
        for seg in _route_overlays(day["route_geo"], box):
            seg["day"] = day["day"]
            page.route.append(seg)
    page.extra["day_labels"] = {
        label: [d["day"] for d in days if cell_states(cells, d["bbox"])[label] != "out"]
        for label in cells
    }
    page.extra["subtitle"] = f"{meta_label(park)} · 全局挂图"

    w, s_ = park.bbox_obj.west, park.bbox_obj.south
    e, n = park.bbox_obj.east, park.bbox_obj.north
    clon, clat = (w + e) / 2, (s_ + n) / 2
    center_label = (
        f"{abs(clat):.4f}°{'N' if clat >= 0 else 'S'} / "
        f"{abs(clon):.4f}°{'E' if clon >= 0 else 'W'}"
    )
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    i18n = build_i18n(
        lang,
        days=len(days),
        cols=cols,
        rows=rows,
        body_pages=1,
        generated_at=generated_at,
    )

    meta = {
        "schema_version": 1,
        "park": (park.park.name_en or park.park.name) if lang == "en" else park.park.name,
        "trip": (trip.trip.name_en or trip.trip.name) if lang == "en" else trip.trip.name,
        "center_label": center_label,
        "paper": paper.name,
        "duplex": False,
        "binding": "none",
        "crs": crs_name,
        "grid": {"cols": cols, "rows": rows},
        "attribution": None,
        "lang": lang,
        "labels": labels,
        "i18n": i18n,
        "generated_at": generated_at,
        "route_source": (
            "mixed"
            if len({seg["source"] for seg in page.route}) > 1
            else next(iter({seg["source"] for seg in page.route}), "none")
        ),
        "page_count": 1,
        "body_page_count": 1,
        "page_offset": 0,
    }
    return Plan(meta=meta, pages=[page], cells=cells)


def meta_label(park: ParkFile) -> str:
    return park.park.name
