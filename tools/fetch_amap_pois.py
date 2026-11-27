"""按 config/poi_layers.yaml 从高德多边形检索下载 POI，分类落成 YAML。

用法：
    python tools/fetch_amap_pois.py --place beijing/haidian/zizhuyuan
    python tools/fetch_amap_pois.py --place beijing/fengtai/lianhuachi --refresh
    python tools/fetch_amap_pois.py --bbox 116.30,39.88,116.32,39.90 \
        --boundary data/.../boundary.geojson --out cache/pois.yaml

默认（不传 --place/--bbox）仍处理紫竹院，兼容旧用法。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "poi_layers.yaml"
DEFAULT_OUT = ROOT / "data" / "Beijing" / "Haidian" / "Zizhuyuan" / "pois_amap.yaml"
DEFAULT_RAW = ROOT / "cache" / "amap_pois"
DEFAULT_PARK = ROOT / "data" / "Beijing" / "Haidian" / "Zizhuyuan" / "boundary.geojson"
API = "https://restapi.amap.com/v3/place/polygon"
PAUSE = 0.75


def polygon_param(bbox: list[float]) -> str:
    w, s, e, n = bbox
    return f"{w},{s}|{e},{s}|{e},{n}|{w},{n}"


def parse_bbox(value: str) -> list[float]:
    parts = [float(item) for item in value.split(",")]
    if len(parts) != 4:
        raise ValueError("--bbox 需要 w,s,e,n 四个数")
    return parts


def fetch_category(
    client: httpx.Client,
    key: str,
    bbox: list[float],
    types: list[str],
    refresh: bool,
    cache_dir: Path,
):
    cache = cache_dir / f"{types[0]}.json"
    if cache.exists() and not refresh:
        return yaml.safe_load(cache.read_text(encoding="utf-8"))

    pois: list[dict] = []
    page = 1
    count = None
    data = None
    while True:
        params = {
            "polygon": polygon_param(bbox),
            "types": ",".join(types),
            "offset": "25",
            "page": str(page),
            "extensions": "base",
            "key": key,
        }
        data = None
        for attempt in range(4):
            try:
                resp = client.get(API, params=params)
                data = resp.json()
            except Exception:  # noqa: BLE001 - 网络错误退避
                time.sleep(2 + attempt)
                continue
            if data.get("status") == "1":
                break
            # QPS / 配额类错误退避
            time.sleep(2 + attempt * 2)
        if not data or data.get("status") != "1":
            raise RuntimeError(f"高德查询失败：{data.get('info') if data else '无响应'}")
        count = int(data.get("count", 0))
        pois.extend(data.get("pois", []))
        if page * 25 >= count or page >= 100:
            break
        page += 1
        time.sleep(PAUSE)

    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(
        yaml.safe_dump({"count": count, "pois": pois}, allow_unicode=True),
        encoding="utf-8",
    )
    time.sleep(PAUSE)
    return {"count": count, "pois": pois}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", help="地点 id；自动读 place.yaml/pois/boundary")
    ap.add_argument("--bbox", help="w,s,e,n；不传 --place 时用")
    ap.add_argument("--boundary", type=Path, help="过滤用公园边界 GeoJSON")
    ap.add_argument("--out", type=Path, help="输出 pois YAML")
    ap.add_argument("--cache-dir", type=Path, help="高德原始分页缓存目录")
    ap.add_argument("--config", type=Path, default=CONFIG, help="POI 分类配置")
    ap.add_argument("--refresh", action="store_true", help="忽略原始缓存重新下载")
    args = ap.parse_args()

    key = os.environ.get("AMAP_API_KEY_S") or os.environ.get("AMAP_KEY")
    if not key:
        raise SystemExit("缺少 AMAP_API_KEY_S")
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))

    if args.place:
        sys.path.insert(0, str(ROOT / "src"))
        from wayfolio.place import resolve_place

        place = resolve_place(args.place)
        park_doc = yaml.safe_load(place.park.read_text(encoding="utf-8")) or {}
        bbox = parse_bbox(args.bbox) if args.bbox else list(park_doc["park"]["bbox"])
        boundary = args.boundary or place.boundary
        out = args.out or place.pois
        slug = args.place.replace("/", "_")
        cache_dir = args.cache_dir or (DEFAULT_RAW / slug)
    else:
        bbox = parse_bbox(args.bbox) if args.bbox else list(cfg["polygon"])
        boundary = args.boundary or DEFAULT_PARK
        out = args.out or DEFAULT_OUT
        cache_dir = args.cache_dir or DEFAULT_RAW

    order = [name for name, layer in cfg["layers"].items() if layer.get("amap_types")]
    old = {}
    if out.exists():
        for item in (yaml.safe_load(out.read_text(encoding="utf-8")) or {}).get("pois", []):
            old[item["id"]] = item

    seen: set[str] = set()
    result = []
    with httpx.Client(timeout=30, headers={"User-Agent": "wayfolio/0.0.1"}) as client:
        for index, category in enumerate(order, 1):
            layer = cfg["layers"][category]
            raw = fetch_category(
                client, key, bbox, layer["amap_types"], args.refresh, cache_dir
            )
            print(f"[{index}/{len(order)}] {category:8s} {len(raw['pois'])} / {raw['count']}")
            for poi in raw["pois"]:
                pid = poi.get("id")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                loc = poi.get("location", "")
                try:
                    lon, lat = (float(value) for value in loc.split(","))
                except ValueError:
                    continue
                prev = old.get(pid, {})
                result.append({
                    "id": pid,
                    "raw_name": poi.get("name", ""),
                    "name": prev.get("name") or poi.get("name", ""),
                    "category": category,
                    "typecode": poi.get("typecode", ""),
                    "address": poi.get("address", ""),
                    "gcj": [lon, lat],
                    "lonlat": prev.get("lonlat") or None,
                    "level": prev.get("level", 1),
                    "hidden": bool(prev.get("hidden", False)),
                })

    from wayfolio.crs import gcj02_to_wgs84

    for item in result:
        if not item["lonlat"]:
            item["lonlat"] = list(gcj02_to_wgs84(*item["gcj"]))

    # 只保留公园多边形内的点（外扩约 40m，保住门口/边界站点）
    from shapely.geometry import Point, shape
    from shapely.ops import unary_union

    park = unary_union([
        shape(feature["geometry"])
        for feature in json.loads(boundary.read_text(encoding="utf-8"))["features"]
    ]).buffer(0.0004)
    before = len(result)
    result = [item for item in result if park.contains(Point(item["lonlat"]))]
    print(f"公园多边形过滤：{before} → {len(result)}")

    result.sort(key=lambda item: (order.index(item["category"]), item["name"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        yaml.safe_dump({
            "version": 1,
            "source": "amap",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "layers": {name: cfg["layers"][name] for name in order},
            "pois": result,
        }, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    counts: dict[str, int] = {}
    for item in result:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    print("已写入", out, "共", len(result), "点", counts)


if __name__ == "__main__":
    main()
