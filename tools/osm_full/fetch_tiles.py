"""从 Protomaps 日构建按 bbox 抽取 z11–z15 瓦片（PMTiles range 请求）。

用法：
    python tools/osm_full/fetch_tiles.py \
        --bbox 116.305,39.934,116.331,39.950 \
        --url https://build.protomaps.com/20261123.pmtiles

产物：cache/osm_full/tiles/{z}/{x}/{y}.mvt（已解压 MVT）。
依赖：pmtiles、httpx。
"""

from __future__ import annotations

import argparse
import gzip
import math
from pathlib import Path

import httpx
from pmtiles.reader import Reader

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "cache" / "osm_full" / "tiles"


def tile_range(bbox: tuple[float, float, float, float], z: int):
    west, south, east, north = bbox
    n = 2**z

    def tx(lon):
        return int((lon + 180.0) / 360.0 * n)

    def ty(lat):
        rad = math.radians(lat)
        return int((1 - math.asinh(math.tan(rad)) / math.pi) / 2 * n)

    return tx(west), ty(north), tx(east), ty(south)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", required=True, help="west,south,east,north")
    ap.add_argument("--url", default="https://build.protomaps.com/20261123.pmtiles")
    ap.add_argument("--minzoom", type=int, default=11)
    ap.add_argument("--maxzoom", type=int, default=15)
    args = ap.parse_args()
    bbox = tuple(float(v) for v in args.bbox.split(","))
    assert len(bbox) == 4

    client = httpx.Client(timeout=60, headers={"User-Agent": "wayfolio/0.0.1"})

    def get_bytes(offset: int, length: int) -> bytes:
        resp = client.get(
            args.url, headers={"Range": f"bytes={offset}-{offset + length - 1}"}
        )
        resp.raise_for_status()
        return resp.content

    reader = Reader(get_bytes)
    total = 0
    for z in range(args.minzoom, args.maxzoom + 1):
        x0, y0, x1, y1 = tile_range(bbox, z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                path = OUT / str(z) / str(x) / f"{y}.mvt"
                if path.exists():
                    continue
                data = reader.get(z, x, y)
                if not data:
                    continue
                try:
                    raw = gzip.decompress(data)
                except OSError:
                    raw = data
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                total += 1
    print(f"已写入 {total} 块瓦片到 {OUT}")


if __name__ == "__main__":
    main()
