"""主题化 POI 图标：解析主题 icon preset、目录与图例路径。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ICON_ROOT = ROOT / "assets" / "amap-icons"
THEME_ROOT = ICON_ROOT / "themes"
GLOBAL_BADGES = ICON_ROOT / "badges"
STYLES = ("badge", "ring")


def resolve_style(theme: Any, override: str | None = None) -> str:
    if override in (None, "", "auto"):
        style = str((theme.icons.get("style") if theme is not None else "badge") or "badge")
    else:
        style = str(override)
    if style not in STYLES:
        raise ValueError(f"图标风格只能是 badge / ring：{style}")
    return style


def icon_dir(theme: Any, style: str | None = None) -> Path | None:
    if theme is None:
        return None
    resolved = resolve_style(theme, style)
    path = THEME_ROOT / str(theme.id) / resolved / "badges"
    return path if path.is_dir() else None


def resolved_color(value: Any, palette: dict[str, str] | None) -> str | None:
    if value is None:
        return None
    text = str(value)
    if text.startswith("#") and len(text) == 7:
        return text.upper()
    if palette and text in palette:
        return str(palette[text]).upper()
    raise ValueError(f"图标颜色既不是主题角色也不是 #RRGGBB：{value}")


def legend_icon_path(path: str, theme: Any, style: str | None = None) -> str:
    """把 legend.yaml 里的全局 badges 路径换成本主题的图标路径。"""
    if not path.startswith("assets/amap-icons/badges/"):
        return path
    directory = icon_dir(theme, style)
    if directory is None:
        return path
    name = Path(path).name
    target = directory / name
    if not target.exists():
        return path
    return str(target.relative_to(ROOT).as_posix())


def rewrite_legend_for_config(doc: dict, cfg: dict | None) -> dict:
    """按 IR config.icon_theme 改写图例路径；编辑器预览也走这里。"""
    from types import SimpleNamespace

    meta = (cfg or {}).get("icon_theme") or {}
    theme_id = meta.get("id")
    if not theme_id:
        return doc
    ref = SimpleNamespace(id=str(theme_id), icons={})
    return rewrite_legend_icons(doc, ref, meta.get("style"))


def rewrite_legend_icons(doc: dict, theme: Any, style: str | None = None) -> dict:
    """原地/浅拷贝改写 legend categories 的 icon 路径，返回同一结构。"""
    import copy

    out = copy.deepcopy(doc or {})
    categories = out.get("categories") or {}
    for item in categories.get("items") or []:
        icon = item.get("icon")
        if isinstance(icon, str):
            item["icon"] = legend_icon_path(icon, theme, style)
    return out
