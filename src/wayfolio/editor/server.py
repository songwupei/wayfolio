"""`wayfolio editor` 启动入口。"""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path

import yaml

from ..build import make_ir
from ..display import load_display
from ..place import resolve_place
from ..theme import load_theme
from .api import create_app
from .patch import load_docs
from .preview import PreviewSession

ROOT = Path(__file__).resolve().parents[3]


def build_editor_ir(
    place,
    paper: str,
    theme_name: str | None,
    dpi: int,
    theme_override_path: Path | None = None,
) -> dict:
    display = load_display(place.display, paper)
    theme = load_theme(theme_name) if theme_name else None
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
        theme_override_path=theme_override_path,
    )
    return ir


def _write_preview_theme(place, palette: dict[str, str]) -> Path:
    slug = place.id.replace("/", "_")
    path = ROOT / "cache" / "editor" / slug / "theme_preview.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump({"version": 1, "palette": palette}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path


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

    print(f"正在生成 {place_id} / {paper.upper()} 的基础 IR（首次约 10–20s）…")
    ir = build_editor_ir(place, paper, theme_name, dpi)
    docs = load_docs(place)

    print("启动 typst watch 预览进程…")
    session = PreviewSession(place, paper, ir, dpi=dpi)

    def rebuild_ir(palette: dict[str, str]) -> dict:
        override = _write_preview_theme(place, palette)
        return build_editor_ir(place, paper, theme_name, dpi, override)

    app = create_app(
        place=place, paper=paper, session=session, docs=docs, rebuild_ir=rebuild_ir,
    )

    url = f"http://127.0.0.1:{port}/"
    print(f"编辑器：{url}")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        session.close()
