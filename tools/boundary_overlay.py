#!/usr/bin/env python
"""把 boundary GeoJSON 叠到 A0 AMap 图上，输出带控制点编号的调参图。

用法：
  python tools/boundary_overlay.py
  python tools/boundary_overlay.py --boundary data/.../boundary_park.geojson
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import pymupdf as fitz
from PIL import Image, ImageDraw
from shapely.geometry import shape
from shapely.ops import transform

from wayfolio.crs import wgs84_to_gcj02

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOUNDARY = ROOT / "data/Beijing/Haidian/Zizhuyuan/boundary_park.geojson"
DEFAULT_PDF = ROOT / "out/Beijing/Haidian/Zizhuyuan/a0/amap.pdf"
DEFAULT_IR = ROOT / "cache/ir_a0_amap.json"
DEFAULT_OUT = ROOT / "out/_preview/boundary_tune.png"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--ir", type=Path, default=DEFAULT_IR)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    gj = json.loads(args.boundary.read_text(encoding="utf-8"))
    geom = shape(gj["features"][0]["geometry"] if "features" in gj else gj)

    doc = fitz.open(args.pdf)
    page = doc[0]
    info = page.get_images(full=True)[0]
    raw = doc.extract_image(info[0])
    im = Image.open(io.BytesIO(raw["image"])).convert("RGB")
    # 调参图不需要 6726px；缩到 3000px，编号才看得清
    if im.width > 3000:
        im = im.resize((3000, round(3000 * im.height / im.width)), Image.LANCZOS)
    W, H = im.size

    ir = json.loads(args.ir.read_text(encoding="utf-8"))
    w, s, e, n = ir["pages"][0]["image"]["bbox"]
    draw = ImageDraw.Draw(im)
    geoms = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    color = (230, 30, 30)
    for poly in geoms:
        pts = [
            ((x - w) / (e - w) * W, (n - y) / (n - s) * H)
            for x, y in transform(lambda x, y: wgs84_to_gcj02(x, y), poly).exterior.coords
        ]
        draw.line(pts, fill=color, width=5)
        for i, (x, y) in enumerate(pts[:-1], start=1):
            r = 11
            draw.ellipse((x - r, y - r, x + r, y + r), fill="white", outline=color, width=3)
            draw.text((x + 13, y - 9), str(i), fill=color)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    im.save(args.out)
    print(f"wrote {args.out}")
    print(f"boundary: {args.boundary}  points={len(geoms[0].exterior.coords)-1}  bounds={geom.bounds}")


if __name__ == "__main__":
    main()
