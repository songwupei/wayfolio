"""OSM 全细节矢量底图：OpenFreeMap 底图 + Protomaps z15 中文标注。

瓦片由 tools/osm_full/fetch_tiles.py 从 Protomaps 日构建里按 bbox 抽取，
本 provider 只读本地瓦片，用 MapLibre + Chromium 渲成位图。
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path

from ..crs import BBox
from .provider import Basemap

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "cache" / "osm_full"
TILES = CACHE / "tiles"
TOOL = ROOT / "tools" / "vector" / "osm_full" / "render.cjs"


def _tile_range(bbox: BBox, z: int) -> tuple[int, int, int, int]:
    n = 2**z

    def tx(lon: float) -> int:
        return int((lon + 180.0) / 360.0 * n)

    def ty(lat: float) -> int:
        rad = math.radians(lat)
        return int((1 - math.asinh(math.tan(rad)) / math.pi) / 2 * n)

    return tx(bbox.west), ty(bbox.north), tx(bbox.east), ty(bbox.south)


def _missing_tiles(bbox: BBox, min_zoom: int = 11, max_zoom: int = 15) -> list[tuple[int, int, int]]:
    missing: list[tuple[int, int, int]] = []
    for zoom in range(min_zoom, max_zoom + 1):
        x0, y0, x1, y1 = _tile_range(bbox, zoom)
        missing.extend(
            (zoom, x, y)
            for x in range(x0, x1 + 1)
            for y in range(y0, y1 + 1)
            if not (TILES / str(zoom) / str(x) / f"{y}.mvt").exists()
        )
    return missing


class OsmFullProvider:
    name = "osm-full"

    def __init__(self, style: str | None = None) -> None:
        self.style = style

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style=None,
    ) -> Basemap:
        missing = _missing_tiles(bbox)
        if missing:
            sample = "、".join(f"{z}/{x}/{y}" for z, x, y in missing[:3])
            raise RuntimeError(
                f"缺少 {len(missing)} 块 OSM 全细节瓦片（{sample}…）；"
                "先运行 python tools/osm_full/fetch_tiles.py"
            )

        style_file = ROOT / "tools" / "vector" / "osm_full" / "hybrid2_style.json"
        style_tag = hashlib.sha1(style_file.read_bytes()).hexdigest()[:8]
        key = hashlib.sha1(
            f"{bbox.as_list()}|{px[0]}x{px[1]}|{self.style or 'hybrid2'}|{style_tag}".encode()
        ).hexdigest()[:16]
        out = CACHE / "render" / f"{key}.png"
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            # 1028 CSS 宽适合 A4；A0 用 2000 宽把注记放大到可读
            base = 1028 if px[0] <= 2400 else 2000
            scale = px[0] / base
            css_h = max(1, round(px[1] / scale))
            cfg = {
                "bbox": bbox.as_list(),
                "cssWidth": base,
                "cssHeight": css_h,
                "scale": scale,
                "out": str(out),
            }
            if self.style:
                cfg["style"] = self.style
            subprocess.run(
                ["node", str(TOOL), json.dumps(cfg)],
                check=True,
                capture_output=True,
                text=True,
            )

        return Basemap(
            path=out,
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution="© OpenStreetMap contributors · Protomaps / OpenFreeMap",
            provider=self.name,
        )
