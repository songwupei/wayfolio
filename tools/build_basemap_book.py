"""生成 A4 底图册（保留叠加、去图例）+ 两页详解图例。

用法：
    python tools/build_basemap_book.py \
        --ir cache/ir_a4_osm.json \
        --out out/zizhuyuan_a4_osm_basemap_legend.pdf
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
MAP_TYPES = ("global_overview", "day_overview", "detail")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ir", default="cache/ir_a4_osm.json")
    ap.add_argument("--out", default="out/zizhuyuan_a4_osm_basemap_legend.pdf")
    args = ap.parse_args()

    src = Path(args.ir)
    if src.is_absolute():
        src = src.relative_to(ROOT)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    ir = json.loads((ROOT / src).read_text(encoding="utf-8"))
    maps = [p for p in ir["pages"] if p["type"] in MAP_TYPES]
    ir["pages"] = maps
    ir["meta"]["page_count"] = len(maps)
    ir["meta"]["body_page_count"] = len(maps)
    ir["meta"]["page_offset"] = 0
    book_ir = ROOT / "cache" / (src.stem + "_book.json")
    book_ir.write_text(json.dumps(ir, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    subprocess.run(
        [
            "typst", "compile", "typst/basemap_book.typ", str(out),
            "--input", f"ir_path={book_ir.relative_to(ROOT)}", "--root", ".",
        ],
        cwd=ROOT,
        check=True,
    )

    doc = pymupdf.open(out)
    n = doc.page_count
    toc = [[1, f"底图 {i:02d}", i] for i in range(1, len(maps) + 1)]
    toc += [[1, "图例 A · 符号", len(maps) + 1], [1, "图例 B · 定位", len(maps) + 2]]
    doc.set_toc(toc[:n])
    meta = doc.metadata or {}
    meta.update(
        {
            "title": "紫竹院公园 · A4 底图册 + 详解图例",
            "author": "途册 Wayfolio",
            "subject": "A4 地图页（去图例）+ 两页图解图例",
            "keywords": "OSM, basemap, legend, 途册, Wayfolio",
            "creator": "wayfolio",
        }
    )
    doc.set_metadata(meta)
    tmp = out.with_suffix(".tmp.pdf")
    doc.save(tmp, garbage=4, deflate=True)
    doc.close()
    tmp.replace(out)
    print(f"已生成 {out}：{n} 页（地图 {len(maps)} + 图例 2）")


if __name__ == "__main__":
    main()
