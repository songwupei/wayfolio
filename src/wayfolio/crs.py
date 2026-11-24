"""坐标系工具：WGS84 / GCJ-02 / Web Mercator。

项目约定（见 docs/plan.md §4.3）：
- 输入 YAML 一律 WGS84；
- OSM 瓦片用 WGS84（Web Mercator 投影）；
- 高德静态图用 GCJ-02；
- 一个 build 版本只用一个渲染 CRS，几何在加载时一次性转换。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

R = 6378137.0  # Web Mercator 地球半径（米）
A = 6378245.0  # GCJ-02 椭球长半轴
EE = 0.00669342162296594323  # GCJ-02 椭球偏心率平方

MAX_LAT = 85.05112878  # Web Mercator 有效纬度上限


@dataclass(frozen=True, slots=True)
class BBox:
    """WGS84 经纬度包围盒：west/south 为左下，east/north 为右上。"""

    west: float
    south: float
    east: float
    north: float

    def __post_init__(self) -> None:
        if not (-180.0 <= self.west < self.east <= 180.0):
            raise ValueError(f"经度范围非法：{self.west} .. {self.east}")
        if not (-MAX_LAT <= self.south < self.north <= MAX_LAT):
            raise ValueError(f"纬度范围非法：{self.south} .. {self.north}")

    @classmethod
    def from_sequence(cls, values: tuple[float, float, float, float] | list[float]) -> "BBox":
        if len(values) != 4:
            raise ValueError("bbox 需要 4 个数：[west, south, east, north]")
        return cls(*map(float, values))

    def as_list(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]

    @property
    def width_deg(self) -> float:
        return self.east - self.west

    @property
    def height_deg(self) -> float:
        return self.north - self.south

    @property
    def center(self) -> tuple[float, float]:
        return ((self.west + self.east) / 2, (self.south + self.north) / 2)

    def contains(self, lon: float, lat: float, eps: float = 1e-12) -> bool:
        return (
            self.west - eps <= lon <= self.east + eps
            and self.south - eps <= lat <= self.north + eps
        )

    def contains_bbox(self, other: "BBox", eps: float = 1e-12) -> bool:
        return (
            self.west - eps <= other.west
            and other.east <= self.east + eps
            and self.south - eps <= other.south
            and other.north <= self.north + eps
        )

    def intersects(self, other: "BBox", eps: float = 1e-12) -> bool:
        """是否真正相交（只贴边不算）。"""
        overlap_x = min(self.east, other.east) - max(self.west, other.west)
        overlap_y = min(self.north, other.north) - max(self.south, other.south)
        return overlap_x > eps and overlap_y > eps


# ---------------------------------------------------------------- Web Mercator


def lonlat_to_mercator(lon: float, lat: float) -> tuple[float, float]:
    """WGS84 经纬度 → Web Mercator 米。"""
    if not (abs(lat) < 90.0):
        raise ValueError(f"纬度非法：{lat}")
    x = R * math.radians(lon)
    y = R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def mercator_to_lonlat(x: float, y: float) -> tuple[float, float]:
    """Web Mercator 米 → WGS84 经纬度。"""
    lon = math.degrees(x / R)
    lat = math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2)
    return lon, lat


def bbox_to_mercator(bbox: BBox) -> tuple[float, float, float, float]:
    x0, y0 = lonlat_to_mercator(bbox.west, bbox.south)
    x1, y1 = lonlat_to_mercator(bbox.east, bbox.north)
    return x0, y0, x1, y1


def bbox_from_mercator(x0: float, y0: float, x1: float, y1: float) -> BBox:
    west, south = mercator_to_lonlat(x0, y0)
    east, north = mercator_to_lonlat(x1, y1)
    return BBox(west, south, east, north)


def bbox_aspect(bbox: BBox) -> float:
    """投影后的宽高比（视觉比例，不是经纬度比例）。"""
    x0, y0, x1, y1 = bbox_to_mercator(bbox)
    return (x1 - x0) / (y1 - y0)


# ---------------------------------------------------------------- GCJ-02


def _out_of_china(lon: float, lat: float) -> bool:
    return not (72.004 <= lon <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x: float, y: float) -> float:
    ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
    return ret


def _transform_lon(x: float, y: float) -> float:
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
    ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
    return ret


def wgs84_to_gcj02(lon: float, lat: float) -> tuple[float, float]:
    """WGS84 → GCJ-02（高德/腾讯等国内底图使用的加密坐标）。"""
    if _out_of_china(lon, lat):
        return lon, lat
    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    radlat = math.radians(lat)
    magic = 1 - EE * math.sin(radlat) ** 2
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((A * (1 - EE)) / (magic * sqrtmagic) * math.pi)
    dlon = (dlon * 180.0) / (A / sqrtmagic * math.cos(radlat) * math.pi)
    return lon + dlon, lat + dlat


def gcj02_to_wgs84(lon: float, lat: float) -> tuple[float, float]:
    """GCJ-02 → WGS84；用不动点迭代求逆，误差 < 1e-9°。"""
    if _out_of_china(lon, lat):
        return lon, lat
    wlon, wlat = lon, lat
    for _ in range(30):
        glon, glat = wgs84_to_gcj02(wlon, wlat)
        dlon, dlat = glon - lon, glat - lat
        wlon -= dlon
        wlat -= dlat
        if abs(dlon) < 1e-10 and abs(dlat) < 1e-10:
            break
    return wlon, wlat


def transform_bbox(bbox: BBox, fn) -> BBox:
    """对 bbox 的四个角做坐标转换，再取外接矩形；fn 为 (lon, lat) -> (lon, lat)。"""
    corners = [
        fn(bbox.west, bbox.south),
        fn(bbox.east, bbox.south),
        fn(bbox.west, bbox.north),
        fn(bbox.east, bbox.north),
    ]
    lons = [c[0] for c in corners]
    lats = [c[1] for c in corners]
    return BBox(min(lons), min(lats), max(lons), max(lats))
