"""高德静态图 provider（中文参考版，GCJ-02）。"""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path

import httpx
from PIL import Image

from ..crs import BBox, bbox_to_mercator
from ..style import Style, apply_map_treatment
from .provider import Basemap

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "cache" / "basemap" / "amap"
WORLD = 2 * math.pi * 6378137.0
TILE = 256
MAX_ZOOM = 16  # 实测：scale=2 下 16 已是上限（约 0.92 m/px）


def _coverage(z: int) -> float:
    """1024 逻辑像素在 zoom z 下覆盖的 Mercator 米数；scale=2 不改变覆盖。"""
    return 1024 * WORLD / (TILE * 2**z)


class AmapStaticProvider:
    name = "amap"

    def __init__(self, key: str | None = None) -> None:
        self.key = key or os.environ.get("AMAP_API_KEY_S") or os.environ.get("AMAP_KEY")
        if not self.key:
            raise ValueError("高德静态图需要 AMAP_API_KEY_S")

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
    ) -> Basemap:
        x0, y0, x1, y1 = bbox_to_mercator(bbox)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        lon_c, lat_c = self._center_lonlat(cx, cy)

        z = MAX_ZOOM
        while z > 10 and _coverage(z) < max(x1 - x0, y1 - y0):
            z -= 1
        cov = _coverage(z)
        span_px = 2048  # scale=2 的输出边长

        left = span_px / 2 + (x0 - cx) / cov * span_px
        right = span_px / 2 + (x1 - cx) / cov * span_px
        top = span_px / 2 - (y1 - cy) / cov * span_px
        bottom = span_px / 2 - (y0 - cy) / cov * span_px
        left, right = max(0, left), min(span_px, right)
        top, bottom = max(0, top), min(span_px, bottom)

        key = hashlib.sha1(
            f"{bbox.as_list()}|{px[0]}x{px[1]}|{z}".encode()
        ).hexdigest()[:16]
        CACHE.mkdir(parents=True, exist_ok=True)
        path = CACHE / f"{key}.png"

        if not path.exists():
            resp = httpx.get(
                "https://restapi.amap.com/v3/staticmap",
                params={
                    "location": f"{lon_c:.6f},{lat_c:.6f}",
                    "zoom": str(z),
                    "size": "1024*1024",
                    "scale": "2",
                    "key": self.key,
                },
                timeout=30,
            )
            if not resp.headers.get("content-type", "").startswith("image/"):
                raise ValueError(f"高德静态图失败：{resp.text[:120]}")
            raw = CACHE / f"{key}-raw.png"
            raw.write_bytes(resp.content)
            img = Image.open(raw).convert("RGB")
            img = img.crop((round(left), round(top), round(right), round(bottom)))
            native_w = img.width
            img = img.resize(px, Image.LANCZOS)
            if style is not None:
                img = apply_map_treatment(img, style)
            img.save(path, optimize=True)
            raw.unlink(missing_ok=True)
            actual_dpi = native_w / (px[0] / dpi)
        else:
            img = Image.open(path)
            actual_dpi = img.width / (px[0] / dpi)

        return Basemap(
            path=path,
            bbox=bbox,
            px=px,
            dpi=round(actual_dpi, 1),
            attribution="© 高德地图 · 参考版",
            provider=self.name,
        )

    @staticmethod
    def _center_lonlat(mx: float, my: float) -> tuple[float, float]:
        lon = math.degrees(mx / 6378137.0)
        lat = math.degrees(2 * math.atan(math.exp(my / 6378137.0)) - math.pi / 2)
        return lon, lat
