"""硬盘矢量源缓存：把外部 GPKG 切成项目内 FlatGeobuf 区域包。

目标：
- 接一次外部硬盘，之后构建不再读 GPKG；
- 同一区域的 roads / landuse / water / building 被所有地点、纸型、主题共用；
- 区域包按 generation 原子切换，读端永远看到完整的一代；
- 源包只放 cache/，默认不进 Git。

目录：

    cache/sources/beijing-west/
      current -> gen-20261127-2010-ab12cd34/
      gen-20261127-2010-ab12cd34/
        manifest.json
        roads.fgb
        landuse.fgb
        water.fgb
        building.fgb
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGIONS = ROOT / "config" / "source_regions.yaml"
DEFAULT_CACHE = ROOT / "cache" / "sources"
SCHEMA = 1


class SourcePackError(RuntimeError):
    """源包缺失、损坏或构建失败。"""


@dataclass(frozen=True)
class Region:
    name: str
    bbox: tuple[float, float, float, float]
    note: str = ""

    @property
    def area(self) -> float:
        return (self.bbox[2] - self.bbox[0]) * (self.bbox[3] - self.bbox[1])

    def contains(self, bbox: tuple[float, float, float, float]) -> bool:
        w, s, e, n = bbox
        return self.bbox[0] <= w and self.bbox[1] <= s and self.bbox[2] >= e and self.bbox[3] >= n


@dataclass(frozen=True)
class BuildResult:
    region: str
    dir: Path
    manifest: dict[str, Any]
    reused: bool
    elapsed_s: float

    @property
    def size_bytes(self) -> int:
        return sum(int(item["pack"]["bytes"]) for item in self.manifest["datasets"].values())


def _as_path(value: Path | str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def load_regions(path: Path | str = DEFAULT_REGIONS) -> dict[str, Region]:
    """读取区域配置；文件不存在时返回空表，方便没有源包的环境回退。"""
    config = _as_path(path)
    if not config.exists():
        return {}
    raw = yaml.safe_load(config.read_text(encoding="utf-8")) or {}
    regions: dict[str, Region] = {}
    for name, item in (raw.get("regions") or {}).items():
        bbox = item.get("bbox")
        if not bbox or len(bbox) != 4:
            raise SourcePackError(f"区域 {name} 的 bbox 必须是 [west, south, east, north]")
        west, south, east, north = (float(x) for x in bbox)
        if west >= east or south >= north:
            raise SourcePackError(f"区域 {name} 的 bbox 顺序不正确：{bbox}")
        regions[str(name)] = Region(
            name=str(name),
            bbox=(west, south, east, north),
            note=str(item.get("note") or ""),
        )
    return regions


def resolve_region(bbox: list[float] | tuple[float, ...], regions: dict[str, Region]) -> Region | None:
    """返回完整包含 bbox 的最小区域；没有区域包含时返回 None。"""
    if len(bbox) != 4:
        raise SourcePackError(f"bbox 需要 4 个数：{bbox}")
    target = tuple(float(x) for x in bbox)
    hits = [region for region in regions.values() if region.contains(target)]  # type: ignore[arg-type]
    if not hits:
        return None
    return min(hits, key=lambda item: item.area)


def _gpkg_last_change(path: Path, layer: str) -> str | None:
    """读 GPKG 的图层更新时间；比文件 mtime 可靠，且不用读几何。"""
    try:
        uri = f"file:{quote(str(path.resolve()))}?immutable=1"
        con = sqlite3.connect(uri, uri=True)
        try:
            row = con.execute(
                "SELECT last_change FROM gpkg_contents WHERE table_name = ?", (layer,)
            ).fetchone()
        finally:
            con.close()
        return str(row[0]) if row and row[0] else None
    except Exception:
        # 非 GPKG 或驱动取不到元数据时，退回 size/mtime。
        return None


def source_info(path: Path | str, layer: str) -> dict[str, Any]:
    """源文件指纹：路径 + 大小 + mtime + 图层 last_change。"""
    p = Path(path)
    stat = p.stat()
    return {
        "path": str(p),
        "layer": str(layer),
        "size": int(stat.st_size),
        "mtime_ns": int(stat.st_mtime_ns),
        "last_change": _gpkg_last_change(p, str(layer)),
    }


def _same_source(old: dict[str, Any], new: dict[str, Any]) -> bool:
    for key in ("layer", "size", "mtime_ns"):
        if old.get(key) != new.get(key):
            return False
    old_change, new_change = old.get("last_change"), new.get("last_change")
    # mtime 已经兜底；只有两边都有 last_change 时才严格比较。
    if old_change and new_change and old_change != new_change:
        return False
    return True


def _clean_columns(gdf):
    """清掉 SinoGDB 字段里的零宽字符（例如 BldgClass\\u200b\\u200b）。"""
    geometry_name = gdf.geometry.name
    used = {geometry_name}
    names: list[str] = []
    for column in gdf.columns:
        if column == geometry_name:
            names.append(geometry_name)
            continue
        name = str(column)
        for char in ("\u200b", "\u200c", "\u200d", "\ufeff"):
            name = name.replace(char, "")
        name = name.strip() or "unnamed"
        base = name
        index = 2
        while name in used:
            name = f"{base}_{index}"
            index += 1
        used.add(name)
        names.append(name)
    if names != list(gdf.columns):
        gdf = gdf.copy()
        gdf.columns = names
    return gdf


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _manifest_tag(region: Region, datasets: dict[str, Any]) -> str:
    payload = {
        "region": region.name,
        "bbox": list(region.bbox),
        "datasets": {
            name: {
                "sha256": item["pack"]["sha256"],
                "features": item["pack"]["features"],
            }
            for name, item in datasets.items()
        },
    }
    return hashlib.sha1(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:10]


def source_tag_for_config(vector_cfg: dict[str, Any]) -> str:
    """没有源包时的回退 key：外部 GPKG 自身变化也能让底图缓存失效。"""
    parts: list[list[Any]] = []
    for name, dataset in (vector_cfg.get("datasets") or {}).items():
        try:
            info = source_info(dataset["path"], dataset.get("layer", ""))
            parts.append([name, info["size"], info["mtime_ns"], info["last_change"]])
        except OSError:
            parts.append([name, "missing"])
    return "gpkg-" + hashlib.sha1(
        json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:10]


@contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+") as handle:
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except ImportError:
            pass
        try:
            yield
        finally:
            try:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except ImportError:
                pass


class SourcePack:
    """指向某一代区域包的只读视图。"""

    def __init__(self, region: Region, directory: Path, manifest: dict[str, Any]) -> None:
        self.region = region
        self.dir = directory
        self.manifest = manifest

    @property
    def generation(self) -> str:
        return self.dir.name

    @property
    def tag(self) -> str:
        return str(self.manifest.get("tag") or _manifest_tag(self.region, self.manifest["datasets"]))

    @property
    def datasets(self) -> dict[str, Any]:
        return self.manifest.get("datasets") or {}

    @property
    def size_bytes(self) -> int:
        return sum(int(item["pack"]["bytes"]) for item in self.datasets.values())

    @classmethod
    def open(cls, region: Region, cache_dir: Path | str = DEFAULT_CACHE) -> "SourcePack | None":
        region_dir = (_as_path(cache_dir) / region.name).resolve()
        current = region_dir / "current"
        try:
            target = current.resolve(strict=True)
        except (OSError, RuntimeError):
            return None
        # 防止 current 指到区域目录之外。
        try:
            target.relative_to(region_dir)
        except ValueError:
            return None
        if not target.is_dir():
            return None
        manifest_path = target / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if manifest.get("schema") != SCHEMA or manifest.get("region") != region.name:
            return None
        datasets = manifest.get("datasets") or {}
        for entry in datasets.values():
            try:
                if not (target / str(entry["pack"]["file"])).exists():
                    return None
            except (KeyError, TypeError):
                return None
        return cls(region, target, manifest)

    @classmethod
    def find(
        cls,
        bbox: list[float] | tuple[float, ...],
        regions_path: Path | str = DEFAULT_REGIONS,
        cache_dir: Path | str = DEFAULT_CACHE,
    ) -> "SourcePack | None":
        region = resolve_region(bbox, load_regions(regions_path))
        if region is None:
            return None
        return cls.open(region, cache_dir)

    def read(self, dataset: str, bbox: list[float] | tuple[float, ...]):
        """读某个数据集；包内没有该数据集时返回 None，交给调用方回退。"""
        entry = self.datasets.get(dataset)
        if entry is None:
            return None
        path = self.dir / str(entry["pack"]["file"])
        if not path.exists():
            raise SourcePackError(f"源包文件缺失：{path}")
        import geopandas as gpd

        gdf = gpd.read_file(path, bbox=tuple(bbox))
        # FlatGeobuf 带空间索引，读出来是 Hilbert 顺序；用构建时记录的顺序还原，
        # 保证与直接读 GPKG 的要素顺序一致（MapLibre 的标注重叠与填色叠序都依赖顺序）。
        if "__wayfolio_order" in gdf.columns:
            gdf = (
                gdf.sort_values("__wayfolio_order", kind="stable")
                .drop(columns="__wayfolio_order")
                .reset_index(drop=True)
            )
        return gdf


def _check_current(
    pack: SourcePack, datasets: dict[str, Any]
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    stale: list[tuple[str, str]] = []
    unavailable: list[tuple[str, str]] = []
    for name, dataset in datasets.items():
        entry = pack.datasets.get(name)
        if entry is None:
            stale.append((name, "不在当前源包内"))
            continue
        try:
            now = source_info(dataset["path"], dataset.get("layer", ""))
        except OSError as exc:
            unavailable.append((name, f"源不可用：{exc}"))
            continue
        if not _same_source(entry.get("source") or {}, now):
            stale.append((name, "源已变化"))
    return stale, unavailable


def build_region(
    name: str,
    vector_cfg: dict[str, Any],
    regions_path: Path | str = DEFAULT_REGIONS,
    cache_dir: Path | str = DEFAULT_CACHE,
    refresh: bool = False,
    log: Callable[[str], None] | None = None,
) -> BuildResult:
    """构建（或复用）一个区域包。调用方需保证区域配置与 vector datasets 一致。"""
    say = log or (lambda _message: None)
    started = time.perf_counter()
    regions = load_regions(regions_path)
    if name not in regions:
        available = "、".join(sorted(regions)) or "（无）"
        raise SourcePackError(f"未知源区域 {name}；可用：{available}")
    region = regions[name]
    datasets = vector_cfg.get("datasets") or {}
    if not datasets:
        raise SourcePackError("vector.yaml 没有 datasets，无法构建源包")

    cache_root = _as_path(cache_dir)
    region_dir = cache_root / region.name
    lock_path = cache_root / ".locks" / f"{region.name}.lock"
    with _file_lock(lock_path):
        current = SourcePack.open(region, cache_root)
        if current is not None and not refresh:
            stale, unavailable = _check_current(current, datasets)
            if not stale:
                if unavailable:
                    say(f"{region.name}: 源不可用，沿用现有包 {current.generation}")
                else:
                    say(f"{region.name}: 已是最新 {current.generation}")
                return BuildResult(
                    region=region.name,
                    dir=current.dir,
                    manifest=current.manifest,
                    reused=True,
                    elapsed_s=time.perf_counter() - started,
                )
            say(f"{region.name}: 源已变化（{', '.join(item[0] for item in stale)}），重建")

        tmp = cache_root / ".tmp" / f"{region.name}-{os.getpid()}-{time.time_ns()}"
        tmp.mkdir(parents=True, exist_ok=False)
        try:
            entries: dict[str, Any] = {}
            for dataset_name, dataset in datasets.items():
                source_path = Path(dataset["path"])
                if not source_path.exists():
                    raise SourcePackError(
                        f"{region.name}/{dataset_name}: 源文件不存在：{source_path}"
                    )
                layer = str(dataset.get("layer", ""))
                say(f"{region.name}: 读取 {dataset_name}（{source_path.name}）")
                before = source_info(source_path, layer)
                import geopandas as gpd

                gdf = gpd.read_file(
                    source_path, layer=layer, bbox=tuple(region.bbox)
                )
                after = source_info(source_path, layer)
                if not _same_source(before, after):
                    raise SourcePackError(
                        f"{region.name}/{dataset_name}: 构建期间源文件发生变化，请重试"
                    )
                gdf = _clean_columns(gdf)
                gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
                # 记录 GPKG 返回顺序；读包时还原，避免 Hilbert 顺序改变标注/叠色。
                gdf = gdf.reset_index(drop=True)
                gdf["__wayfolio_order"] = range(len(gdf))
                if gdf.crs is None:
                    raise SourcePackError(f"{region.name}/{dataset_name}: 源图层没有 CRS")
                try:
                    epsg = gdf.crs.to_epsg()
                except Exception:
                    epsg = None
                if epsg != 4326:
                    raise SourcePackError(
                        f"{region.name}/{dataset_name}: 需要 EPSG:4326，实际 {gdf.crs}"
                    )
                pack_path = tmp / f"{dataset_name}.fgb"
                gdf.to_file(pack_path, driver="FlatGeobuf", index=False)
                entries[dataset_name] = {
                    "source": before,
                    "pack": {
                        "file": pack_path.name,
                        "features": int(len(gdf)),
                        "bytes": int(pack_path.stat().st_size),
                        "sha256": _file_sha256(pack_path),
                        "columns": [str(column) for column in gdf.columns],
                    },
                }
                say(
                    f"{region.name}: {dataset_name} {len(gdf)} 个要素，"
                    f"{pack_path.stat().st_size / 1024 / 1024:.2f} MB"
                )

            tag = _manifest_tag(region, entries)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            generation = f"gen-{stamp}-{tag[:8]}"
            manifest = {
                "schema": SCHEMA,
                "region": region.name,
                "bbox": list(region.bbox),
                "generation": generation,
                "tag": tag,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "order_column": "__wayfolio_order",
                "datasets": entries,
            }
            (tmp / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            region_dir.mkdir(parents=True, exist_ok=True)
            target = region_dir / generation
            suffix = 2
            while target.exists():
                generation = f"gen-{stamp}-{tag[:8]}-{suffix}"
                manifest["generation"] = generation
                target = region_dir / generation
                suffix += 1
            (tmp / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            os.replace(tmp, target)
            tmp = None  # type: ignore[assignment]
            _switch_current(region_dir, generation)
            prune_generations(region_dir, keep=2)
            say(f"{region.name}: 构建完成 {generation}")
            return BuildResult(
                region=region.name,
                dir=target,
                manifest=manifest,
                reused=False,
                elapsed_s=time.perf_counter() - started,
            )
        finally:
            if tmp is not None:
                shutil.rmtree(tmp, ignore_errors=True)


def _switch_current(region_dir: Path, generation: str) -> None:
    current = region_dir / "current"
    tmp_link = region_dir / f".current-{os.getpid()}-{time.time_ns()}"
    try:
        os.symlink(generation, tmp_link, target_is_directory=True)
        if current.exists() and not current.is_symlink():
            backup = region_dir / f".current-old-{time.time_ns()}"
            current.rename(backup)
        os.replace(tmp_link, current)
    finally:
        if tmp_link.exists() or tmp_link.is_symlink():
            tmp_link.unlink(missing_ok=True)


def prune_generations(region_dir: Path, keep: int = 2) -> list[Path]:
    """保留最近 keep 代；current 永远不删。返回被删除的目录。"""
    keep = max(1, keep)
    generations = sorted(
        (
            item
            for item in region_dir.iterdir()
            if item.is_dir() and item.name.startswith("gen-")
        ),
        key=lambda item: (item.stat().st_mtime_ns, item.name),
        reverse=True,
    )
    current = (region_dir / "current").resolve()
    removed: list[Path] = []
    for item in generations[keep:]:
        if item.resolve() == current:
            continue
        shutil.rmtree(item, ignore_errors=True)
        removed.append(item)
    return removed


def check_region(
    name: str,
    vector_cfg: dict[str, Any],
    regions_path: Path | str = DEFAULT_REGIONS,
    cache_dir: Path | str = DEFAULT_CACHE,
) -> dict[str, Any]:
    regions = load_regions(regions_path)
    if name not in regions:
        raise SourcePackError(f"未知源区域 {name}")
    region = regions[name]
    pack = SourcePack.open(region, cache_dir)
    if pack is None:
        return {"region": name, "status": "missing", "generation": None, "stale": [], "unavailable": []}
    stale, unavailable = _check_current(pack, vector_cfg.get("datasets") or {})
    if stale:
        status = "stale"
    elif unavailable:
        status = "unavailable"
    else:
        status = "ok"
    return {
        "region": name,
        "status": status,
        "generation": pack.generation,
        "stale": stale,
        "unavailable": unavailable,
        "pack": pack,
    }


def status_all(
    vector_cfg: dict[str, Any],
    regions_path: Path | str = DEFAULT_REGIONS,
    cache_dir: Path | str = DEFAULT_CACHE,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, region in sorted(load_regions(regions_path).items()):
        pack = SourcePack.open(region, cache_dir)
        if pack is None:
            rows.append(
                {
                    "region": name,
                    "bbox": region.bbox,
                    "generation": None,
                    "datasets": 0,
                    "bytes": 0,
                    "status": "missing",
                    "stale": [],
                    "unavailable": [],
                }
            )
            continue
        stale, unavailable = _check_current(pack, vector_cfg.get("datasets") or {})
        rows.append(
            {
                "region": name,
                "bbox": region.bbox,
                "generation": pack.generation,
                "datasets": len(pack.datasets),
                "bytes": pack.size_bytes,
                "status": "stale" if stale else ("unavailable" if unavailable else "ok"),
                "stale": stale,
                "unavailable": unavailable,
            }
        )
    return rows
