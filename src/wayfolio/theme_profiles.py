"""主题 profile：palette + display 快照 + 图例隐藏掩码。

v3 文件结构::

    version: 3
    active: midnight_blue
    profiles:
      midnight_blue:
        palette: {water: "#2F6F8F"}
        display:
          a3: {grid: false}
          a0: {}
        legend_hidden: ["category:food"]

旧版 ``{version: 1, theme, palette}`` 会在读取时迁移成内存 v3；
真正写回发生在编辑器保存/切主题时。
"""

from __future__ import annotations

import copy
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .theme import PALETTE_KEYS

_COLOR = re.compile(r"^#[0-9A-F]{6}$")


ICON_STYLES = ("auto", "badge", "ring")


def _icon_style(value: Any) -> str:
    style = str(value or "auto")
    if style not in ICON_STYLES:
        raise ValueError(f"图标风格只能是 auto / badge / ring：{style}")
    return style


@dataclass
class ThemeProfile:
    palette: dict[str, str] = field(default_factory=dict)
    display: dict[str, dict[str, Any]] = field(default_factory=dict)
    legend_hidden: list[str] = field(default_factory=list)
    icon_style: str = "auto"

    def as_dict(self) -> dict:
        return {
            "palette": dict(self.palette),
            "display": copy.deepcopy(self.display),
            "legend_hidden": list(self.legend_hidden),
            "icon_style": self.icon_style,
        }


@dataclass
class ThemeProfiles:
    version: int = 3
    active: str | None = None
    profiles: dict[str, ThemeProfile] = field(default_factory=dict)

    def profile(self, name: str | None = None, *, create: bool = False) -> ThemeProfile | None:
        key = name or self.active
        if not key:
            return None
        if key not in self.profiles and create:
            self.profiles[key] = ThemeProfile()
        return self.profiles.get(key)

    def as_dict(self) -> dict:
        return {
            "version": 3,
            "active": self.active,
            "profiles": {name: p.as_dict() for name, p in self.profiles.items()},
        }


def _palette(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in raw.items():
        if key not in PALETTE_KEYS:
            raise ValueError(f"未知主题色：{key}")
        value = str(value).upper()
        if not _COLOR.match(value):
            raise ValueError(f"颜色 {key}={value} 不是 #RRGGBB")
        out[key] = value
    return out


def _display(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for paper, section in raw.items():
        if isinstance(section, dict):
            out[str(paper).lower()] = copy.deepcopy(section)
    return out


def load_theme_profiles(path: Path | str | None, *, default_theme: str | None = None) -> ThemeProfiles:
    if not path:
        return ThemeProfiles(active=default_theme)
    p = Path(path)
    if not p.exists():
        return ThemeProfiles(active=default_theme)
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{p} 顶层不是映射")

    if "profiles" in data:
        result = ThemeProfiles(version=3)
        result.active = str(data.get("active") or data.get("theme") or default_theme or "") or None
        raw_profiles = data.get("profiles") or {}
        if not isinstance(raw_profiles, dict):
            raise ValueError(f"{p} 的 profiles 不是映射")
        for name, raw in raw_profiles.items():
            raw = raw if isinstance(raw, dict) else {}
            result.profiles[str(name)] = ThemeProfile(
                palette=_palette(raw.get("palette") or {}),
                display=_display(raw.get("display") or {}),
                legend_hidden=[str(x) for x in (raw.get("legend_hidden") or [])],
                icon_style=_icon_style(raw.get("icon_style")),
            )
        return result

    # v1 / legacy
    active = str(data.get("theme") or default_theme or "") or None
    palette = _palette(data.get("palette") or {
        k: v for k, v in data.items() if k in PALETTE_KEYS
    })
    profiles: dict[str, ThemeProfile] = {}
    if active:
        profiles[active] = ThemeProfile(palette=palette)
    return ThemeProfiles(version=1, active=active, profiles=profiles)


def write_theme_profiles(path: Path | str, profiles: ThemeProfiles) -> None:
    """原子写入 v3；尽量保留已有 YAML 的注释。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = profiles.as_dict()
    text = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def theme_profiles_from_doc(data: dict | None, *, default_theme: str | None = None) -> ThemeProfiles:
    """把编辑器 theme 文档（v3 或旧 v1）转成 ThemeProfiles。"""
    data = data or {}
    if "profiles" in data:
        result = ThemeProfiles(version=3)
        result.active = str(data.get("active") or data.get("theme") or default_theme or "") or None
        for name, raw in (data.get("profiles") or {}).items():
            raw = raw if isinstance(raw, dict) else {}
            result.profiles[str(name)] = ThemeProfile(
                palette=_palette(raw.get("palette") or {}),
                display=_display(raw.get("display") or {}),
                legend_hidden=[str(x) for x in (raw.get("legend_hidden") or [])],
                icon_style=_icon_style(raw.get("icon_style")),
            )
        return result
    active = str(data.get("theme") or data.get("active") or default_theme or "") or None
    palette = _palette(data.get("palette") or {})
    return ThemeProfiles(
        version=1,
        active=active,
        profiles={active: ThemeProfile(palette=palette)} if active else {},
    )
