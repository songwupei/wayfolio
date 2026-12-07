"""界面文案：中文 / 英文两套，随 IR 快照交给 Typst 与书签。

原则：Typst 只做版式，不存文案；所有成句的文本都在这里生成，
需要运行期数字的（页码、格号）只给前缀 / 后缀 / 分隔符。
"""

from __future__ import annotations

LANGS = ("zh", "en")

_CN_NUM = {
    1: "一",
    2: "两",
    3: "三",
    4: "四",
    5: "五",
    6: "六",
    7: "七",
    8: "八",
    9: "九",
    10: "十",
}


def _cn_number(n: int) -> str:
    return _CN_NUM.get(n, str(n))


def _tasks_zh(days: int = 2) -> list[list[str]]:
    if days <= 1:
        return [
            ["从东门到荷花池，怎么走？", "Day 1 概览 → 详图 B2/C2"],
            ["最近的洗手间在哪一页？", "交叉索引 · POI 索引"],
            ["在 B2，怎么翻到 C2？", "页脚「下一格」"],
            ["怎么回到全局概览？", "页脚「全局」"],
            ["怎么从概览跳到详图？", "日概览页脚"],
            ["怎么翻到相邻的格子？", "页脚「下一格」"],
            ["交叉索引里 C2 在哪一页？", "交叉索引矩阵"],
            ["网格虚线框是什么意思？", "本页图例"],
            ["游客中心在第几页？", "交叉索引 · POI 索引"],
            ["微缩图细框和粗框分别是什么？", "详图微缩图 + 图例"],
        ]
    return [
        ["从东门到荷花池，Day 1 怎么走？", "Day 1 概览 → 详图 B2/C2"],
        ["Day 2 最近的洗手间在哪一页？", "交叉索引 · POI 索引"],
        ["在 Day 1 的 B2，怎么翻到 C2？", "页脚下一格"],
        ["怎么回到全局概览？", "页脚「全局」"],
        ["怎么从 Day 1 概览跳到 Day 2？", "日概览页脚"],
        ["B2 这两天有什么不同？", "页眉「与 Day X 同区域」"],
        ["交叉索引里 C2 对应哪些天？", "交叉索引矩阵"],
        ["网格虚线框是什么意思？", "本页图例"],
        ["游客中心在第几页？", "交叉索引 · POI 索引"],
        ["微缩图细框和粗框分别是什么？", "详图微缩图 + 图例"],
    ]


def _tasks_en(days: int = 2) -> list[list[str]]:
    if days <= 1:
        return [
            ["How do I get from East Gate to Lotus Pond?", "Day 1 overview → map B2/C2"],
            ["Which page has the nearest restroom?", "Index · POI index"],
            ["In B2, how do I reach C2?", "“Next cell” in the footer"],
            ["How do I return to the global overview?", "“Global” in the footer"],
            ["How do I go from the overview to a detail map?", "Day overview footer"],
            ["How do I move to the neighbouring cell?", "“Next cell” in the footer"],
            ["Which page is C2 on in the index?", "The index matrix"],
            ["What does a dashed cell mean?", "The legend on this page"],
            ["Which page is the visitor centre on?", "Index · POI index"],
            ["What are the thin and thick boxes in the minimap?", "Detail minimap + legend"],
        ]
    return [
        ["How do I get from East Gate to Lotus Pond on Day 1?", "Day 1 overview → map B2/C2"],
        ["Which page has the nearest restroom on Day 2?", "Index · POI index"],
        ["In Day 1 B2, how do I reach C2?", "Next cell in the footer"],
        ["How do I return to the global overview?", "“Global” in the footer"],
        ["How do I jump from Day 1 to the Day 2 overview?", "Day overview footer"],
        ["What differs in B2 between the two days?", "Header: same area as Day X"],
        ["Which days cover C2 in the index?", "The index matrix"],
        ["What does a dashed cell mean?", "The legend on this page"],
        ["Which page is the visitor centre on?", "Index · POI index"],
        ["What are the thin and thick boxes in the minimap?", "Detail minimap + legend"],
    ]


def _zh(
    *, days: int, cols: list[str], rows: list[int], body_pages: int, generated_at: str
) -> dict:
    col_range = f"{cols[0]}—{cols[-1]}"
    row_range = f"{rows[0]}—{rows[-1]}"
    return {
        "lang": "zh",
        "brand": "途册 Wayfolio",
        "cover": {
            "brand": "途册 WAYFOLIO",
            "tagline": "MAPS, COMPILED INTO A BOOK",
            "kicker": f"{_cn_number(days)}日行程手册",
            "body_pages": f"{body_pages} 页正文",
        },
        "nav": {
            "sep": "　│　",
            "page_prefix": "第 ",
            "page_suffix": " 页",
            "global": "全局",
            "overview_link": "日概览",
            "overview_word": "概览",
            "day_prefix": "Day ",
            "day_pages": "本日详图",
            "index": "索引",
            "prev": "◀ ",
            "next": " ▶",
            "same_area_prefix": "与 Day ",
            "same_area_join": "、",
            "same_area_suffix": " 同区域",
            "reference": "参考版 · ",
        },
        "intro": {
            "title": "怎么用这本册子",
            "bullets": [
                "先看当天的「概览」，再按 A—C / 1—3 的格子翻到详图。",
                "页脚常驻相邻页、全局与当天概览的页码。",
                "页内微缩图：细框是当天范围，粗框是当前格。",
            ],
        },
        "legend": {
            "full": "完整格",
            "partial": "部分格",
            "l1": "一级 POI",
            "l2": "二级 POI",
        },
        "index": {
            "intro": "行是网格，列是天，格子里是显示页号；找不到地方就先看这张表。",
            "grid_head": "网格",
            "poi_title": "POI 索引",
            "ref_page_prefix": "p.",
            "ref_join": "；",
        },
        "manual": {
            "intro": "图例、30 秒任务索引与免责声明；这一页也是手册的自检脚本。",
            "legend_title": "图例",
            "legend_sep": "：",
            "legend_items": [
                {"label": "完整格", "desc": "整格都在当天范围"},
                {"label": "部分格", "desc": "只覆盖一部分"},
                {"label": "一级 POI", "desc": "概览与详图都有"},
                {"label": "二级 POI", "desc": "只在详图"},
            ],
            "tasks_title": "30 秒任务索引",
            "tasks_hint": "拿纸实测时逐条计时；答案都在页码、页脚或交叉索引里。",
            "tasks": _tasks_zh(days),
            "credits_title": "免责与版权",
            "credits": (
                "路线为 POI 之间的示意连线，不是步行导航。"
                "底图版权归 provider（{attribution}）。"
                f"本册由途册 Wayfolio 生成于 {generated_at}，共 {body_pages} 页正文。"
            ),
        },
        "poster": {
            "brand": "途册 WAYFOLIO · 挂图",
            "trip_suffix": f" · {_cn_number(days)}日行程",
            "notes": (
                f"空间按 {len(cols)}×{len(rows)} 网格分页：列 {col_range}，行 {row_range}。"
                "格内标签 D1/D2 表示该区域属于哪一天；"
                "出行前先在这张图上定顺序，再翻 A4 册子的概览与详图。"
            ),
            "legend_title": "图例",
            "legend_items": [
                "网格格线", "一级 POI", "二级 / 三级 POI", "所属天",
                "Day 1 路线", "Day 2 路线", "虚线：部分覆盖（册子中）",
            ],
        },
        "toc": {"poster": "全局挂图", "basemap": "底图"},
        "meta": {
            "title_suffix": " · 途册",
            "author": "途册 Wayfolio",
            "subject_suffix": " 地图册",
            "keywords": "map, booklet, 途册, Wayfolio",
        },
    }


def _en(
    *, days: int, cols: list[str], rows: list[int], body_pages: int, generated_at: str
) -> dict:
    col_range = f"{cols[0]}–{cols[-1]}"
    row_range = f"{rows[0]}–{rows[-1]}"
    return {
        "lang": "en",
        "brand": "Wayfolio",
        "cover": {
            "brand": "WAYFOLIO",
            "tagline": "MAPS, COMPILED INTO A BOOK",
            "kicker": f"{days}-Day Itinerary",
            "body_pages": f"{body_pages} pages",
        },
        "nav": {
            "sep": "　│　",
            "page_prefix": "p. ",
            "page_suffix": "",
            "global": "Global",
            "overview_link": "Day overview",
            "overview_word": "overview",
            "day_prefix": "Day ",
            "day_pages": "This day",
            "index": "Index",
            "prev": "◀ ",
            "next": " ▶",
            "same_area_prefix": "Same area as Day ",
            "same_area_join": ", ",
            "same_area_suffix": "",
            "reference": "Reference · ",
        },
        "intro": {
            "title": "How to use this booklet",
            "bullets": [
                "Start with the day’s overview, then turn to the map for cell A–C / 1–3.",
                "Footers always carry the neighbouring pages plus the global and day overviews.",
                "Inset minimap: thin box = the day’s area, thick box = the current cell.",
            ],
        },
        "legend": {
            "full": "Full cell",
            "partial": "Partial cell",
            "l1": "Level 1 POI",
            "l2": "Level 2 POI",
        },
        "index": {
            "intro": "Rows are grid cells, columns are days; each entry is the printed page number. Start here when a place is hard to find.",
            "grid_head": "Grid",
            "poi_title": "POI index",
            "ref_page_prefix": "p.",
            "ref_join": "; ",
        },
        "manual": {
            "intro": "Legend, 30-second task index and credits; this page doubles as the booklet’s self-test.",
            "legend_title": "Legend",
            "legend_sep": ": ",
            "legend_items": [
                {"label": "Full cell", "desc": "entirely within the day"},
                {"label": "Partial cell", "desc": "only partly covered"},
                {"label": "Level 1 POI", "desc": "overview and detail maps"},
                {"label": "Level 2 POI", "desc": "detail maps only"},
            ],
            "tasks_title": "30-second task index",
            "tasks_hint": "Time each task with the printed booklet; every answer is in a page number, the footer or the index.",
            "tasks": _tasks_en(days),
            "credits_title": "Credits & disclaimer",
            "credits": (
                "Routes are schematic links between POIs, not walking directions. "
                "Basemap © the provider ({attribution}). "
                f"Generated by Wayfolio on {generated_at}; {body_pages} numbered pages."
            ),
        },
        "poster": {
            "brand": "WAYFOLIO · WALL MAP",
            "trip_suffix": "",
            "notes": (
                f"Space is divided into a {len(cols)}×{len(rows)} grid: "
                f"columns {col_range}, rows {row_range}. "
                "A D1/D2 label marks which day an area belongs to; "
                "settle the order on this sheet, then open the booklet’s overviews and maps."
            ),
            "legend_title": "Legend",
            "legend_items": [
                "Grid line",
                "Level-1 POI",
                "Level-2/3 POI",
                "Days",
                "Day 1 route",
                "Day 2 route",
                "Dashed: partly covered (booklet)",
            ],
        },
        "toc": {"poster": "Wall map", "basemap": "Basemap"},
        "meta": {
            "title_suffix": " · Wayfolio",
            "author": "Wayfolio",
            "subject_suffix": " map book",
            "keywords": "map, booklet, Wayfolio",
        },
    }


def build_i18n(
    lang: str,
    *,
    days: int,
    cols: list[str],
    rows: list[int],
    body_pages: int,
    generated_at: str,
) -> dict:
    """生成随 IR 落盘的文案快照。"""
    if lang not in LANGS:
        raise ValueError(f"未知语言：{lang}（可选 {', '.join(LANGS)}）")
    factory = _en if lang == "en" else _zh
    return factory(
        days=days,
        cols=list(cols),
        rows=list(rows),
        body_pages=body_pages,
        generated_at=generated_at,
    )


def finalize(i18n: dict, attribution: str | None) -> dict:
    """把只有取到底图后才知道的 attribution 填进文案。"""
    manual = i18n.get("manual")
    if manual and "{attribution}" in str(manual.get("credits", "")):
        manual["credits"] = manual["credits"].format(attribution=attribution or "—")
    return i18n


def lang_of(ir: dict) -> str:
    """读 IR 的语言；老 IR 没有字段时按中文处理。"""
    return str(ir.get("meta", {}).get("lang") or "zh")
