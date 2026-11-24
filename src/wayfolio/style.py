"""视觉风格：配色、字体、底图处理与渐变参数。

设计参考 cityposter 的主题系统：一个主题只给 handful 颜色（纸、墨、水、绿地、
强调色），底图降饱和后统一到纸色，文字与线条用少量强调色。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config" / "style_default.yaml"


@dataclass(frozen=True, slots=True)
class Style:
    name: str
    paper: str
    ink: str
    green: str
    accent: str
    muted: str
    water: str
    serif: str
    sans: str
    display: str
    saturation: float
    contrast: float
    brightness: float
    tint: str
    tint_alpha: float
    fade_top_mm: float
    fade_bottom_mm: float
    cover_top_mm: float
    cover_bottom_mm: float

    @property
    def tokens(self) -> dict:
        return {
            "name": self.name,
            "paper": self.paper,
            "ink": self.ink,
            "green": self.green,
            "accent": self.accent,
            "muted": self.muted,
            "water": self.water,
            "serif": self.serif,
            "sans": self.sans,
            "display": self.display,
            "fade_top_mm": self.fade_top_mm,
            "fade_bottom_mm": self.fade_bottom_mm,
            "cover_top_mm": self.cover_top_mm,
            "cover_bottom_mm": self.cover_bottom_mm,
        }


def load_style(path: Path | str = DEFAULT_PATH) -> Style:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    fonts = data.get("fonts", {})
    treatment = data.get("map", {})
    gradient = data.get("gradient", {})
    return Style(
        name=data.get("name", "纸墨"),
        paper=data["paper"],
        ink=data["ink"],
        green=data["green"],
        accent=data["accent"],
        muted=data.get("muted", "#6E7A6B"),
        water=data.get("water", "#CFE0DC"),
        serif=fonts.get("serif", "Noto Serif CJK SC"),
        sans=fonts.get("sans", "Noto Sans CJK SC"),
        display=fonts.get("display", fonts.get("serif", "Noto Serif CJK SC")),
        saturation=float(treatment.get("saturation", 0.6)),
        contrast=float(treatment.get("contrast", 1.0)),
        brightness=float(treatment.get("brightness", 1.0)),
        tint=treatment.get("tint", data["paper"]),
        tint_alpha=float(treatment.get("tint_alpha", 0.08)),
        fade_top_mm=float(gradient.get("top_mm", 24)),
        fade_bottom_mm=float(gradient.get("bottom_mm", 30)),
        cover_top_mm=float(gradient.get("cover_top_mm", 46)),
        cover_bottom_mm=float(gradient.get("cover_bottom_mm", 96)),
    )


def apply_map_treatment(img: Image.Image, style: Style) -> Image.Image:
    """轻度降饱和 + 对比 + 纸色叠印，让第三方底图与版面同一气质。"""
    work = img.convert("RGB")
    if style.saturation != 1.0:
        work = ImageEnhance.Color(work).enhance(style.saturation)
    if style.contrast != 1.0:
        work = ImageEnhance.Contrast(work).enhance(style.contrast)
    if style.brightness != 1.0:
        work = ImageEnhance.Brightness(work).enhance(style.brightness)
    if style.tint_alpha > 0:
        overlay = Image.new("RGB", work.size, style.tint)
        work = Image.blend(work, overlay, style.tint_alpha)
    return work
