"""矢量底图 provider：SinoGDB GPKG → GeoJSON → MapLibre → PNG。"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import warnings
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

import geopandas as gpd
import yaml
from shapely.geometry import LineString, box, shape
from shapely.ops import unary_union

from ..cache_admin import write_render_manifest
from ..crs import BBox
from ..icons import icon_dir, resolve_style
from ..source import SourcePack, load_regions, resolve_region, source_tag_for_config
from ..style import Style
from .provider import Basemap

from ..paths import ROOT
CACHE = ROOT / "cache" / "vector"
TOOL = ROOT / "tools" / "vector" / "render-one.cjs"
POI_DATA = ROOT / "data" / "pois_amap.yaml"
POI_CONFIG = ROOT / "config" / "poi_layers.yaml"
MAX_TILE_PX = 3500
TILE_OVERLAP = 128
# 渲染管线版本：只有会改变底图像素的改动才需要 bump。
# 不再 hash vector.py 本身，避免无关代码改动把 600MB 缓存全部作废。
RENDER_VERSION = "v22"


def _resolve_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def _mercator_y(lat: float) -> float:
    lat = max(-85.0, min(85.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _inv_mercator_y(y: float) -> float:
    return math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)


def _sub_bbox(bbox: BBox, full_w: int, full_h: int, left: int, top: int, width: int, height: int) -> BBox:
    """按 WebMercator 像素窗口切子 bbox（允许越界，tile 外扩用）。"""
    x0, x1 = bbox.west, bbox.east
    y_top, y_bottom = _mercator_y(bbox.north), _mercator_y(bbox.south)
    west = x0 + (x1 - x0) * left / full_w
    east = x0 + (x1 - x0) * (left + width) / full_w
    north = _inv_mercator_y(y_top + (y_bottom - y_top) * top / full_h)
    south = _inv_mercator_y(y_top + (y_bottom - y_top) * (top + height) / full_h)
    return BBox(west, south, east, north)


class VectorProvider:
    name = "vector"

    def __init__(
        self,
        config_path: Path | str = ROOT / "config" / "vector.yaml",
        theme=None,
        poi_data: Path | str | None = None,
        amap_pois: bool = True,
        amap_labels: bool = True,
        transit_path: Path | str | None = None,
        transit: bool = True,
        transit_stations: bool = True,
        visual_scale: float = 1.0,
        design_width: float | None = None,
        transit_style: str = "color",
        transit_label_mode: str = "auto",
        transit_label_spacing: int = 400,
        transit_label_allow_overlap: bool = False,
        transit_label_size: float = 10,
        transit_label_font: str = "IBM Plex Sans",
        transit_label_halo_width: float = 1.6,
        transit_label_padding: float = 2,
        transit_label_keep_upright: bool = True,
        transit_label_placement: str = "line",
        transit_label_color: str = "line",
        transit_label_halo_color: str = "paper",
        poi_icon_scale: float = 1.0,
        poi_label_scale: float = 1.0,
        road_label_max_per_name: int = 2,
        labels_override=None,
        amap_poi_levels=None,
        amap_poi_categories=None,
        transit_lines=None,
        icon_style: str | None = None,
        label_lang: str = "zh",
    ) -> None:
        self.cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
        self.source_cfg = dict(self.cfg.get("source") or {})
        self.source_mode = str(self.source_cfg.get("mode", "auto"))
        if self.source_mode not in ("auto", "pack", "gpkg"):
            raise ValueError("vector.source.mode 只能是 auto / pack / gpkg")
        self.source_cache_dir = _resolve_path(self.source_cfg.get("cache_dir", "cache/sources"))
        self.source_regions_path = _resolve_path(
            self.source_cfg.get("regions", "config/source_regions.yaml")
        )
        try:
            self.regions = load_regions(self.source_regions_path)
        except Exception as exc:
            warnings.warn(f"源区域配置读取失败：{exc}", RuntimeWarning, stacklevel=2)
            self.regions = {}
        self.datasets_tag = hashlib.sha1(
            json.dumps(self.cfg.get("datasets") or {}, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()[:8]
        self.theme = theme
        self.poi_data = Path(poi_data) if poi_data else POI_DATA
        self.amap_pois = amap_pois
        self.amap_labels = amap_labels
        self.label_lang = "en" if label_lang == "en" else "zh"
        self.transit_path = Path(transit_path) if transit_path else None
        self.transit = transit
        self.transit_stations = transit_stations
        self.visual_scale = visual_scale
        # MapLibre 的设计宽度：A0 用 2000px，A3/A4 用 1028px。
        # 不能按输出像素宽度自动切 2000，否则 A3/A4 300dpi 会把标签缩小一半。
        self.design_width = design_width
        self.transit_style = transit_style
        self.transit_label_mode = transit_label_mode
        self.transit_label_spacing = transit_label_spacing
        self.transit_label_allow_overlap = transit_label_allow_overlap
        self.transit_label_size = transit_label_size
        self.transit_label_font = transit_label_font
        self.transit_label_halo_width = transit_label_halo_width
        self.transit_label_padding = transit_label_padding
        self.transit_label_keep_upright = transit_label_keep_upright
        self.transit_label_placement = transit_label_placement
        self.transit_label_color = transit_label_color
        self.transit_label_halo_color = transit_label_halo_color
        self.poi_icon_scale = poi_icon_scale
        self.poi_label_scale = poi_label_scale
        self.road_label_max_per_name = road_label_max_per_name
        self.labels_override = labels_override
        self.amap_poi_levels = amap_poi_levels
        self.amap_poi_categories = amap_poi_categories
        self.transit_lines = transit_lines
        self.icon_style = resolve_style(theme, icon_style)
        self.icon_dir = icon_dir(theme, self.icon_style)
        self.icon_fallback = ROOT / "assets" / "amap-icons" / "badges"

    def _line_label(self, item: dict) -> str:
        """地铁线名：英文版优先 label_en，其次把「16号线」转成 Line 16。"""
        if self.label_lang == "en":
            from ..localize import line_label_en

            return line_label_en(item) or str(item.get("label") or item.get("name") or "")
        return str(item.get("label") or item.get("name") or "")

    def _source_pack(self, bbox: BBox) -> SourcePack | None:
        """按页面 bbox 找区域包；找不到时按配置回退到外部 GPKG。"""
        if self.source_mode == "gpkg":
            return None
        region = resolve_region(bbox.as_list(), self.regions)
        if region is None:
            if self.source_mode == "pack":
                raise RuntimeError(
                    f"没有源区域完整包含 bbox {bbox.as_list()}；"
                    f"请检查 {self.source_regions_path} 或加宽区域"
                )
            if self.regions:
                warnings.warn(
                    f"bbox {bbox.as_list()} 不在任何源区域内，回退读取外部 GPKG",
                    RuntimeWarning,
                    stacklevel=2,
                )
            return None
        pack = SourcePack.open(region, self.source_cache_dir)
        if pack is None:
            if self.source_mode == "pack":
                raise RuntimeError(
                    f"源包 {region.name} 不存在；接上外部硬盘后运行 "
                    f"`wayfolio source pack --region {region.name}`"
                )
            warnings.warn(
                f"源包 {region.name} 不存在，回退读取外部 GPKG；"
                f"建议运行 `wayfolio source pack --region {region.name}`",
                RuntimeWarning,
                stacklevel=2,
            )
            return None
        missing = sorted(set(self.cfg.get("datasets") or {}) - set(pack.datasets))
        if missing:
            message = (
                f"源包 {region.name}/{pack.generation} 缺少数据集：{', '.join(missing)}；"
                f"运行 `wayfolio source pack --region {region.name} --refresh`"
            )
            if self.source_mode == "pack":
                raise RuntimeError(message)
            warnings.warn(message + "，回退外部 GPKG", RuntimeWarning, stacklevel=2)
            return None
        return pack

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
    ) -> Basemap:
        poi_tag = ""
        if self.poi_data.exists() and POI_CONFIG.exists():
            poi_tag = hashlib.sha1(
                (self.poi_data.read_bytes() + POI_CONFIG.read_bytes())
            ).hexdigest()[:10]
        icon_root = self.icon_dir or self.icon_fallback
        icon_files = sorted(icon_root.glob("*.png"))
        fallback_files = sorted(self.icon_fallback.glob("*.png"))
        icon_tag = hashlib.sha1(
            (
                f"{getattr(self.theme, 'id', 'default')}|{self.icon_style}|"
                + "".join(f.name + f.read_bytes().hex() for f in icon_files)
                + "|fallback|"
                + "".join(f.name + f.read_bytes().hex() for f in fallback_files)
            ).encode()
        ).hexdigest()[:10]
        render_tag = ""
        render_files = [ROOT / "tools" / "vector" / "render.html", ROOT / "tools" / "vector" / "render-one.cjs"]
        if all(f.exists() for f in render_files):
            render_tag = hashlib.sha1(b"".join(f.read_bytes() for f in render_files)).hexdigest()[:10]
        poi_tag = poi_tag + ("1" if self.amap_pois else "0") + ("1" if self.amap_labels else "0")
        transit_tag = "0"
        if self.transit and self.transit_path and self.transit_path.exists():
            transit_tag = hashlib.sha1(self.transit_path.read_bytes()).hexdigest()[:10]
            transit_tag += "1" if self.transit_stations else "0"
        base = self.design_width if self.design_width else (1028.0 if px[0] <= 2400 else 2000.0)
        theme_tag = "default"
        if self.theme is not None:
            theme_tag = hashlib.sha1(
                json.dumps(self.theme.colors, sort_keys=True).encode()
            ).hexdigest()[:10]
        label_tag = "none"
        if self.labels_override is not None and not self.labels_override.empty:
            raw = {
                "labels": {k: vars(v) for k, v in self.labels_override.labels.items()},
                "poi_labels": {k: vars(v) for k, v in self.labels_override.poi_labels.items()},
                "roads": self.labels_override.roads,
            }
            label_tag = hashlib.sha1(
                json.dumps(raw, sort_keys=True, default=str).encode()
            ).hexdigest()[:10]
        source = self._source_pack(bbox)
        source_tag = source.tag if source is not None else source_tag_for_config(self.cfg)
        key = hashlib.sha1(
            f"lang{self.label_lang}|{bbox.as_list()}|{px[0]}x{px[1]}|{self.cfg.get('renderer', {}).get('dpi', 150)}|{theme_tag}|{poi_tag}|{label_tag}|{transit_tag}|{icon_tag}|{render_tag}|vs{self.visual_scale:.2f}|poi{self.poi_icon_scale:.2f}/{self.poi_label_scale:.2f}|rl{self.road_label_max_per_name}|pl{self.amap_poi_levels}|pc{self.amap_poi_categories}|tl{self.transit_lines}|ts{self.transit_style}|tl{self.transit_label_mode}{self.transit_label_spacing}{self.transit_label_size}{self.transit_label_placement}|base{base:.0f}|src{source_tag}|ds{self.datasets_tag}|{RENDER_VERSION}".encode()
        ).hexdigest()[:16]
        work = CACHE / key
        work.mkdir(parents=True, exist_ok=True)
        out = work / "basemap.png"
        source_meta = {
            "mode": "pack" if source is not None else "gpkg",
            "region": source.region.name if source is not None else None,
            "generation": source.generation if source is not None else None,
            "tag": source_tag,
        }
        (work / "source.json").write_text(
            json.dumps(source_meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        write_render_manifest(
            work,
            key=key,
            bbox=bbox.as_list(),
            px=px,
            dpi=dpi,
            theme=self.theme.id if self.theme is not None else None,
            source=source_meta,
        )

        if not out.exists():
            clip = box(bbox.west, bbox.south, bbox.east, bbox.north)
            road_feats = []
            for name, ds in self.cfg["datasets"].items():
                gdf = None
                if source is not None:
                    try:
                        gdf = source.read(name, bbox.as_list())
                    except Exception as exc:
                        if self.source_mode == "pack":
                            raise RuntimeError(
                                f"源包 {source.dir} 读取 {name} 失败：{exc}"
                            ) from exc
                        warnings.warn(
                            f"源包 {source.generation} 读取 {name} 失败，回退外部 GPKG：{exc}",
                            RuntimeWarning,
                            stacklevel=2,
                        )
                if gdf is None:
                    try:
                        gdf = gpd.read_file(
                            ds["path"], layer=ds["layer"], bbox=tuple(bbox.as_list())
                        )
                    except Exception as exc:
                        hint = (
                            f"源包 {source.generation} 中没有 {name}；"
                            if source is not None
                            else "没有可用源包；"
                        )
                        raise RuntimeError(
                            f"读取矢量图层 {name} 失败：{ds['path']}\n"
                            f"{hint}接上外部硬盘后运行 "
                            f"`wayfolio source pack --region <区域>`"
                        ) from exc
                gdf = gdf[gdf.geometry.notna()].copy()
                gdf["geometry"] = gdf.geometry.intersection(clip)
                gdf = gdf[~gdf.geometry.is_empty]
                keep = [c for c in ("name", "highway", "landuse", "LandClass", "BldgClass") if c in gdf.columns]
                feats = [
                    {
                        "type": "Feature",
                        "properties": {k: (None if row[k] is None or str(row[k]) == "nan" else str(row[k])) for k in keep},
                        "geometry": row.geometry.__geo_interface__,
                    }
                    for _, row in gdf.iterrows()
                ]
                if name == "roads":
                    road_feats = feats
                    groups = {}
                    for feat in feats:
                        nm = feat["properties"].get("name")
                        if nm:
                            groups.setdefault(nm, []).append(feat)
                    max_n = max(0, self.road_label_max_per_name)
                    for group in groups.values():
                        ranked = sorted(group, key=lambda f: shape(f["geometry"]).length, reverse=True)
                        keep = {id(f) for f in ranked[:max_n]}
                        for feat in group:
                            feat["properties"]["label_ok"] = id(feat) in keep
                (work / f"{name}.geojson").write_text(
                    json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False)
                )
            manual_roads = []
            manual_road_layers = []
            hidden_road_names = []
            if self.labels_override is not None and self.labels_override.roads:
                for spec in self.labels_override.roads:
                    name = str(spec.get("name", ""))
                    text = str(spec.get("text") or name)
                    if name:
                        hidden_road_names.append(name)
                    if not spec.get("show", True):
                        continue
                    spacing = float(spec.get("spacing", 250))
                    size = float(spec.get("size", 12))
                    manual_road_layers.append({"name": name, "spacing": spacing, "size": size})
                    points = spec.get("points")
                    if points:
                        manual_roads.append({
                            "type": "Feature",
                            "properties": {"text": text, "road": name},
                            "geometry": {"type": "LineString", "coordinates": points},
                        })
                    elif name:
                        for feat in road_feats:
                            if feat["properties"].get("name") == name:
                                manual_roads.append({
                                    "type": "Feature",
                                    "properties": {"text": text, "road": name},
                                    "geometry": feat["geometry"],
                                })
            if manual_roads:
                (work / "manual_roads.geojson").write_text(
                    json.dumps({"type": "FeatureCollection", "features": manual_roads}, ensure_ascii=False)
                )

            poi_layers = {}
            if self.amap_pois and POI_CONFIG.exists():
                poi_layers = {
                    k: v for k, v in yaml.safe_load(
                        POI_CONFIG.read_text(encoding="utf-8")
                    ).get("layers", {}).items()
                    if v.get("enabled", True)
                }
            features = []
            if (self.amap_pois or self.amap_labels) and self.poi_data.exists():
                for item in yaml.safe_load(self.poi_data.read_text(encoding="utf-8")).get("pois", []):
                    if item.get("hidden"):
                        continue
                    ft = item.get("feature_type", "poi")
                    if ft == "label" and not self.amap_labels:
                        continue
                    if ft != "label" and not self.amap_pois:
                        continue
                    item_id = str(item.get("id", ""))
                    is_poi = ft != "label"
                    if is_poi and self.amap_poi_levels is not None:
                        if int(item.get("level", 1)) not in self.amap_poi_levels:
                            continue
                    if is_poi and self.amap_poi_categories is not None:
                        if str(item.get("category", "")) not in self.amap_poi_categories:
                            continue
                    override = None
                    if self.labels_override is not None:
                        source = (
                            self.labels_override.poi_labels
                            if is_poi else self.labels_override.labels
                        )
                        override = source.get(item_id)
                    # 条目可以只画图标、不画名字（例如与门同名的公交站），
                    # labels_override 的 show=false 仍然优先。
                    hide_label = bool(item.get("label_hide", False))
                    if override is not None and not override.show:
                        hide_label = True
                    if not is_poi and hide_label:
                        continue
                    lonlat = item.get("lonlat", [])
                    display_name = item.get("name_en") if self.label_lang == "en" and item.get("name_en") else item.get("name", "")
                    name = str(display_name).removeprefix("紫竹院公园-")
                    angle = item.get("angle", 0)
                    label_size = item.get("label_size", 11)
                    label_offset = [0, 1.15]
                    if override is not None:
                        if not is_poi and override.lonlat is not None:
                            lonlat = list(override.lonlat)
                        if override.text:
                            name = override.text
                        if override.angle is not None:
                            angle = override.angle
                        if override.size is not None:
                            label_size = override.size
                        if override.offset is not None:
                            label_offset = list(override.offset)
                    features.append({
                        "type": "Feature",
                        "properties": {
                            "id": item_id,
                            "name": name,
                            "category": item.get("category", ""),
                            "level": item.get("level", 1),
                            "feature_type": item.get("feature_type", "poi"),
                            "kind": item.get("kind", item.get("category", "")),
                            "angle": angle,
                            "label_size": label_size,
                            "label_offset": label_offset,
                            "label_hide": hide_label,
                        },
                        "geometry": {"type": "Point", "coordinates": lonlat},
                    })
            (work / "pois.geojson").write_text(
                json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False)
            )
            transit_geojson = None
            manual_transit = []
            manual_transit_layers = []
            hidden_transit_names = []
            if self.transit and self.transit_path and self.transit_path.exists():
                tdata = yaml.safe_load(self.transit_path.read_text(encoding="utf-8")) or {}
                tfeatures = []
                colors = {m.get("id"): m.get("color", "#666666") for m in tdata.get("metro", [])}
                for m in tdata.get("metro", []):
                    if not m.get("show", True):
                        continue
                    if self.transit_lines is not None and m.get("id") not in self.transit_lines:
                        continue
                    for coords in m.get("lines", []):
                        if len(coords) >= 2:
                            tfeatures.append({
                                "type": "Feature",
                                "properties": {
                                    "kind": "line", "id": m.get("id", ""),
                                    "name": m.get("name", ""), "label": self._line_label(m),
                                    "color": m.get("color", "#666666"),
                                    "width": m.get("width", 2.0),
                                },
                                "geometry": {"type": "LineString", "coordinates": coords},
                            })
                    # auto 模式：合并成一条可见线，交给 MapLibre 沿线排字
                    if m.get("lines") and self.transit_label_mode == "auto":
                        line = unary_union([LineString(seg) for seg in m["lines"] if len(seg) > 1])
                        inside = line.intersection(box(bbox.west, bbox.south, bbox.east, bbox.north))
                        if not inside.is_empty:
                            parts = list(inside.geoms) if hasattr(inside, "geoms") else [inside]
                            part = max(parts, key=lambda g: g.length)
                            tfeatures.append({
                                "type": "Feature",
                                "properties": {
                                    "kind": "line-auto",
                                    "label": self._line_label(m),
                                    "color": m.get("color", "#666666"),
                                },
                                "geometry": part.__geo_interface__,
                            })
                    # segment 模式：短线段标签
                    if m.get("lines") and self.transit_label_mode == "segment":
                        line = unary_union([LineString(seg) for seg in m["lines"] if len(seg) > 1])
                        inside = line.intersection(box(bbox.west, bbox.south, bbox.east, bbox.north))
                        if not inside.is_empty:
                            parts = list(inside.geoms) if hasattr(inside, "geoms") else [inside]
                            part = max(parts, key=lambda g: g.length)
                            name = m.get("label", m.get("name", ""))
                            fractions = (0.33, 0.67) if name != "16号线" and part.length > 0.004 else (0.5,)
                            for frac in fractions:
                                d = part.length * frac
                                half = 0.0006  # 约 100m 的经纬度半长
                                p1 = part.interpolate(max(0, d - half), normalized=False)
                                p2 = part.interpolate(min(part.length, d + half), normalized=False)
                                if p1.distance(p2) <= 1e-7:
                                    continue
                                tfeatures.append({
                                    "type": "Feature",
                                    "properties": {
                                        "kind": "line-label",
                                        "label": name,
                                        "color": m.get("color", "#666666"),
                                    },
                                    "geometry": {"type": "LineString", "coordinates": [[p1.x, p1.y], [p2.x, p2.y]]},
                                })
                if self.transit_stations:
                    metro_by_id = {m.get("id"): m for m in tdata.get("metro", [])}
                    for st in tdata.get("stations", []):
                        if not st.get("show", True):
                            continue
                        if self.transit_lines is not None:
                            if not any(line in self.transit_lines for line in st.get("lines", [])):
                                continue
                        lines = st.get("lines", [])
                        lon, lat = st.get("lonlat", [0, 0])
                        eps = 0.0012
                        arrow = ""
                        if lat > bbox.north:
                            lat, arrow = bbox.north - eps, "↑"
                        elif lat < bbox.south:
                            lat, arrow = bbox.south + eps, "↓"
                        if lon < bbox.west:
                            lon, arrow = bbox.west + eps, "←"
                        elif lon > bbox.east:
                            lon, arrow = bbox.east - eps, "→"
                        if arrow:
                            tfeatures.append({
                                "type": "Feature",
                                "properties": {
                                    "kind": "station-edge", "name": (st.get("name_en") or st.get("name", "")) if self.label_lang == "en" else st.get("name", ""),
                                    "arrow": arrow,
                                },
                                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                            })
                            continue
                        tfeatures.append({
                            "type": "Feature",
                            "properties": {
                                "kind": "station", "name": (st.get("name_en") or st.get("name", "")) if self.label_lang == "en" else st.get("name", ""),
                                "lines": ",".join(lines),
                                "color": colors.get((lines or [""])[0], "#666666"),
                                "interchange": bool(st.get("interchange", False)),
                                "station_icon": "station-" + "-".join(
                                    sorted((x.replace("M", "") for x in lines), key=int)
                                ) if lines else "poi-metro",
                            },
                            "geometry": {"type": "Point", "coordinates": st.get("lonlat", [])},
                        })
                        for i, lid in enumerate(lines):
                            m = metro_by_id.get(lid, {})
                            tfeatures.append({
                                "type": "Feature",
                                "properties": {
                                    "kind": "station-badge",
                                    "line_id": lid,
                                    "icon": f"line-{lid.lower()}",
                                    "color": m.get("color", "#666666"),
                                    "offset": [(-15 * (len(lines) - 1) / 2) + 15 * i, 30],
                                },
                                "geometry": {"type": "Point", "coordinates": st.get("lonlat", [])},
                            })
                (work / "transit.geojson").write_text(
                    json.dumps({"type": "FeatureCollection", "features": tfeatures}, ensure_ascii=False)
                )
                transit_geojson = "/data/transit.geojson"
                if self.labels_override is not None and self.labels_override.transit:
                    by_name = {}
                    for feat in tfeatures:
                        if feat["properties"].get("kind") not in ("line-auto", "line-label"):
                            continue
                        name = str(feat["properties"].get("label", ""))
                        by_name.setdefault(name, []).append(feat)
                    for spec in self.labels_override.transit:
                        name = str(spec.get("name", ""))
                        if name:
                            hidden_transit_names.append(name)
                        if name not in by_name or not spec.get("show", True):
                            continue
                        text = str(spec.get("text") or name)
                        spacing = float(spec.get("spacing", 400))
                        size = float(spec.get("size", 10))
                        manual_transit_layers.append({"name": name, "spacing": spacing, "size": size})
                        for feat in by_name[name]:
                            manual_transit.append({
                                "type": "Feature",
                                "properties": {"text": text, "road": name},
                                "geometry": feat["geometry"],
                            })
                    if manual_transit:
                        (work / "manual_transit.geojson").write_text(
                            json.dumps({"type": "FeatureCollection", "features": manual_transit}, ensure_ascii=False)
                        )
            scale = px[0] / base
            colors = self.theme.colors if self.theme is not None else None

            def render_tile(tile_bbox: BBox, tw: int, th: int, path: Path) -> None:
                args = {
                    "bbox": tile_bbox.as_list(),
                    "width": tw,
                    "height": th,
                    "cssWidth": round(tw / scale),
                    "cssHeight": round(th / scale),
                    "scale": scale,
                    "dataDir": str(work),
                    "out": str(path),
                    "poi_layers": poi_layers,
                    "iconDir": str(self.icon_dir or self.icon_fallback),
                    "fallbackIconDir": str(self.icon_fallback),
                }
                if manual_roads:
                    args["manual_roads_geojson"] = "/data/manual_roads.geojson"
                    args["manual_roads_layers"] = manual_road_layers
                if hidden_road_names:
                    args["road_labels_hidden"] = hidden_road_names
                if manual_transit:
                    args["manual_transit_geojson"] = "/data/manual_transit.geojson"
                    args["manual_transit_layers"] = manual_transit_layers
                if hidden_transit_names:
                    args["transit_labels_hidden"] = hidden_transit_names
                if transit_geojson:
                    args["transit_geojson"] = transit_geojson
                    args["transit_stations"] = self.transit_stations
                    args["visual_scale"] = self.visual_scale
                    args["transit_style"] = self.transit_style
                    args["transit_label_mode"] = self.transit_label_mode
                    args["transit_label_spacing"] = self.transit_label_spacing
                    args["transit_label_allow_overlap"] = self.transit_label_allow_overlap
                    args["transit_label_size"] = self.transit_label_size
                    args["transit_label_font"] = self.transit_label_font
                    args["transit_label_halo_width"] = self.transit_label_halo_width
                    args["transit_label_padding"] = self.transit_label_padding
                    args["transit_label_keep_upright"] = self.transit_label_keep_upright
                    args["transit_label_placement"] = self.transit_label_placement
                    args["transit_label_color"] = self.transit_label_color
                    args["transit_label_halo_color"] = self.transit_label_halo_color
                    args["poi_icon_scale"] = self.poi_icon_scale
                    args["poi_label_scale"] = self.poi_label_scale
                    args["road_label_max_per_name"] = self.road_label_max_per_name
                    line_icons = [f"line-{m.get('id','').lower()}" for m in tdata.get("metro", [])]
                    line_icons.append("line-label-pill")
                    line_icons += [
                        "station-" + "-".join(sorted((x.replace("M", "") for x in st.get("lines", [])), key=int))
                        for st in tdata.get("stations", []) if st.get("lines")
                    ]
                    args["line_icons"] = sorted(set(line_icons))
                if colors is not None:
                    args["colors"] = colors
                proc = subprocess.run(
                    ["node", str(TOOL), json.dumps(args)],
                    capture_output=True, text=True,
                )
                if proc.returncode != 0:
                    raise RuntimeError(
                        "MapLibre 渲染失败：\n" + (proc.stderr or proc.stdout or "")[-3000:]
                    )

            if px[0] > MAX_TILE_PX or px[1] > MAX_TILE_PX:
                cols = math.ceil(px[0] / MAX_TILE_PX)
                rows = math.ceil(px[1] / MAX_TILE_PX)
                tile_w = math.ceil(px[0] / cols)
                tile_h = math.ceil(px[1] / rows)
                paper = self.theme.palette["paper"] if self.theme is not None else "#F7F3EA"
                canvas = Image.new("RGB", px, paper)
                for row in range(rows):
                    for col in range(cols):
                        left = col * tile_w - TILE_OVERLAP
                        top = row * tile_h - TILE_OVERLAP
                        tw = min(tile_w, px[0] - col * tile_w) + 2 * TILE_OVERLAP
                        th = min(tile_h, px[1] - row * tile_h) + 2 * TILE_OVERLAP
                        tb = _sub_bbox(bbox, px[0], px[1], left, top, tw, th)
                        path = work / f"tile_{row}_{col}.png"
                        render_tile(tb, tw, th, path)
                        with Image.open(path) as im:
                            im = im.convert("RGB")
                            if im.size != (tw, th):
                                im = im.resize((tw, th), Image.LANCZOS)
                            crop = im.crop((TILE_OVERLAP, TILE_OVERLAP, TILE_OVERLAP + min(tile_w, px[0] - col * tile_w), TILE_OVERLAP + min(tile_h, px[1] - row * tile_h)))
                        canvas.paste(crop, (col * tile_w, row * tile_h))
                        path.unlink(missing_ok=True)
                canvas.save(out)
            else:
                render_tile(bbox, px[0], px[1], out)

        return Basemap(
            path=out,
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution="© OpenStreetMap contributors · SinoGDB",
            provider=self.name,
        )
