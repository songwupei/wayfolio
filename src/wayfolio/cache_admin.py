"""渲染缓存管理：给 cache/vector 的每个底图目录写 manifest，并做安全 prune。

只处理 `cache/vector/<key>/basemap.png` 这类渲染目录；`cache/sources` 不在扫描范围。
默认 dry-run，真正删除要显式 `--yes`。
"""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RENDER_CACHE = ROOT / "cache" / "vector"
MANIFEST = "manifest.json"
KIND = "vector-basemap"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_time(value: Any, fallback: float) -> float:
    if not value:
        return fallback
    try:
        text = str(value).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()
    except ValueError:
        return fallback


def write_render_manifest(
    work: Path,
    *,
    key: str,
    bbox: list[float] | tuple[float, ...],
    px: list[int] | tuple[int, ...],
    dpi: float,
    theme: str | None = None,
    source: dict[str, Any] | None = None,
    provider: str = "vector",
) -> Path:
    """写/刷新渲染目录 manifest；保留首次 created_at，更新 last_used。"""
    work = Path(work)
    path = work / MANIFEST
    old: dict[str, Any] = {}
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
    manifest = {
        "kind": KIND,
        "key": key,
        "provider": provider,
        "bbox": [float(x) for x in bbox],
        "px": [int(x) for x in px],
        "dpi": float(dpi),
        "theme": theme,
        "source": source or {},
        "created_at": old.get("created_at") or _now_iso(),
        "last_used": _now_iso(),
    }
    tmp = path.with_name(f"{MANIFEST}.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


@dataclass(frozen=True)
class RenderEntry:
    dir: Path
    key: str
    size: int
    last_used: float
    bbox: tuple[float, ...] | None
    px: tuple[int, ...] | None
    theme: str | None
    has_manifest: bool

    @property
    def group(self) -> tuple[Any, ...]:
        if self.bbox is not None and self.px is not None:
            return (self.bbox, self.px)
        # 老目录没有 manifest，无法判断同组；各自成组，避免按 bbox 误删。
        return ("key", self.key)

    @property
    def last_used_iso(self) -> str:
        return datetime.fromtimestamp(self.last_used, tz=timezone.utc).isoformat()


@dataclass
class PrunePlan:
    entries: list[RenderEntry]
    delete: list[RenderEntry]
    keep: list[RenderEntry]
    protected: list[RenderEntry]
    total_bytes: int
    freed_bytes: int
    keep_per_group: int
    max_bytes: int | None

    @property
    def after_bytes(self) -> int:
        return self.total_bytes - self.freed_bytes


@dataclass
class PruneResult:
    deleted: list[RenderEntry] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)
    freed_bytes: int = 0


def _dir_size(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return total


def scan_render_cache(cache_dir: Path | str = DEFAULT_RENDER_CACHE) -> list[RenderEntry]:
    """扫描直接子目录；只认有 basemap.png 的渲染目录。"""
    root = Path(cache_dir)
    entries: list[RenderEntry] = []
    if not root.is_dir():
        return entries
    for directory in sorted(root.iterdir()):
        if not directory.is_dir():
            continue
        png = directory / "basemap.png"
        if not png.exists():
            continue
        fallback = png.stat().st_mtime
        manifest: dict[str, Any] = {}
        has_manifest = False
        try:
            manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
            has_manifest = True
        except (OSError, ValueError):
            manifest = {}
        bbox = manifest.get("bbox")
        px = manifest.get("px")
        entries.append(
            RenderEntry(
                dir=directory,
                key=str(manifest.get("key") or directory.name),
                size=_dir_size(directory),
                last_used=_parse_time(manifest.get("last_used"), fallback),
                bbox=tuple(float(x) for x in bbox) if isinstance(bbox, list) and len(bbox) == 4 else None,
                px=tuple(int(x) for x in px) if isinstance(px, list) and len(px) == 2 else None,
                theme=manifest.get("theme"),
                has_manifest=has_manifest,
            )
        )
    return entries


def plan_prune(
    entries: list[RenderEntry],
    *,
    keep_per_group: int = 3,
    max_bytes: int | None = None,
    protect_minutes: int = 10,
    now: float | None = None,
) -> PrunePlan:
    """每组保留最近 N 份；如果总大小仍超上限，再从旧到新删非保护项。"""
    now = time.time() if now is None else now
    keep_per_group = max(1, int(keep_per_group))
    protect_seconds = max(0, int(protect_minutes)) * 60
    ordered = sorted(entries, key=lambda item: item.last_used, reverse=True)
    protected = [item for item in ordered if now - item.last_used < protect_seconds]
    protected_dirs = {item.dir for item in protected}

    candidates: list[RenderEntry] = []
    counts: dict[tuple[Any, ...], int] = {}
    for item in ordered:
        if item.dir in protected_dirs:
            continue
        group = item.group
        used = counts.get(group, 0)
        if used < keep_per_group:
            counts[group] = used + 1
        else:
            candidates.append(item)

    total = sum(item.size for item in entries)
    selected: set[Path] = set()
    to_delete: list[RenderEntry] = []
    freed = 0
    for item in candidates:
        selected.add(item.dir)
        to_delete.append(item)
        freed += item.size

    if max_bytes is not None and total - freed > max_bytes:
        # keep_per_group 是目标，不是硬下限；总量超限时继续从旧到新删非保护项。
        for item in sorted(entries, key=lambda entry: entry.last_used):
            if total - freed <= max_bytes:
                break
            if item.dir in protected_dirs or item.dir in selected:
                continue
            selected.add(item.dir)
            to_delete.append(item)
            freed += item.size

    return PrunePlan(
        entries=entries,
        delete=to_delete,
        keep=[item for item in ordered if item.dir not in selected],
        protected=protected,
        total_bytes=total,
        freed_bytes=freed,
        keep_per_group=keep_per_group,
        max_bytes=max_bytes,
    )


def prune_render_cache(
    plan: PrunePlan,
    cache_dir: Path | str = DEFAULT_RENDER_CACHE,
    *,
    dry_run: bool = True,
    log: Callable[[str], None] | None = None,
) -> PruneResult:
    """执行删除；只允许删 cache_dir 的直接子目录。"""
    say = log or (lambda _message: None)
    root = Path(cache_dir).resolve()
    result = PruneResult()
    for item in plan.delete:
        target = item.dir.resolve()
        if target.parent != root or target.name != item.dir.name:
            result.errors.append((item.dir, "不在渲染缓存根目录下，跳过"))
            continue
        if not (target / "basemap.png").exists():
            result.errors.append((item.dir, "basemap.png 已不存在，跳过"))
            continue
        if dry_run:
            say(f"[dry-run] {item.dir.name}  {item.size / 1024 / 1024:.2f} MB  {item.last_used_iso}")
            result.deleted.append(item)
            result.freed_bytes += item.size
            continue
        try:
            shutil.rmtree(target)
        except OSError as exc:
            result.errors.append((item.dir, str(exc)))
            continue
        say(f"删除 {item.dir.name}  {item.size / 1024 / 1024:.2f} MB")
        result.deleted.append(item)
        result.freed_bytes += item.size
    return result
