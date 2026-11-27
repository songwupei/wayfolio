"""AMap 注记清单：瓦片拼图 + CSV + 合并进 pois_amap.yaml。

用法：
  python tools/amap_labels.py inventory --bbox 116.3076,39.9376,116.3199,39.9451 --zoom 17
  python tools/amap_labels.py merge --csv cache/amap_labels/inventory.csv
  python tools/amap_labels.py add --name 北小湖 --lon 116.3147 --lat 39.9410 --kind water
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import subprocess
from pathlib import Path

import httpx
import yaml
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import box as shp_box, shape as shp_shape
from shapely.ops import transform as shp_transform

from wayfolio.crs import gcj02_to_wgs84, wgs84_to_gcj02

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "Beijing" / "Haidian" / "Zizhuyuan" / "pois_amap.yaml"
CACHE = ROOT / "cache" / "amap_labels"
TILE = 256
MAX_ZOOM = 18
STYLES = {(1, "water"): "#2A7FAF", (2, "road"): "#5F5A50", (3, "area"): "#3C6E52"}


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2**z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def tile_bounds(x: int, y: int, z: int) -> tuple[float, float, float, float]:
    n = 2**z
    west = x / n * 360.0 - 180.0
    east = (x + 1) / n * 360.0 - 180.0
    north = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    south = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    return west, south, east, north


def download_tile(client: httpx.Client, z: int, x: int, y: int) -> Image.Image:
    path = CACHE / "tiles" / str(z) / str(x) / f"{y}.png"
    if path.exists():
        return Image.open(path).convert("RGB")
    for scheme in (1, 2, 3, 4):
        url = f"https://webrd0{scheme}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}"
        try:
            r = client.get(url, timeout=20)
            if r.status_code == 200 and r.content:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(r.content)
                return Image.open(path).convert("RGB")
        except Exception:
            continue
    raise RuntimeError(f"AMap 瓦片缺失：z{z} x{x} y{y}（style=8）")


def append_labels(rows: list[dict], source_crs: str = "wgs", boundary=None) -> int:
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    pois = data.setdefault("pois", [])
    existing = {(p.get("name"), round(float(p["lonlat"][0]), 5), round(float(p["lonlat"][1]), 5)) for p in pois if p.get("lonlat")}
    used = {p.get("id") for p in pois}
    added = 0
    for row in rows:
        name = str(row.get("text", "")).strip()
        if not name:
            continue
        kind = (row.get("kind") or "water").strip()
        lon0 = float(row["lon"])
        lat0 = float(row["lat"])
        if source_crs == "gcj":
            lon, lat = (round(v, 6) for v in gcj02_to_wgs84(lon0, lat0))
            gcj = [round(lon0, 6), round(lat0, 6)]
        else:
            lon, lat = round(lon0, 6), round(lat0, 6)
            gcj = [round(v, 6) for v in wgs84_to_gcj02(lon, lat)]
        if boundary is not None and not boundary.contains(shp_point(lon, lat)):
            continue
        if any(name == n and abs(lon - x) < 1e-4 and abs(lat - y) < 1e-4 for n, x, y in existing):
            continue
        n = 1
        while f"L-{kind.upper()}-{n:03d}" in used:
            n += 1
        pid = f"L-{kind.upper()}-{n:03d}"
        used.add(pid)
        pois.append({
            "id": pid,
            "feature_type": "label",
            "raw_name": name,
            "name": name,
            "category": "label",
            "kind": kind,
            "typecode": "",
            "address": "",
            "gcj": gcj,
            "lonlat": [lon, lat],
            "label_size": int(row.get("label_size") or 11),
            "angle": float(row.get("angle") or 0),
            "hidden": False,
            "source": "amap-raster",
            "verified": True,
        })
        added += 1
    DATA.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return added


def _mask_to_boundary(sheet: Image.Image, bbox: list[float], boundary) -> Image.Image:
    """把公园多边形外的瓦片压暗，只保留园内。"""
    if boundary is None:
        return sheet
    w, s_, e, n = bbox
    W, H = sheet.size
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    geoms = list(boundary.geoms) if boundary.geom_type == "MultiPolygon" else [boundary]
    for g in geoms:
        pts = [((x - w) / (e - w) * W, (n - y) / (n - s_) * H) for x, y in g.exterior.coords]
        if len(pts) > 2:
            draw.polygon(pts, fill=255)
    gray = Image.new("RGB", (W, H), "#E8E3D8")
    out = Image.composite(sheet, gray, mask)
    d = ImageDraw.Draw(out)
    for g in geoms:
        pts = [((x - w) / (e - w) * W, (n - y) / (n - s_) * H) for x, y in g.exterior.coords]
        if len(pts) > 2:
            d.line(pts, fill="#3C6E52", width=3)
    return out


def inventory(bbox: list[float], zoom: int, ensure_pdf: bool = False, place_id: str | None = None, boundary=None) -> None:
    if boundary is not None:
        # AMap 瓦片是 GCJ-02，place.boundary 是 WGS84；必须转换后再 mask
        boundary = shp_transform(lambda x, y: wgs84_to_gcj02(x, y), boundary)
        wb, sb, eb, nb = boundary.bounds
        bbox = [wb, sb, eb, nb]
    if zoom > MAX_ZOOM:
        print(f"z{zoom} 不可用，回退到 z{MAX_ZOOM}")
        zoom = MAX_ZOOM
    if ensure_pdf:
        if not place_id:
            raise RuntimeError("--ensure-pdf 需要同时提供 --place")
        out = ROOT / "out" / "Beijing" / "Haidian" / "Zizhuyuan" / "a0" / "amap.pdf"
        if not out.exists():
            print(f"{out} 不存在，生成 A0 AMap PDF…")
            subprocess.run([
                str(ROOT / ".venv/bin/python"), "-m", "wayfolio", "build",
                "--paper", "a0", "--basemap", "amap", "--route", "amap",
                "--place", place_id,
            ], check=True, cwd=ROOT)
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, zoom)
    x1, y1 = lonlat_to_tile(e, s, zoom)

    # 直接复用 AmapTileProvider：与 a0/amap.pdf 同一套取瓦片/裁切逻辑
    from wayfolio.basemap.amap_tiles import AmapTileProvider
    from wayfolio.crs import BBox, bbox_to_mercator

    b = BBox(w, s, e, n)
    mx0, my0, mx1, my1 = bbox_to_mercator(b)
    px = (3000, max(1, round(3000 * (my1 - my0) / (mx1 - mx0))))
    base = AmapTileProvider().fetch(b, px, 150, zoom=zoom)
    sheet = Image.open(base.path).convert("RGB")
    W, H = sheet.size
    draw = ImageDraw.Draw(sheet)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            tw, ts, te, tn = tile_bounds(x, y, zoom)
            left = (tw - w) / (e - w) * W
            right = (te - w) / (e - w) * W
            top = (n - tn) / (n - s) * H
            bottom = (n - ts) / (n - s) * H
            draw.rectangle((left, top, right, bottom), outline="#888888", width=1)
            draw.rectangle((left, top, left + 64, top + 16), fill="white")
            draw.text((left + 2, top + 1), f"{x}/{y}", fill="black")
    CACHE.mkdir(parents=True, exist_ok=True)
    if boundary is not None:
        sheet = _mask_to_boundary(sheet, bbox, boundary)
    sheet.save(CACHE / f"sheet_z{zoom}.png")
    csv_path = CACHE / f"inventory_z{zoom}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fp:
        wtr = csv.writer(fp)
        wtr.writerow(["z", "x", "y", "px", "py", "lon", "lat", "text", "kind", "angle", "label_size"])
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                tw, ts, te, tn = tile_bounds(x, y, zoom)
                if boundary is not None and not boundary.intersects(shp_box(tw, ts, te, tn)):
                    continue
                wtr.writerow([zoom, x, y, TILE // 2, TILE // 2, (tw + te) / 2, (ts + tn) / 2, "", "water", 0, 11])
    print(f"sheet: {CACHE / f'sheet_z{zoom}.png'}")
    print(f"csv:   {csv_path}")
    print("填 text/kind/angle 后运行：python tools/amap_labels.py merge --csv " + str(csv_path))


SKIP_STATUSES = ("existing", "done", "skip")


def mergeable_rows(rows):
    """merge 只处理新行：已有 current_id 或标记 existing/done/skip 的都跳过。"""
    return [
        row for row in rows
        if not (row.get("current_id") or "").strip()
        and (row.get("status") or "").strip() not in SKIP_STATUSES
    ]


def merge(csv_path: Path, boundary=None) -> None:
    rows = mergeable_rows(list(csv.DictReader(csv_path.open(encoding="utf-8"))))
    for row in rows:
        z, x, y = int(row["z"]), int(row["x"]), int(row["y"])
        px, py = int(row["px"]), int(row["py"])
        tw, ts, te, tn = tile_bounds(x, y, z)
        row["lon"] = tw + (te - tw) * px / TILE
        row["lat"] = tn - (tn - ts) * py / TILE
    added = append_labels(rows, source_crs="gcj", boundary=boundary)
    print(f"added {added} labels")


def add(name: str, lon: float, lat: float, kind: str, angle: float = 0, size: int = 11) -> None:
    added = append_labels([{"text": name, "lon": lon, "lat": lat, "kind": kind, "angle": angle, "label_size": size}])
    print(f"added {added} labels")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("inventory")
    inv.add_argument("--bbox", help="w,s,e,n；与 --place 二选一")
    inv.add_argument("--place", help="地点 id，如 beijing/haidian/zizhuyuan")
    inv.add_argument("--zoom", type=int, default=18)
    inv.add_argument("--ensure-pdf", action="store_true", help="缺 a0/amap.pdf 时自动生成")
    inv.add_argument("--boundary", help="手描边界 GeoJSON；默认用 place.boundary")
    mg = sub.add_parser("merge")
    mg.add_argument("--csv", type=Path, required=True)
    mg.add_argument("--place", help="地点 id；用于按 boundary 严格过滤")
    ad = sub.add_parser("add")
    ad.add_argument("--name", required=True)
    ad.add_argument("--lon", type=float, required=True)
    ad.add_argument("--lat", type=float, required=True)
    ad.add_argument("--kind", default="water")
    ad.add_argument("--angle", type=float, default=0)
    ad.add_argument("--size", type=int, default=11)
    args = ap.parse_args()
    if args.cmd == "inventory":
        bbox = None
        boundary = None
        if args.place:
            from wayfolio.models import load_park
            from wayfolio.place import resolve_place

            place = resolve_place(args.place)
            bbox = list(load_park(place.park).park.bbox)
            boundary = None
            if place.boundary.exists():
                gj = json.loads(place.boundary.read_text(encoding="utf-8"))
                boundary = shp_shape(gj["features"][0]["geometry"] if "features" in gj else gj)
        elif args.bbox:
            bbox = [float(v) for v in args.bbox.split(",")]
        else:
            raise SystemExit("需要 --bbox 或 --place")
        if getattr(args, "boundary", None):
            gj = json.loads(Path(args.boundary).read_text(encoding="utf-8"))
            boundary = shp_shape(gj["features"][0]["geometry"] if "features" in gj else gj)
            wb, sb, eb, nb = boundary.bounds
            bbox = [wb, sb, eb, nb]
        inventory(bbox, args.zoom, ensure_pdf=args.ensure_pdf, place_id=args.place, boundary=boundary)
    elif args.cmd == "merge":
        boundary = None
        if args.place:
            from wayfolio.place import resolve_place

            place = resolve_place(args.place)
            if place.boundary.exists():
                gj = json.loads(place.boundary.read_text(encoding="utf-8"))
                boundary = shp_shape(gj["features"][0]["geometry"] if "features" in gj else gj)
        merge(args.csv, boundary=boundary)
    else:
        add(args.name, args.lon, args.lat, args.kind, args.angle, args.size)


if __name__ == "__main__":
    main()
