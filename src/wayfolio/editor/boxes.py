"""从编译后的 PDF 提取覆盖层盒子（mm，绝对页面坐标）。

MVP 用 PyMuPDF 的形状/文本启发式；后续可换成 Typst metadata + query。
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

MM = 72 / 25.4


def _rect(r) -> dict:
    return {
        "x": round(r.x0 / MM, 2),
        "y": round(r.y0 / MM, 2),
        "w": round(r.width / MM, 2),
        "h": round(r.height / MM, 2),
    }


def extract_boxes(
    pdf_path: Path | str,
    margin_mm: float = 15.0,
    footer_text: list[str] | None = None,
    texts: dict[str, list[str]] | None = None,
) -> dict:
    doc = pymupdf.open(pdf_path)
    page = doc[0]
    page_w = page.rect.width / MM
    page_h = page.rect.height / MM
    boxes: dict[str, dict] = {}

    candidates: list[tuple[pymupdf.Rect, float, float]] = []
    for drawing in page.get_drawings():
        if drawing["type"] != "f":
            continue
        rect = drawing["rect"]
        w, h = rect.width / MM, rect.height / MM
        if not (12 < w < 250 and 6 < h < 180):
            continue
        if w > page_w * 0.8 or h > page_h * 0.8:
            continue
        candidates.append((rect, w, h))

    def _norm(value: str) -> str:
        return "".join(str(value).split())

    def _score(rect: pymupdf.Rect, expected: list[str]) -> int:
        if not expected:
            return 0
        content = _norm(page.get_text("text", clip=rect) or "")
        return sum(
            1 for item in expected
            if len(_norm(item)) >= 2 and _norm(item) in content
        )

    card_expected = [str(x) for x in ((texts or {}).get("card") or []) if str(x).strip()]
    legend_expected = [str(x) for x in ((texts or {}).get("legend") or []) if str(x).strip()]

    # 卡片/图例可以被拖到版面任何位置，不能再假设“左上/左下”。
    # 优先用卡片标题、图例标题等文字把候选底板对上；文字不够时再退回几何规则。
    used: set[int] = set()
    for kind, expected in (("card", card_expected), ("legend", legend_expected)):
        scored = [(_score(rect, expected), index, rect, w, h) for index, (rect, w, h) in enumerate(candidates)]
        scored = [item for item in scored if item[0] > 0]
        if not scored:
            continue
        _, index, rect, _, _ = max(scored, key=lambda item: item[0])
        boxes[kind] = _rect(rect)
        used.add(index)

    if "card" not in boxes or "legend" not in boxes:
        for index, (rect, w, h) in enumerate(candidates):
            if index in used:
                continue
            x, y = rect.x0 / MM, rect.y0 / MM
            if "card" not in boxes and w > 80:
                boxes["card"] = _rect(rect)
                used.add(index)
            elif "legend" not in boxes and w < 220 and h > 8 and y > page_h - 220:
                boxes["legend"] = _rect(rect)
                used.add(index)

    clip = pymupdf.Rect(0, (page_h - 50) * MM, page_w * MM, page_h * MM)
    groups: dict[tuple[int, int], list] = {}
    for x0, y0, x1, y1, word, block_no, line_no, _ in page.get_text("words", clip=clip):
        key = (block_no, line_no)
        if key not in groups:
            groups[key] = [pymupdf.Rect(x0, y0, x1, y1), []]
        else:
            groups[key][0] |= pymupdf.Rect(x0, y0, x1, y1)
        groups[key][1].append(word)

    records = [(pymupdf.Rect(rect), " ".join(words)) for rect, words in groups.values()]
    wanted = [line.replace(" ", "") for line in (footer_text or []) if line.strip()]

    def matches_footer(text: str) -> bool:
        compact = text.replace(" ", "")
        if wanted:
            return any(line in compact or compact in line for line in wanted)
        return "网格" in text or "概览" in text or len(text) > 20

    def union(rects):
        if not rects:
            return None
        out = pymupdf.Rect(rects[0])
        for rect in rects[1:]:
            out |= rect
        return out

    footer_lines = []
    attribution_lines = []
    for rect, text in records:
        if "OpenStreetMap" in text or "©" in text:
            attribution_lines.append((rect, text))
        elif matches_footer(text):
            footer_lines.append((rect, text))

    footer = union([rect for rect, _ in footer_lines])
    if footer is not None:
        boxes["footer"] = _rect(footer)
        boxes["footer"]["text"] = " ".join(text for _, text in footer_lines)[:100]

    attribution = union([rect for rect, _ in attribution_lines])
    if attribution is not None:
        boxes["attribution"] = _rect(attribution)
        boxes["attribution"]["text"] = " ".join(text for _, text in attribution_lines)[:100]

    overflow = {}
    if texts:
        for kind in ("card", "legend"):
            box = boxes.get(kind)
            expected = [str(x) for x in (texts.get(kind) or []) if str(x).strip()]
            if not box or not expected:
                continue
            rect = pymupdf.Rect(box["x"] * MM, box["y"] * MM,
                                (box["x"] + box["w"]) * MM, (box["y"] + box["h"]) * MM)
            pad = 20 if kind == "card" else 6
            clip = pymupdf.Rect(rect.x0 - pad * MM, rect.y0 - pad * MM,
                                rect.x1 + pad * MM, rect.y1 + pad * MM)
            groups = {}
            for x0, y0, x1, y1, word, block_no, line_no, _ in page.get_text("words", clip=clip):
                key = (block_no, line_no)
                if key not in groups:
                    groups[key] = [pymupdf.Rect(x0, y0, x1, y1), []]
                else:
                    groups[key][0] |= pymupdf.Rect(x0, y0, x1, y1)
                groups[key][1].append(word)
            matched = []
            for line_rect, words in groups.values():
                compact = "".join(words).replace(" ", "")
                if any(
                    exp.replace(" ", "") in compact or compact in exp.replace(" ", "")
                    for exp in expected
                    if len(exp.replace(" ", "")) >= 2
                ):
                    matched.append(line_rect)
            if matched:
                union = matched[0]
                for line_rect in matched[1:]:
                    union |= line_rect
                overflow[kind] = {
                    "overflow": bool(
                        union.y1 > rect.y1 + 0.3 * MM
                        or union.y0 < rect.y0 - 0.3 * MM
                        or union.x1 > rect.x1 + 0.3 * MM
                        or union.x0 < rect.x0 - 0.3 * MM
                    ),
                    "text_rect": {
                        "x": round(union.x0 / MM, 2), "y": round(union.y0 / MM, 2),
                        "w": round(union.width / MM, 2), "h": round(union.height / MM, 2),
                    },
                }
    return {
        "page_mm": [round(page_w, 2), round(page_h, 2)],
        "margin_mm": margin_mm,
        "boxes": boxes,
        "overflow": overflow,
    }
