"""高德栅格瓦片 provider（GCJ-02，中文注记）：下载、缓存、拼接、裁切。"""

from __future__ import annotations

import hashlib
import math
import os
import time
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

from ..crs import BBox, bbox_to_mercator
from ..style import Style, apply_map_treatment
from .provider import Basemap

ROOT = Path(__file__).resolve().parents[3]
TILE_CACHE = ROOT / "cache" / "basemap" / "amaptiles"
IMAGE_CACHE = ROOT / "cache" / "basemap" / "amapstyled"
DEFAULT_URL = "https://webrd0{s}.is.autonavi.com/appmaptile?lang={lang}&size=1&scale=1&style=8&x={x}&y={y}&z={z}"
UA = "Mozilla/5.0 (wayfolio; personal map booklet)"

WORLD = 2 * math.pi * 6378137.0
TILE = 256


def _tile_x(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (2**z)


def _tile_y(lat: float, z: int) -> float:
    rad = math.radians(lat)
    n = math.log(math.tan(rad) + 1 / math.cos(rad))
    return (1 - n / math.pi) / 2 * (2**z)


def choose_zoom(bbox: BBox, px: tuple[int, int], max_zoom: int = 18) -> int:
    """选能覆盖目标像素密度的最粗 zoom（避免无谓下载）。"""
    x0, _, x1, _ = bbox_to_mercator(bbox)
    target_mpp = (x1 - x0) / px[0]
    z = math.log2(WORLD / (TILE * target_mpp))
    return max(1, min(max_zoom, math.ceil(z)))


def _is_flat_blue(tile: Image.Image) -> bool:
    """高德对整块水面会返回单色瓦片，颜色常与相邻瓦片的水面不一致。"""
    arr = np.asarray(tile)
    spans = arr.max(axis=(0, 1)) - arr.min(axis=(0, 1))
    if int(spans.max()) > 2:
        return False
    red, green, blue = (int(v) for v in arr[0, 0])
    return blue > red + 20 and blue > green + 10


def _repair_flat_water(canvas: Image.Image, blocks: list[tuple[int, int]]) -> Image.Image:
    """把单色水面瓦片统一到页面里真实水面的颜色，消掉方格接缝。"""
    if not blocks:
        return canvas
    arr = np.array(canvas)
    flat = np.zeros(arr.shape[:2], dtype=bool)
    for left, top in blocks:
        flat[top : top + TILE, left : left + TILE] = True
    sample = arr[~flat]
    if sample.shape[0] < 2000:
        return canvas
    step = max(1, sample.shape[0] // 200_000)
    sample = sample[::step]
    red, green, blue = (sample[:, c].astype(int) for c in range(3))
    water = (blue > red + 15) & (blue > green + 8) & (blue > 140)
    if water.sum() < 500:
        return canvas
    ref = np.median(sample[water], axis=0)
    changed = False
    for left, top in blocks:
        colour = arr[top, left].astype(int)
        if np.abs(colour - ref).max() > 4:
            arr[top : top + TILE, left : left + TILE] = ref.astype(np.uint8)
            changed = True
    return Image.fromarray(arr) if changed else canvas


class AmapTileProvider:
    name = "amap"

    def __init__(self, url: str | None = None, pause: float = 0.15, lang: str = "zh_cn") -> None:
        self.url = url or os.environ.get("WAYFOLIO_AMAP_TILE_URL", DEFAULT_URL)
        self.lang = lang
        self.name = "amap-en" if lang.startswith("en") else "amap"
        self.pause = pause
        self._n = 0
        self._missing: list[tuple[int, int, int]] = []
        self._client = httpx.Client(
            timeout=20, headers={"User-Agent": UA}, follow_redirects=True
        )

    def _tile(self, z: int, x: int, y: int) -> Image.Image | None:
        # 按语言分目录：lang=en 与 zh_cn 是两套瓦片，不能共用缓存
        path = TILE_CACHE / self.lang / str(z) / str(x) / f"{y}.png"
        if path.exists():
            try:
                return Image.open(path).convert("RGB")
            except OSError:
                path.unlink(missing_ok=True)
        self._n += 1
        url = self.url.format(z=z, x=x, y=y, s=1 + self._n % 4, lang=self.lang)
        try:
            resp = self._client.get(url)
            if resp.status_code != 200 or not resp.headers.get(
                "content-type", ""
            ).startswith("image/"):
                self._missing.append((z, x, y))
                return None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(resp.content)
            time.sleep(self.pause)
            return Image.open(path).convert("RGB")
        except Exception:  # noqa: BLE001 - 单块失败记录后由 fetch 统一报错
            self._missing.append((z, x, y))
            return None

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
        zoom: int | None = None,
    ) -> Basemap:
        z = zoom if zoom is not None else choose_zoom(bbox, px)
        z = max(1, min(18, z))
        self._missing = []
        wx0, wy1 = _tile_x(bbox.west, z), _tile_y(bbox.north, z)
        wx1, wy0 = _tile_x(bbox.east, z), _tile_y(bbox.south, z)

        tx0, ty0 = math.floor(wx0), math.floor(wy1)
        tx1, ty1 = math.floor(wx1), math.floor(wy0)

        cols, rows = tx1 - tx0 + 1, ty1 - ty0 + 1
        canvas = Image.new("RGB", (cols * TILE, rows * TILE), "#F7F3EA")
        flat_blocks: list[tuple[int, int]] = []
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                tile = self._tile(z, tx, ty)
                if tile is not None:
                    position = ((tx - tx0) * TILE, (ty - ty0) * TILE)
                    canvas.paste(tile, position)
                    if _is_flat_blue(tile):
                        flat_blocks.append(position)
        canvas = _repair_flat_water(canvas, flat_blocks)
        if self._missing:
            sample = "、".join(f"{z}/{x}/{y}" for z, x, y in self._missing[:3])
            raise RuntimeError(
                f"{len(self._missing)} 块高德瓦片下载失败（{sample}…）；"
                "已下载的会留在缓存，重跑即可补齐"
            )

        # 把页面 bbox 的经纬度换成拼接图上的像素位置
        left = (wx0 - tx0) * TILE
        right = (wx1 - tx0) * TILE
        top = (wy1 - ty0) * TILE
        bottom = (wy0 - ty0) * TILE

        crop = canvas.crop(
            (round(left), round(top), round(right), round(bottom))
        ).resize(px, Image.LANCZOS)
        if style is not None:
            crop = apply_map_treatment(crop, style)

        tag = "" if style is None else f"-{style.name}"
        key = hashlib.sha1(
            f"{bbox.as_list()}|{px[0]}x{px[1]}|{z}|{self.url}|{self.lang}{tag}".encode()
        ).hexdigest()[:16]
        IMAGE_CACHE.mkdir(parents=True, exist_ok=True)
        out = IMAGE_CACHE / f"amap-{key}.png"
        crop.save(out, optimize=True)

        attribution = (
            "© AMap · personal use"
            if self.lang.startswith("en")
            else "© 高德地图 · 个人使用"
        )
        return Basemap(
            path=out,
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution=attribution,
            provider=self.name,
        )
