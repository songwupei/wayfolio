"""从 assets/amap-icons/manifest.yaml 生成 POI 徽章；支持主题化 badge/ring。

用法：
    python tools/build_amap_icons.py                    # 旧版全局白底徽章
    python tools/build_amap_icons.py --all-themes       # 3 个主题 × badge/ring
    python tools/build_amap_icons.py --theme midnight_blue --style ring

依赖：rsvg-convert（librsvg）。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "amap-icons"
THEMES = ROOT / "themes" / "vector"


def _svg_inner(source: Path) -> tuple[str, float, float]:
    raw = source.read_text(encoding="utf-8")
    inner = re.search(r"<svg[^>]*>(.*)</svg>", raw, re.S).group(1)
    inner = re.sub(r'fill="[^"]*"', "", inner)
    vb = re.search(r'viewBox="([^"]+)"', raw)
    vals = [float(v) for v in re.split(r"[\s,]+", vb.group(1).strip())] if vb else [0, 0, 512, 512]
    return inner, vals[2], vals[3]


def _color(value, palette: dict[str, str], default: str | None = None) -> str | None:
    if value is None:
        return default
    text = str(value)
    if text.startswith("#") and len(text) == 7:
        return text.upper()
    if text in palette:
        return str(palette[text]).upper()
    raise ValueError(f"未知图标颜色：{value}")


def _write_badge(
    key: str,
    item: dict,
    out: Path,
    *,
    style: str,
    fill: str | None,
    stroke: str,
    stroke_alpha: float,
    stroke_width: float,
    opacity: float,
    glyph_color: str,
    glyph_scale: float = 58.0,
) -> None:
    inner, vw, vh = _svg_inner(ASSETS / item["source"])
    scale = glyph_scale / max(vw, vh)
    tx = (128 - vw * scale) / 2
    ty = (128 - vh * scale) / 2
    if style == "ring":
        circle = (
            f'<circle cx="64" cy="64" r="55" fill="none" stroke="{stroke}" '
            f'stroke-opacity="{stroke_alpha}" stroke-width="{stroke_width}"/>'
        )
    else:
        circle = (
            f'<circle cx="64" cy="64" r="56" fill="{fill}" fill-opacity="{opacity}" '
            f'stroke="{stroke}" stroke-opacity="{stroke_alpha}" stroke-width="{stroke_width}"/>'
        )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
{circle}
<g transform="translate({tx:.3f},{ty:.3f}) scale({scale:.6f})" fill="{glyph_color}">{inner}</g>
</svg>'''
    tmp = out.parent / f".{key}.svg"
    tmp.write_text(svg, encoding="utf-8")
    subprocess.run(
        ["rsvg-convert", "-w", "128", "-h", "128", "-o", str(out), str(tmp)],
        check=True,
    )
    tmp.unlink(missing_ok=True)


def _near(rgb: tuple[int, int, int], target: tuple[int, int, int], tol: int = 14) -> bool:
    return all(abs(a - b) <= tol for a, b in zip(rgb, target))


def _recolor_station(
    src: Path,
    out: Path,
    *,
    fill: str | None,
    stroke: str,
    glyph: str | None,
    style: str,
) -> None:
    """站徽/线路标签的白色底、浅灰边、深蓝列车 glyph 换成主题色。"""
    image = Image.open(src).convert("RGBA")
    pixels = image.load()
    fill_rgb = tuple(int(fill[i:i + 2], 16) for i in (1, 3, 5)) if fill else None
    stroke_rgb = tuple(int(stroke[i:i + 2], 16) for i in (1, 3, 5))
    glyph_rgb = tuple(int(glyph[i:i + 2], 16) for i in (1, 3, 5)) if glyph else None
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = pixels[x, y]
            if a == 0:
                continue
            if r > 238 and g > 238 and b > 238:
                if style == "ring":
                    pixels[x, y] = (r, g, b, 0)
                elif fill_rgb:
                    pixels[x, y] = (*fill_rgb, a)
                continue
            if _near((r, g, b), (216, 210, 198)):
                pixels[x, y] = (*stroke_rgb, a)
                continue
            if glyph_rgb and _near((r, g, b), (47, 93, 138)):
                pixels[x, y] = (*glyph_rgb, a)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)


def build_global(manifest: dict) -> None:
    for key, item in (manifest.get("badges") or {}).items():
        out = ASSETS / item["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_badge(
            key,
            item,
            out,
            style="badge",
            fill="#FFFFFF",
            stroke="#D8D2C6",
            stroke_alpha=1.0,
            stroke_width=1.5,
            opacity=1.0,
            glyph_color=item["color"],
        )
        print(f"global {key:8s} -> {out.relative_to(ROOT)}")


def build_theme(theme_path: Path, manifest: dict, styles: list[str]) -> list[Path]:
    theme = json.loads(theme_path.read_text(encoding="utf-8"))
    palette = {str(k): str(v).upper() for k, v in (theme.get("palette") or {}).items()}
    icons = dict(theme.get("icons") or {})
    glyph_mode = icons.get("glyph", "category")
    glyph_default = icons.get("glyph_color", "ink")
    overrides = icons.get("category_overrides") or {}
    produced: list[Path] = []
    for style in styles:
        out_dir = ASSETS / "themes" / str(theme["id"]) / style / "badges"
        out_dir.mkdir(parents=True, exist_ok=True)
        for key, item in (manifest.get("badges") or {}).items():
            if glyph_mode == "mono":
                glyph = _color(overrides.get(key, glyph_default), palette)
            else:
                glyph = _color(overrides.get(key, item["color"]), palette)
            fill = None if style == "ring" else _color(icons.get("fill", "paper"), palette)
            stroke = _color(icons.get("stroke", "muted"), palette)
            stroke_width = float(icons.get("stroke_width", 1.5))
            if style == "ring":
                stroke_width = float(icons.get("ring_width", 2.8))
            _write_badge(
                key,
                item,
                out_dir / f"{key}.png",
                style=style,
                fill=fill,
                stroke=stroke,
                stroke_alpha=float(icons.get("stroke_alpha", 0.6)),
                stroke_width=stroke_width,
                opacity=float(icons.get("opacity", 0.95)),
                glyph_color=glyph,
            )
            produced.append(out_dir / f"{key}.png")
        station_glyph = _color(glyph_default, palette) if glyph_mode == "mono" else None
        for name in ("station-4-9-16", "station-16", "station-4", "station-9", "line-label-pill"):
            src = ASSETS / "badges" / f"{name}.png"
            if not src.exists():
                continue
            _recolor_station(
                src,
                out_dir / f"{name}.png",
                fill=fill,
                stroke=stroke,
                glyph=station_glyph,
                style=style,
            )
        print(f"{theme['id']:28s} {style:5s} -> {out_dir.relative_to(ROOT)}")
    return produced


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", action="append", help="主题 id 或 JSON 路径；可重复")
    ap.add_argument("--all-themes", action="store_true", help="themes/vector 下全部主题")
    ap.add_argument("--style", choices=("badge", "ring", "both"), default="both")
    args = ap.parse_args()

    manifest = yaml.safe_load((ASSETS / "manifest.yaml").read_text(encoding="utf-8"))
    if not args.theme and not args.all_themes:
        build_global(manifest)
        return

    themes: list[Path] = []
    if args.all_themes:
        themes.extend(sorted(THEMES.glob("*.json")))
    for value in args.theme or []:
        path = Path(value)
        if not path.exists():
            path = THEMES / f"{value.replace('-', '_')}.json"
        if not path.exists():
            raise SystemExit(f"找不到主题：{value}")
        themes.append(path)
    styles = ["badge", "ring"] if args.style == "both" else [args.style]
    for theme in dict.fromkeys(themes):
        build_theme(theme, manifest, styles)


if __name__ == "__main__":
    main()
