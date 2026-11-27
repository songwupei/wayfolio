"""vector 主题：从 themes/vector/*.json 读取调色板，供底图与 Typst 共用。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
THEMES_DIR = ROOT / "themes" / "vector"
PALETTE_KEYS = (
    "paper", "ink", "green", "accent", "muted",
    "water", "land", "forest", "grass", "building",
    "road_major", "road_minor", "road_path", "halo",
)


@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    description: str
    print_safe: bool
    palette: dict[str, str]
    icons: dict[str, Any]

    @property
    def colors(self) -> dict[str, str]:
        """给 MapLibre 的颜色。"""
        return {
            "paper": self.palette["paper"],
            "ink": self.palette["ink"],
            "green": self.palette["green"],
            "accent": self.palette["accent"],
            "muted": self.palette["muted"],
            "water": self.palette["water"],
            "land": self.palette["land"],
            "forest": self.palette["forest"],
            "grass": self.palette["grass"],
            "building": self.palette["building"],
            "road_major": self.palette["road_major"],
            "road_minor": self.palette["road_minor"],
            "road_path": self.palette["road_path"],
            "halo": self.palette["halo"],
        }

    def with_palette(self, overrides: dict[str, str]) -> "Theme":
        """返回替换部分颜色的新主题；未知键或非法颜色直接报错。"""
        palette = dict(self.palette)
        for key, value in overrides.items():
            if key not in PALETTE_KEYS:
                raise ValueError(f"未知主题色：{key}")
            value = str(value).upper()
            if not _COLOR.match(value):
                raise ValueError(f"颜色 {key}={value} 不是 #RRGGBB")
            palette[key] = value
        return Theme(
            id=self.id, name=self.name, description=self.description,
            print_safe=self.print_safe, palette=palette, icons=dict(self.icons),
        )

    def apply_typst(self, bundle: dict) -> None:
        """把主题色写进 paper/style/layers 的 config 快照。"""
        style = bundle.setdefault("style", {})
        palette = style.setdefault("palette", {})
        palette.update(self.colors)
        # Typst 侧沿用的别名
        palette["road_trunk"] = self.palette["road_major"]
        palette["road_tertiary"] = self.palette["road_minor"]
        palette["road_residential"] = self.palette["road_minor"]


_COLOR = re.compile(r"^#[0-9A-F]{6}$")


def load_theme_name(path: Path | str | None) -> str | None:
    """读取地点级 theme_override.yaml 里选中的主题名。"""
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    name = data.get("theme")
    return str(name) if name else None


def load_palette_override(path: Path | str | None) -> dict[str, str]:
    """读取地点级 theme_override.yaml，允许只写部分颜色。"""
    if not path:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if "palette" in data:
        palette = data.get("palette") or {}
    else:
        palette = {k: v for k, v in data.items() if k in PALETTE_KEYS}
    if not isinstance(palette, dict):
        raise ValueError(f"{p} 的 palette 不是映射")
    out = {}
    for key, value in palette.items():
        if key not in PALETTE_KEYS:
            raise ValueError(f"{p} 含未知主题色：{key}")
        value = str(value).upper()
        if not _COLOR.match(value):
            raise ValueError(f"{p} 颜色 {key}={value} 不是 #RRGGBB")
        out[key] = value
    return out


def _validate(data: dict, path: Path) -> Theme:
    missing = [k for k in ("id", "name", "palette") if k not in data]
    if missing:
        raise ValueError(f"{path.name} 缺少字段：{', '.join(missing)}")
    palette = {k: str(data["palette"].get(k, "")).upper() for k in PALETTE_KEYS}
    bad = [f"{k}={v}" for k, v in palette.items() if not v.startswith("#") or len(v) != 7]
    if bad:
        raise ValueError(f"{path.name} 颜色不合法：{', '.join(bad)}")
    icons = _validate_icons(data.get("icons") or {}, path)
    return Theme(
        id=str(data["id"]),
        name=str(data["name"]),
        description=str(data.get("description", "")),
        print_safe=bool(data.get("print_safe", True)),
        palette=palette,
        icons=icons,
    )


ICON_STYLES = ("badge", "ring")
ICON_GLYPHS = ("category", "mono")
DEFAULT_ICONS: dict[str, Any] = {
    "style": "badge",
    "fill": "paper",
    "stroke": "muted",
    "stroke_alpha": 0.6,
    "stroke_width": 1.5,
    "opacity": 0.95,
    "glyph": "category",
    "glyph_color": None,
    "category_overrides": {},
}


def _validate_icons(raw: dict, path: Path) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name} 的 icons 不是映射")
    icons = dict(DEFAULT_ICONS)
    icons.update(raw)
    if icons["style"] not in ICON_STYLES:
        raise ValueError(f"{path.name} icons.style 只能是 badge / ring")
    if icons["glyph"] not in ICON_GLYPHS:
        raise ValueError(f"{path.name} icons.glyph 只能是 category / mono")
    overrides = icons.get("category_overrides") or {}
    if not isinstance(overrides, dict):
        raise ValueError(f"{path.name} icons.category_overrides 不是映射")
    icons["category_overrides"] = dict(overrides)
    return icons


def available_themes() -> list[Theme]:
    themes = []
    for path in sorted(THEMES_DIR.glob("*.json")):
        themes.append(_validate(json.loads(path.read_text(encoding="utf-8")), path))
    return themes


def load_theme(name: str | Path) -> Theme:
    text = str(name)
    if text.endswith(".json"):
        path = Path(text)
    else:
        key = text.replace("-", "_")
        path = THEMES_DIR / f"{key}.json"
    if not path.exists():
        raise ValueError(f"未知主题：{name}（可选：{', '.join(t.id for t in available_themes())}）")
    return _validate(json.loads(path.read_text(encoding="utf-8")), path)
