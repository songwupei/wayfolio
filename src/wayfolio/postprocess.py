"""PDF 后处理：写书签与元数据。"""

from __future__ import annotations

from pathlib import Path

import pymupdf


def build_toc(ir: dict) -> list[list]:
    """按 IR 生成 2 级书签（物理页号，1 起）。

    页面标题本身已按语言生成；挂图标题是地名，书签另取 i18n。
    """
    meta = ir.get("meta", {})
    i18n = meta.get("i18n", {})
    if meta.get("basemap_only"):
        poster_label = i18n.get("toc", {}).get("basemap", "底图")
    else:
        poster_label = i18n.get("toc", {}).get("poster", "全局挂图")
    toc: list[list] = []
    for page in ir["pages"]:
        kind = page["type"]
        no = page["page_no"]
        if kind in ("global_overview", "day_overview", "index", "manual"):
            toc.append([1, page.get("title") or kind, no])
        elif kind == "detail":
            toc.append([2, page["title"], no])
        elif kind == "poster":
            toc.append([1, poster_label, no])
    return toc


def add_bookmarks(pdf_path: Path, ir: dict) -> None:
    pdf_path = Path(pdf_path)
    doc = pymupdf.open(pdf_path)
    toc = [entry for entry in build_toc(ir) if 1 <= entry[2] <= doc.page_count]
    doc.set_toc(toc)

    info = ir["meta"].get("i18n", {}).get("meta", {})
    meta = doc.metadata or {}
    meta.update(
        {
            "title": f"{ir['meta']['park']}{info.get('title_suffix', ' · 途册')}",
            "author": info.get("author", "途册 Wayfolio"),
            "subject": (
                f"{ir['meta'].get('trip') or ''} {ir['meta']['paper']}"
                f"{info.get('subject_suffix', ' 地图册')}"
            ),
            "keywords": info.get("keywords", "map, booklet, 途册, Wayfolio"),
            "creator": "wayfolio",
        }
    )
    doc.set_metadata(meta)

    tmp = pdf_path.with_suffix(".tmp.pdf")
    doc.save(tmp, garbage=4, deflate=True)
    doc.close()
    tmp.replace(pdf_path)


def stamp_draft(pdf_path: Path, text: str = "DRAFT · NOT FOR PRINT") -> None:
    """给草稿 PDF 加浅红水印；不改变页数/书签。"""
    pdf_path = Path(pdf_path)
    doc = pymupdf.open(pdf_path)
    for page in doc:
        width, height = page.rect.width, page.rect.height
        size = max(18.0, min(width, height) * 0.045)
        text_width = pymupdf.get_text_length(text, fontname="helv", fontsize=size)
        page.insert_text(
            ((width - text_width) / 2, height * 0.055),
            text,
            fontname="helv",
            fontsize=size,
            color=(0.72, 0.08, 0.08),
            fill_opacity=0.45,
            overlay=True,
        )
    tmp = pdf_path.with_suffix(".draft.tmp.pdf")
    doc.save(tmp, garbage=4, deflate=True)
    doc.close()
    tmp.replace(pdf_path)
