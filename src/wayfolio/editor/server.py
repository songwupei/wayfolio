"""`wayfolio editor` 启动入口。"""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path

from ..build import make_ir
from ..display import load_display
from ..place import resolve_place
from ..theme import load_theme
from .api import create_app
from .patch import load_docs
from .preview import PreviewSession

def run(
    place_id: str = "beijing/haidian/zizhuyuan",
    paper: str = "a3",
    theme_name: str | None = "mediterranean_summer_plus",
    port: int = 8765,
    dpi: int = 150,
    open_browser: bool = True,
) -> None:
    import uvicorn

    place = resolve_place(place_id)
    display = load_display(place.display, paper)
    theme = load_theme(theme_name) if theme_name else None

    print(f"正在生成 {place_id} / {paper.upper()} 的基础 IR（首次约 10–20s）…")
    ir, _ = make_ir(
        place.park,
        place.trip,
        paper,
        "vector",
        Path("config/style_paper_b.yaml"),
        "auto",
        dpi=dpi,
        lang="zh",
        labels="default",
        theme=theme,
        poi_data=place.pois,
        poster_title="compact",
        poster_title_opacity=0.70,
        card_path=place.card,
        footer_path=place.footer,
        display=display,
        transit_path=place.transit,
        boundary_path=place.boundary,
        legend_path=place.legend,
        layout_path=place.layout,
        transit_label_path=place.transit_label,
    )
    docs = load_docs(place)

    print("启动 typst watch 预览进程…")
    session = PreviewSession(place, paper, ir, dpi=dpi)
    app = create_app(place=place, paper=paper, session=session, docs=docs)

    url = f"http://127.0.0.1:{port}/"
    print(f"编辑器：{url}")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        session.close()
