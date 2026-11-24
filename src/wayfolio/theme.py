"""vector 主题：从 themes/vector/*.json 读取调色板，供底图与 Typst 共用。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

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

    def apply_typst(self, bundle: dict) -> None:
        """把主题色写进 paper/style/layers 的 config 快照。"""
        style = bundle.setdefault("style", {})
        palette = style.setdefault("palette", {})
        palette.update(self.colors)
        # Typst 侧沿用的别名
        palette["road_trunk"] = self.palette["road_major"]
        palette["road_tertiary"] = self.palette["road_minor"]
        palette["road_residential"] = self.palette["road_minor"]


def _validate(data: dict, path: Path) -> Theme:
    missing = [k for k in ("id", "name", "palette") if k not in data]
    if missing:
        raise ValueError(f"{path.name} 缺少字段：{', '.join(missing)}")
    palette = {k: str(data["palette"].get(k, "")).upper() for k in PALETTE_KEYS}
    bad = [f"{k}={v}" for k, v in palette.items() if not v.startswith("#") or len(v) != 7]
    if bad:
        raise ValueError(f"{path.name} 颜色不合法：{', '.join(bad)}")
    return Theme(
        id=str(data["id"]),
        name=str(data["name"]),
        description=str(data.get("description", "")),
        print_safe=bool(data.get("print_safe", True)),
        palette=palette,
    )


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
