"""OSM 瓦片 provider：下载、缓存、拼接、按页面 bbox 裁切。

默认走 tile.openstreetmap.de：它的样式内嵌中日韩字形，中文地名不会出现方块。
缓存按瓦片主机分目录，换样式不会串味。
"""

from __future__ import annotations

import hashlib
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import httpx
from PIL import Image

from ..crs import BBox, bbox_to_mercator
from ..style import Style, apply_map_treatment
from .provider import Basemap

ROOT = Path(__file__).resolve().parents[3]
TILE_CACHE = ROOT / "cache" / "basemap" / "osm"
IMAGE_CACHE = ROOT / "cache" / "basemap" / "styled"
DEFAULT_URL = "https://tile.openstreetmap.de/{z}/{x}/{y}.png"
# HOT 样式只渲染本地名（中文），不带 osml10n 转写；标签比 .de 稀。
HOT_URL = "https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png"
UA = "wayfolio/0.0.1 (personal map booklet)"

WORLD = 2 * math.pi * 6378137.0
TILE = 256


def _tile_x(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (2**z)


def _tile_y(lat: float, z: int) -> float:
    rad = math.radians(lat)
    n = math.log(math.tan(rad) + 1 / math.cos(rad))
    return (1 - n / math.pi) / 2 * (2**z)


def choose_zoom(bbox: BBox, px: tuple[int, int], max_zoom: int = 19) -> int:
    """选能覆盖目标像素密度的最粗 zoom（避免无谓下载）。"""
    x0, _, x1, _ = bbox_to_mercator(bbox)
    target_mpp = (x1 - x0) / px[0]
    z = math.log2(WORLD / (TILE * target_mpp))
    return max(1, min(max_zoom, math.ceil(z)))


class OsmProvider:
    name = "osm"

    def __init__(
        self,
        url: str | None = None,
        pause: float = 0.5,
        name: str | None = None,
        cache_key: str | None = None,
        attribution: str | None = None,
        max_zoom: int = 19,
        timeout: float = 20,
        shards: str = "a",
        workers: int = 1,
    ) -> None:
        self.url = url or os.environ.get("WAYFOLIO_OSM_TILE_URL", DEFAULT_URL)
        # 缓存目录默认按主机名；HOT 与 osmfr 同主机不同路径，需显式给 cache_key
        self.style = cache_key or urlparse(self.url).netloc or "osm"
        self.name = name or type(self).name
        self.attribution = attribution or f"© OpenStreetMap contributors · {self.style}"
        self.max_zoom = max_zoom
        self.pause = pause
        self.shards = shards or "a"
        self.workers = max(1, workers)
        self._n = 0
        self._missing: list[tuple[int, int, int]] = []
        self._client = httpx.Client(
            timeout=timeout, headers={"User-Agent": UA}, follow_redirects=True
        )

    def _tile(self, z: int, x: int, y: int) -> Image.Image | None:
        # 串行 + 0.5s 间隔 ≈ 2 req/s，符合 OSM 瓦片使用政策；缓存命中时不等待
        path = TILE_CACHE / self.style / str(z) / str(x) / f"{y}.png"
        if path.exists():
            try:
                return Image.open(path).convert("RGB")
            except OSError:
                path.unlink(missing_ok=True)
        shard = self.shards[self._n % len(self.shards)]
        self._n += 1
        url = self.url.format(z=z, x=x, y=y, s=shard)
        for attempt in range(1, 4):
            try:
                resp = self._client.get(url)
            except Exception:  # noqa: BLE001 - 网络抖动重试
                time.sleep(1.5 * attempt)
                continue
            if resp.status_code == 200 and resp.headers.get(
                "content-type", ""
            ).startswith("image/"):
                try:
                    tile = Image.open(BytesIO(resp.content)).convert("RGB")
                except OSError:
                    time.sleep(1.5 * attempt)
                    continue
                if tile.size != (TILE, TILE):
                    time.sleep(1.5 * attempt)
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(resp.content)
                time.sleep(self.pause)
                return tile
            # 429/503 是限流，退避久一点；其它错误也重试
            time.sleep(5 * attempt if resp.status_code in (429, 503) else 1.5 * attempt)
        self._missing.append((z, x, y))
        return None

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
    ) -> Basemap:
        z = choose_zoom(bbox, px, max_zoom=self.max_zoom)
        self._missing = []
        wx0, wy1 = _tile_x(bbox.west, z), _tile_y(bbox.north, z)
        wx1, wy0 = _tile_x(bbox.east, z), _tile_y(bbox.south, z)

        tx0, ty0 = math.floor(wx0), math.floor(wy1)
        tx1, ty1 = math.floor(wx1), math.floor(wy0)

        cols, rows = tx1 - tx0 + 1, ty1 - ty0 + 1
        canvas = Image.new("RGB", (cols * TILE, rows * TILE), "#F7F3EA")
        positions = [(tx, ty) for ty in range(ty0, ty1 + 1) for tx in range(tx0, tx1 + 1)]
        if self.workers > 1:
            # 并发数 ≤2、每块间隔 pause，总速率仍受控（OSM 政策：≤2 线程 / ≤2 req/s）
            with ThreadPoolExecutor(max_workers=self.workers) as pool:
                tiles = list(pool.map(lambda pos: self._tile(z, pos[0], pos[1]), positions))
        else:
            tiles = [self._tile(z, tx, ty) for tx, ty in positions]
        for (tx, ty), tile in zip(positions, tiles):
            if tile is not None:
                canvas.paste(tile, ((tx - tx0) * TILE, (ty - ty0) * TILE))

        if self._missing:
            sample = "、".join(f"{z}/{x}/{y}" for z, x, y in self._missing[:3])
            raise RuntimeError(
                f"{len(self._missing)} 块 OSM 瓦片下载失败（{sample}…）；"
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
            f"{bbox.as_list()}|{px[0]}x{px[1]}|{z}|{self.url}{tag}".encode()
        ).hexdigest()[:16]
        IMAGE_CACHE.mkdir(parents=True, exist_ok=True)
        out = IMAGE_CACHE / f"osm-{key}.png"
        crop.save(out, optimize=True)

        return Basemap(
            path=out,
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution=self.attribution,
            provider=self.name,
        )
