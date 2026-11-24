"""stub 底图：确定性占位图，不联网，用于单测与版式开发。"""

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageDraw

from ..crs import BBox
from ..style import Style, apply_map_treatment
from .provider import Basemap

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "cache" / "basemap" / "stub"


def _palette(seed: str) -> tuple[str, str, str]:
    digest = hashlib.sha1(seed.encode()).digest()
    greens = ["#d8e8c8", "#cfe0bb", "#e0ecd2"]
    blues = ["#cfe3f0", "#c3dcee", "#d8e9f5"]
    return greens[digest[0] % 3], blues[digest[1] % 3], "#f2f0eb"


def _draw(bbox: BBox, px: tuple[int, int]) -> Image.Image:
    w, h = px
    seed = f"{bbox.as_list()}-{w}x{h}"
    green, blue, paper = _palette(seed)
    img = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(img)

    # 水面：下半部的一条折带
    water_top = int(h * 0.58)
    d.polygon(
        [
            (0, water_top),
            (int(w * 0.28), water_top - int(h * 0.03)),
            (int(w * 0.55), water_top + int(h * 0.02)),
            (int(w * 0.78), water_top - int(h * 0.025)),
            (w, water_top + int(h * 0.01)),
            (w, h),
            (0, h),
        ],
        fill=blue,
    )

    # 绿地：两块圆角矩形
    d.rounded_rectangle(
        (int(w * 0.07), int(h * 0.10), int(w * 0.34), int(h * 0.31)),
        radius=int(w * 0.02),
        fill=green,
    )
    d.rounded_rectangle(
        (int(w * 0.60), int(h * 0.20), int(w * 0.90), int(h * 0.36)),
        radius=int(w * 0.02),
        fill=green,
    )

    # 道路：两条带白芯的斜线
    for width, color in ((max(4, w // 70), "#e7c9a8"), (max(2, w // 160), "#ffffff")):
        d.line([(0, int(h * 0.40)), (w, int(h * 0.47))], fill=color, width=width)
        d.line([(int(w * 0.52), 0), (int(w * 0.46), h)], fill=color, width=width)

    # 网格：每 10% 一条浅线
    for i in range(1, 10):
        x = w * i // 10
        y = h * i // 10
        d.line([(x, 0), (x, h)], fill="#dcd8cf", width=1)
        d.line([(0, y), (w, y)], fill="#dcd8cf", width=1)

    # 边框 + 比例记号
    d.rectangle((0, 0, w - 1, h - 1), outline="#9aa89a", width=max(2, w // 300))
    tick = max(6, w // 40)
    for i in range(11):
        x = w * i // 10
        d.line([(x, 0), (x, tick)], fill="#6b7a68", width=2)
        d.line([(x, h - tick), (x, h)], fill="#6b7a68", width=2)

    return img


class StubProvider:
    name = "stub"

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
    ) -> Basemap:
        tag = "" if style is None else f"|{style.name}|{style.saturation}|{style.tint_alpha}"
        key = hashlib.sha1(
            f"{bbox.as_list()}|{px[0]}x{px[1]}|stub{tag}".encode()
        ).hexdigest()[:16]
        CACHE.mkdir(parents=True, exist_ok=True)
        path = CACHE / f"{key}.png"
        if not path.exists():
            img = _draw(bbox, px)
            if style is not None:
                img = apply_map_treatment(img, style)
            img.save(path, optimize=True)
        return Basemap(
            path=path,
            bbox=bbox,
            px=px,
            dpi=dpi,
            attribution="stub 占位图 · 非真实数据",
            provider=self.name,
        )
