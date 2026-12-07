"""从 SinoGDB 生成 place 级 transit.yaml。

用法：
    python tools/build_transit.py --place beijing/haidian/zizhuyuan
    python tools/build_transit.py --place ... --margin-m 800 --out ...
"""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import pyogrio
import yaml
from shapely.geometry import LineString, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
GPKG = Path(
    os.environ.get(
        "TRANSIT_GPKG",
        "/mnt/xinjiajuan/Data/SinoGDB/current/SinoGDB-RailwaySeries-latest.gpkg",
    )
)
COLORS = ROOT / "assets" / "beijing-subway-colors.json"
STATION_EN = {
    "国家图书馆": "National Library",
    "玉渊潭东门": "Yuyuantan East Gate",
}
LINE_IDS = {
    "北京地铁1号线": "M1",
    "北京地铁2号线": "M2",
    "北京地铁4号线": "M4",
    "北京地铁6号线": "M6",
    "北京地铁8号线": "M8",
    "北京地铁9号线": "M9",
    "北京地铁10号线": "M10",
    "北京地铁16号线": "M16",
}


def expand_bbox(bbox: list[float], margin_m: float) -> list[float]:
    w, s, e, n = bbox
    lat = (s + n) / 2
    dy = margin_m / 111_320.0
    dx = margin_m / (111_320.0 * max(0.2, math.cos(math.radians(lat))))
    return [w - dx, s - dy, e + dx, n + dy]


def load_lines(bbox: list[float]) -> list[dict]:
    g = pyogrio.read_dataframe(GPKG, layer="railway_line", bbox=tuple(bbox))
    g = g[g["railway"].isin(["subway", "rail", "light_rail"])]
    colors = json.loads(COLORS.read_text(encoding="utf-8"))["lines"]
    metro = []
    for name, sub in g.groupby("name"):
        segs = []
        for geom in sub.geometry:
            if geom is None or geom.is_empty:
                continue
            if isinstance(geom, LineString):
                geoms = [geom]
            else:
                geoms = list(geom.geoms)
            for s in geoms:
                if isinstance(s, LineString) and len(s.coords) >= 2:
                    segs.append([[round(x, 6), round(y, 6)] for x, y in s.coords])
        if not segs:
            continue
        short = name.replace("北京地铁", "")
        metro.append({
            "id": LINE_IDS.get(name, "L-" + short),
            "name": name,
            "label": short,
            "color": colors.get(short, "#666666"),
            "width": 1.2,
            "show": True,
            "lines": segs,
        })
    return metro


def load_stations(bbox: list[float], metro: list[dict]) -> list[dict]:
    pts = pyogrio.read_dataframe(GPKG, layer="railway_point", bbox=tuple(bbox))
    # 线路几何用于判断站属于哪几条线
    line_geoms = []
    for m in metro:
        geoms = [LineString(s) for s in m["lines"] if len(s) >= 2]
        if geoms:
            line_geoms.append((m["id"], unary_union(geoms)))
    out = []
    seen = set()
    for _, r in pts.iterrows():
        name = r.get("name")
        if not name or name in seen or r.geometry is None:
            continue
        seen.add(name)
        lon, lat = list(r.geometry.coords)[0]
        lines = [
            lid for lid, geom in line_geoms
            if geom.distance(shape({"type": "Point", "coordinates": [lon, lat]})) < 0.0015
        ]
        out.append({
            "name": name,
            "name_en": STATION_EN.get(name, name),
            "lonlat": [round(lon, 6), round(lat, 6)],
            "lines": lines,
            "interchange": len(lines) > 1,
            "show": True,
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", default="beijing/haidian/zizhuyuan")
    ap.add_argument("--margin-m", type=float, default=500.0)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    from wayfolio.place import resolve_place

    place = resolve_place(args.place)
    park = yaml.safe_load(place.park.read_text(encoding="utf-8"))
    bbox = list(park["park"]["bbox"])
    gen_bbox = expand_bbox(bbox, args.margin_m)
    metro = load_lines(gen_bbox)
    # 站点只保留在公园自身 bbox 内的，图外站不生成（如万寿寺）
    stations = load_stations(bbox, metro)
    out = args.out or (place.dir / "transit.yaml")
    data = {
        "version": 1,
        "meta": {
            "place": args.place,
            "bbox": [round(v, 6) for v in gen_bbox],
            "margin_m": args.margin_m,
            "source": "SinoGDB-RailwaySeries",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "metro": metro,
        "stations": stations,
    }
    out.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"wrote {out}: {len(metro)} lines, {len(stations)} stations, bbox={data['meta']['bbox']}")
    print("lines:", [(m["id"], m["label"], len(m["lines"])) for m in metro])
    print("stations:", [(s["name"], s["lines"]) for s in stations])


if __name__ == "__main__":
    main()
