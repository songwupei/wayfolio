"""把 A0 底图按 1:1 切成 A4 横版分页图集（无导航/无叠加）。

用法：
    python tools/split_a0_basemap.py \
        --source out/zizhuyuan_a0_osm_basemap.pdf \
        --out out/zizhuyuan_a4_osm_basemap.pdf \
        --cols 4 --rows 4 --dpi 150
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
A4_W_MM, A4_H_MM = 297.0, 210.0  # 横版
MM_PER_INCH = 25.4
ATTRIBUTION = "© OpenStreetMap contributors / tile.openstreetmap.de / 2026-11-23"


def load_cover(source: Path, width: int, height: int) -> Image.Image:
    """按 cover 方式缩放并居中裁切，模拟满版底图。"""
    if source.suffix.lower() == ".pdf":
        doc = pymupdf.open(source)
        page = doc[0]
        zoom = max(width / page.rect.width, height / page.rect.height)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
    else:
        img = Image.open(source).convert("RGB")

    scale = max(width / img.width, height / img.height)
    resized = img.resize((max(width, round(img.width * scale)), max(height, round(img.height * scale))), Image.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="out/zizhuyuan_a0_osm_basemap.pdf")
    ap.add_argument("--out", default="out/zizhuyuan_a4_osm_basemap.pdf")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--dpi", type=int, default=150)
    args = ap.parse_args()

    page_w_px = round(A4_W_MM / MM_PER_INCH * args.dpi)
    page_h_px = round(A4_H_MM / MM_PER_INCH * args.dpi)
    sheet_w = page_w_px * args.cols
    sheet_h = page_h_px * args.rows

    sheet = load_cover(ROOT / args.source, sheet_w, sheet_h)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page_w_pt = A4_W_MM / MM_PER_INCH * 72
    page_h_pt = A4_H_MM / MM_PER_INCH * 72

    # 用微小重叠覆盖边缘，避免页与页之间出现 1px 缝
    xs = [round(i * (sheet_w - page_w_px) / (args.cols - 1)) for i in range(args.cols)]
    ys = [round(j * (sheet_h - page_h_px) / (args.rows - 1)) for j in range(args.rows)]

    with tempfile.TemporaryDirectory() as tmp:
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                tile = sheet.crop((x, y, x + page_w_px, y + page_h_px))
                tile_path = Path(tmp) / f"tile_{j}_{i}.png"
                tile.save(tile_path, optimize=True)
                page = doc.new_page(width=page_w_pt, height=page_h_pt)
                page.insert_image(page.rect, filename=str(tile_path))

                # 每页保留极小 attribution（A0 的署名在裁切后会落到某一页）
                text_rect = pymupdf.Rect(page_w_pt - 190, page_h_pt - 14, page_w_pt - 4, page_h_pt - 3)
                page.draw_rect(text_rect, color=None, fill=(0.969, 0.953, 0.918), fill_opacity=0.82, overlay=True)
                page.insert_text(
                    (text_rect.x0 + 2, text_rect.y1 - 2.2),
                    ATTRIBUTION,
                    fontsize=4.4, fontname="helv", color=(0.42, 0.45, 0.42), overlay=True,
                )

    doc.set_metadata({
        "title": "紫竹院公园 · A4 OSM 底图分幅",
        "author": "途册 Wayfolio",
        "subject": "A0 底图 1:1 切分为 A4 横版分页（无导航）",
        "creator": "wayfolio",
    })
    tmp_pdf = out.with_suffix(".tmp.pdf")
    doc.save(tmp_pdf, garbage=4, deflate=True)
    doc.close()
    tmp_pdf.replace(out)
    print(f"已生成 {out}：{args.cols * args.rows} 页（A4 横版，{args.dpi}dpi，1:1 分幅）")


if __name__ == "__main__":
    main()
