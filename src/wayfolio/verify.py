"""PDF 校验：页数、书签、导航、DPI、空白页、字体。"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from .ir import validate_ir
from .postprocess import build_toc


def _check_blank_pages(doc, ir: dict) -> list[str]:
    problems = []
    blanks = {p["page_no"] for p in ir["pages"] if p["type"] == "blank"}
    for no in sorted(blanks):
        if no > doc.page_count:
            continue
        page = doc.load_page(no - 1)
        has_text = bool(page.get_text().strip())
        has_images = bool(page.get_images(full=True))
        # 页面底色会被 PyMuPDF 记成 drawing，这里只查文字与图片
        if has_text or has_images:
            problems.append(f"第 {no} 页应为空白，但有文字或图片")
    return problems


def _check_dpi(ir: dict) -> list[str]:
    problems = []
    floors = {"a4": 120, "a0": 100, "a3": 110}
    floor = floors.get(ir["meta"]["paper"].lower(), 100)
    if "amap" in str(ir["meta"].get("basemap", "")):
        floor = 60
    for page in ir["pages"]:
        image = page.get("image")
        if not image:
            continue
        if image.get("dpi", 0) < floor:
            problems.append(
                f"第 {page['page_no']} 页底图 {image['dpi']} dpi < {floor}"
            )
    return problems


def _check_fonts(doc, ir: dict) -> list[str]:
    names = set()
    for i in range(doc.page_count):
        for font in doc.get_page_fonts(i, full=True):
            names.add(str(font[3]))
    if not names:
        return ["未发现嵌入字体"]
    # 英文版不需要中文字体；中文版必须能证明 CJK 字体已嵌入
    if (
        ir["meta"].get("lang", "zh") != "en"
        and not ir["meta"].get("basemap_only")
        and not any(
            "Noto" in n or "CJK" in n or "LXGW" in n for n in names
        )
    ):
        return ["未发现中文字体嵌入"]
    return []


def verify(pdf_path: Path, ir: dict) -> tuple[bool, list[str]]:
    problems = list(validate_ir(ir))
    doc = pymupdf.open(pdf_path)

    if doc.page_count != ir["meta"]["page_count"]:
        problems.append(
            f"PDF 页数 {doc.page_count} != IR {ir['meta']['page_count']}"
        )

    expected = [entry[:3] for entry in build_toc(ir)]
    actual = [entry[:3] for entry in doc.get_toc()]
    if actual != expected:
        problems.append(f"书签不一致：PDF {len(actual)} 条 / IR {len(expected)} 条")
        for a, b in zip(actual, expected):
            if a != b:
                problems.append(f"  首个差异：PDF {a} / IR {b}")
                break

    problems.extend(_check_blank_pages(doc, ir))
    problems.extend(_check_dpi(ir))
    problems.extend(_check_fonts(doc, ir))
    doc.close()
    return (not problems, problems)
