"""`wayfolio editor` 启动入口。"""

from __future__ import annotations

import threading
import webbrowser

from .api import create_app
from .manager import EditorManager


def run(
    place_id: str = "beijing/haidian/zizhuyuan",
    paper: str = "a3",
    theme_name: str | None = "mediterranean_summer_plus",
    port: int = 8765,
    dpi: int = 150,
    basemap: str = "vector",
    open_browser: bool = True,
) -> None:
    import uvicorn

    print(f"正在生成 {place_id} / {paper.upper()} 的基础 IR（首次约 10–20s）…")
    manager = EditorManager(place_id, paper, theme_name, dpi=dpi, basemap=basemap)
    print("启动 typst watch 预览进程…")
    app = create_app(manager)

    url = f"http://127.0.0.1:{port}/"
    print(f"编辑器：{url}")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        manager.close()
