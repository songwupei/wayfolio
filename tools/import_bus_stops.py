#!/usr/bin/env python3
"""把 SinoGDB `transport_point` 的公交站补进 place 的 `pois_amap.yaml`（A4 用）。

背景：A3/A0 已决定关闭公交站，A4 保留公交信息。数据源是新盘里的
`SinoGDB-Transport-latest.gpkg`；同一站常有多个站台，按站名去重后取平均坐标。

默认只导「门口/接驳」的关键站；`--all` 导 500m 内全部站名。

用法：
    # 试算，不写文件
    .venv/bin/python tools/import_bus_stops.py --place beijing/haidian/zizhuyuan

    # 写入 pois_amap.yaml（追加，不改已有条目）
    .venv/bin/python tools/import_bus_stops.py --place beijing/haidian/zizhuyuan --apply
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import pyogrio
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GPKG = "/mnt/xinjiajuan/Data/SinoGDB/current/SinoGDB-Transport-latest.gpkg"
# 门口 / 地铁接驳优先；A4 总览页不至于被 15 个站名铺满。
KEY_STOPS = {
    "紫竹院北门",
    "紫竹院南门",
    "白石桥西",
    "白石桥东",
    "国家图书馆",
    "紫竹桥",
    "万寿寺",
    "中央民族大学",
}


def expand_bbox(bbox: tuple[float, float, float, float], radius_m: float) -> tuple[float, float, float, float]:
    w, s, e, n = bbox
    lat = (s + n) / 2
    dy = radius_m / 110540.0
    dx = radius_m / (111320.0 * max(0.2, math.cos(math.radians(lat))))
    return (w - dx, s - dy, e + dx, n + dy)


def normalize_name(name: str) -> str:
    name = str(name).strip()
    name = re.sub(r"[（(]公交站[）)]$", "", name).strip()
    return name


def load_existing(path: Path) -> tuple[list[dict], set[str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    pois = data.get("pois") or []
    names = {normalize_name(p.get("name", "")) for p in pois if p.get("name")}
    return pois, names


def group_stops(gpkg: Path, bbox: tuple[float, float, float, float]) -> dict[str, dict]:
    g = pyogrio.read_dataframe(gpkg, layer="transport_point", bbox=bbox)
    g = g[(g["transport"] == "bus_stop") & g["name"].notna()]
    grouped: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    for _, row in g.iterrows():
        if row.geometry is None:
            continue
        name = normalize_name(row["name"])
        if not name:
            continue
        lon, lat = list(row.geometry.coords)[0]
        grouped[name].append((float(lon), float(lat), str(row.get("osm_id") or "")))
    out = {}
    for name, points in grouped.items():
        lon = sum(p[0] for p in points) / len(points)
        lat = sum(p[1] for p in points) / len(points)
        out[name] = {
            "name": name,
            "lonlat": [round(lon, 6), round(lat, 6)],
            "platforms": len(points),
            "source_id": points[0][2] or None,
        }
    return out


def next_ids(existing: list[dict], n: int) -> list[str]:
    used = set()
    for poi in existing:
        match = re.match(r"^BSTOP-(\d+)$", str(poi.get("id", "")))
        if match:
            used.add(int(match.group(1)))
    start = max(used, default=0) + 1
    return [f"BSTOP-{start + i:02d}" for i in range(n)]


def poi_block(poi: dict) -> str:
    def scalar(value: str) -> str:
        return json.dumps(str(value), ensure_ascii=False)

    lines = [
        f"- id: {poi['id']}",
        f"  raw_name: {scalar(poi['name'])}",
        f"  name: {scalar(poi['name'])}",
        "  category: bus",
        "  typecode: '150700'",
        "  address: ''",
        "  gcj:",
        f"  - {poi['gcj'][0]:.6f}",
        f"  - {poi['gcj'][1]:.6f}",
        "  lonlat:",
        f"  - {poi['lonlat'][0]:.6f}",
        f"  - {poi['lonlat'][1]:.6f}",
        "  level: 1",
        "  hidden: false",
        "  feature_type: poi",
        "  kind: bus",
        "  source: SinoGDB-Transport",
    ]
    if poi.get("source_id"):
        lines.append(f"  source_id: {scalar(poi['source_id'])}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="SinoGDB 公交站 → pois_amap.yaml")
    ap.add_argument("--place", default="beijing/haidian/zizhuyuan")
    ap.add_argument("--gpkg", type=Path, default=Path(os.environ.get("TRANSPORT_GPKG", DEFAULT_GPKG)))
    ap.add_argument("--radius-m", type=float, default=500.0)
    ap.add_argument("--all", action="store_true", help="导入 500m 内全部站名（默认只导关键站）")
    ap.add_argument("--apply", action="store_true", help="追加写入 pois_amap.yaml")
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "src"))
    from wayfolio.crs import wgs84_to_gcj02
    from wayfolio.place import resolve_place

    place = resolve_place(args.place)
    park = yaml.safe_load(place.park.read_text(encoding="utf-8"))
    bbox = tuple(park["park"]["bbox"])
    stops = group_stops(args.gpkg, expand_bbox(bbox, args.radius_m))

    existing, existing_names = load_existing(place.pois)
    wanted = sorted(
        (s for name, s in stops.items() if args.all or name in KEY_STOPS),
        key=lambda item: item["name"],
    )
    # 同名已有（含带「(公交站)」后缀）则跳过，避免 A4 出现两个紫竹院南门。
    todo = [s for s in wanted if s["name"] not in existing_names]
    ids = next_ids(existing, len(todo))
    for pid, stop in zip(ids, todo):
        stop["id"] = pid
        stop["gcj"] = wgs84_to_gcj02(*stop["lonlat"])

    print(f"半径 {args.radius_m:.0f}m，{len(stops)} 个站名；已有 {len(existing_names)} 个含公交的条目")
    for stop in wanted:
        mark = "skip(已有)" if stop["name"] in existing_names else "add"
        print(f"  {mark:8s} {stop['name']:10s} {stop['platforms']} 站台  "
              f"{stop['lonlat'][0]:.5f},{stop['lonlat'][1]:.5f}")
    print(f"\n待追加 {len(todo)} 条")
    if not args.apply:
        if todo:
            print("未写文件；加 --apply 追加到", place.pois)
        return 0
    if not todo:
        return 0

    text = place.pois.read_text(encoding="utf-8").rstrip("\n")
    text += "\n# --- SinoGDB Transport 公交站（A4 到达页/总览用）\n"
    text += "\n".join(poi_block(stop) for stop in todo) + "\n"
    place.pois.write_text(text, encoding="utf-8")
    print(f"已追加到 {place.pois}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
