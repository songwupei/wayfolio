"""编辑器会话管理：地点 / 纸型切换、预览、配色重建与导出。"""

from __future__ import annotations

import copy
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..build import make_ir
from ..display import load_display
from ..place import Place, available_places, resolve_place
from ..theme import load_theme
from .patch import Docs, load_docs
from .preview import PreviewSession, content_texts

ROOT = Path(__file__).resolve().parents[3]
PAPERS = ("a3", "a0")


def build_editor_ir(
    place: Place,
    paper: str,
    theme_name: str | None,
    dpi: int,
    theme_override_path: Path | None = None,
    labels_override_path: Path | None = None,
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
        labels_override_path=labels_override_path,
    )
    return ir


def _write_preview_theme(place: Place, paper: str, palette: dict[str, str]) -> Path:
    slug = place.id.replace("/", "_")
    path = ROOT / "cache" / "editor" / slug / paper.lower() / "theme_preview.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump({"version": 1, "palette": palette}, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path


@dataclass
class Context:
    place: Place
    paper: str
    theme_name: str | None
    dpi: int
    session: PreviewSession
    docs: Docs
    saved: dict
    pending: dict[str, object] = field(default_factory=dict)


class EditorManager:
    def __init__(self, place_id: str, paper: str, theme_name: str | None, dpi: int = 150):
        self.theme_name = theme_name
        self.dpi = dpi
        self.place_id = place_id
        self.paper = paper.lower()
        self.ctx = self._build(resolve_place(place_id), self.paper)

    def _build(self, place: Place, paper: str) -> Context:
        ir = build_editor_ir(place, paper, self.theme_name, self.dpi)
        docs = load_docs(place)
        session = PreviewSession(
            place, paper, ir, dpi=self.dpi,
            footer_text=docs.raw.get("footer", {}).get("lines", []),
            texts=content_texts(docs.raw),
        )
        return Context(
            place=place, paper=paper, theme_name=self.theme_name, dpi=self.dpi,
            session=session, docs=docs, saved=copy.deepcopy(docs.raw),
        )

    @property
    def place(self) -> Place:
        return self.ctx.place

    @property
    def session(self) -> PreviewSession:
        return self.ctx.session

    @property
    def docs(self) -> Docs:
        return self.ctx.docs

    @property
    def pending(self) -> dict[str, object]:
        return self.ctx.pending

    def switch(self, place_id: str, paper: str, force: bool = False) -> None:
        paper = paper.lower()
        if paper not in PAPERS:
            raise ValueError(f"不支持的纸型：{paper}")
        if place_id == self.place_id and paper == self.paper:
            return
        if self.ctx.pending and not force:
            raise ValueError("当前有未保存改动，请先保存或强制切换")
        new_ctx = self._build(resolve_place(place_id), paper)
        old = self.ctx
        self.ctx = new_ctx
        self.place_id = place_id
        self.paper = paper
        old.session.close()

    def rebuild_labels(self, labels_doc: dict) -> dict:
        slug = self.ctx.place.id.replace("/", "_")
        path = ROOT / "cache" / "editor" / slug / self.ctx.paper / "labels_preview.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(labels_doc, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return build_editor_ir(
            self.ctx.place, self.ctx.paper, self.theme_name, self.dpi,
            labels_override_path=path,
        )

    def rebuild_ir(self, palette: dict[str, str]) -> dict:
        override = _write_preview_theme(self.ctx.place, self.ctx.paper, palette)
        return build_editor_ir(
            self.ctx.place, self.ctx.paper, self.theme_name, self.dpi, override,
        )

    def export_pdf(self) -> dict:
        theme = self.theme_name or "mediterranean_summer_plus"
        t0 = time.perf_counter()
        env = os.environ.copy()
        env["PLACE"] = self.ctx.place.id
        proc = subprocess.run(
            ["bash", "scripts/build_one.sh", self.ctx.paper, theme, str(self.dpi)],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=900,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0:
            raise RuntimeError("构建失败：\n" + output[-3000:])
        slug = Path(*[part.capitalize() for part in self.ctx.place.id.split("/")])
        pdf = ROOT / "out" / slug / self.ctx.paper / f"vector_{theme}.pdf"
        return {
            "ok": True,
            "elapsed_s": round(time.perf_counter() - t0, 1),
            "pdf": str(pdf.relative_to(ROOT)) if pdf.exists() else None,
            "output": output[-3000:],
        }

    def options(self) -> dict:
        return {
            "places": [{"id": p.id, "name": p.name} for p in available_places()],
            "papers": list(PAPERS),
        }

    def close(self) -> None:
        self.ctx.session.close()
