"""把 Plan 落成 IR JSON：取底图、拼页面字典、写文件。"""

from __future__ import annotations

import json
from pathlib import Path

from .basemap import Provider, effective_dpi, px_for
from .grid import PaperProfile
from .planner import Plan
from .style import Style

ROOT = Path(__file__).resolve().parents[2]


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def build_ir(
    plan: Plan,
    provider: Provider,
    paper: PaperProfile,
    dpi: int = 150,
    style: Style | None = None,
    config: dict | None = None,
) -> dict:
    px = px_for(paper, dpi)
    dpi_actual = effective_dpi(paper, px)

    cache: dict[tuple, dict] = {}
    for page in plan.pages:
        if page.bbox is None:
            continue
        key = (tuple(page.bbox.as_list()), px)
        if key not in cache:
            basemap = provider.fetch(page.bbox, px, dpi_actual, style=style)
            cache[key] = {
                "path": _rel(basemap.path),
                "bbox": basemap.bbox.as_list(),
                "px": list(basemap.px),
                "dpi": round(basemap.dpi, 2),
                "attribution": basemap.attribution,
                "provider": basemap.provider,
            }
        page.image = cache[key]

    attribution = next(
        (p.image["attribution"] for p in plan.pages if p.image), None
    )
    plan.meta["attribution"] = attribution
    plan.meta["basemap"] = provider.name
    if "i18n" in plan.meta:
        from .i18n import finalize

        finalize(plan.meta["i18n"], attribution)
    if style is not None:
        plan.meta["style"] = style.tokens
    if config is not None:
        plan.meta["config"] = config

    pages = []
    for page in plan.pages:
        item = {
            "type": page.type,
            "title": page.title,
            "page_no": page.page_no,
            "display_no": page.display_no,
            "day": page.day,
            "cell": page.cell,
            "image": page.image,
            "cells": page.cells,
            "pois": page.pois,
            "route": page.route,
            "minimap": page.minimap,
            "nav": page.nav,
        }
        item.update(page.extra)
        pages.append(item)

    return {
        "schema_version": plan.meta["schema_version"],
        "meta": plan.meta,
        "pages": pages,
    }


def validate_ir(ir: dict) -> list[str]:
    """返回问题列表；空列表表示通过。"""
    problems: list[str] = []
    meta = ir["meta"]
    pages = ir["pages"]

    if len(pages) != meta["page_count"]:
        problems.append(f"页数不符：{len(pages)} != {meta['page_count']}")

    numbered = [p for p in pages if p["display_no"] is not None]
    if [p["display_no"] for p in numbered] != list(range(1, len(numbered) + 1)):
        problems.append("显示页号不连续")

    displays = {p["display_no"] for p in numbered}
    for page in numbered:
        for key, value in page["nav"].items():
            targets = value if isinstance(value, list) else [value]
            for target in targets:
                if not isinstance(target, dict) or "page" not in target:
                    continue
                if target["page"] not in displays:
                    problems.append(
                        f"第 {page['display_no']} 页 nav.{key} 指向不存在的页 {target['page']}"
                    )
    return problems


def write_ir(ir: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(ir, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
