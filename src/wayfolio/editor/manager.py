"""编辑器会话管理：地点 / 纸型切换、预览、配色重建与导出。"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..build import make_ir
from ..display import load_display
from ..place import Place, available_places, resolve_place
from ..theme import available_themes, load_theme
from ..theme_profiles import ThemeProfile, load_theme_profiles, theme_profiles_from_doc, write_theme_profiles
from ..legend_mask import conflicts as legend_conflicts
from .patch import Docs, load_docs
from ..icons import rewrite_legend_for_config
from .preview import PreviewSession, content_texts

from ..paths import ROOT
PAPERS = ("a3", "a0")


def build_editor_ir(
    place: Place,
    paper: str,
    theme_name: str | None,
    dpi: int,
    theme_override_path: Path | None = None,
    labels_override_path: Path | None = None,
    display: dict | None = None,
    basemap: str = "vector",
) -> dict:
    display = display if display is not None else load_display(place.display, paper)
    theme = load_theme(theme_name) if theme_name and basemap == "vector" else None
    ir, _ = make_ir(
        place.park,
        place.trip,
        paper,
        basemap,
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


def _write_preview_theme(
    place: Place,
    paper: str,
    palette: dict[str, str],
    theme_name: str | None = None,
    display: dict | None = None,
    legend_hidden: list[str] | None = None,
    icon_style: str = "auto",
) -> Path:
    slug = place.id.replace("/", "_")
    path = ROOT / "cache" / "editor" / slug / paper.lower() / "theme_preview.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    profiles = load_theme_profiles(place.theme_override, default_theme=theme_name)
    profile = profiles.profile(theme_name, create=True)
    assert profile is not None
    profile.palette = dict(palette)
    if display:
        profile.display[paper.lower()] = dict(display)
    if legend_hidden is not None:
        profile.legend_hidden = list(legend_hidden)
    profile.icon_style = icon_style
    profiles.active = theme_name
    path.write_text(
        yaml.safe_dump(profiles.as_dict(), allow_unicode=True, sort_keys=False),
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
    def __init__(
        self,
        place_id: str,
        paper: str,
        theme_name: str | None,
        dpi: int = 150,
        basemap: str = "vector",
    ):
        saved_profiles = load_theme_profiles(resolve_place(place_id).theme_override)
        self.theme_name = saved_profiles.active or theme_name
        self.basemap = basemap
        self.dpi = dpi
        self.place_id = place_id
        self.paper = paper.lower()
        self.ctx = self._build(resolve_place(place_id), self.paper)

    def _display_for(self, place: Place, paper: str, docs) -> dict:
        merged = load_display(place.display, paper)
        merged.update((docs.raw.get("display", {}).get("display", {}) or {}).get(paper, {}) or {})
        profiles = theme_profiles_from_doc(docs.raw.get("theme") or {}, default_theme=self.theme_name)
        profile = profiles.profile()
        if profile is not None:
            merged.update(profile.display.get(paper, {}) or {})
        return merged

    def _write_theme_doc(self, raw: dict, profiles=None, place: Place | None = None, paper: str | None = None) -> Path:
        profiles = profiles or theme_profiles_from_doc(
            raw.get("theme") or {}, default_theme=self.theme_name,
        )
        place = place or self.ctx.place
        paper = paper or self.ctx.paper
        slug = place.id.replace("/", "_")
        path = ROOT / "cache" / "editor" / slug / paper / "theme_doc.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            yaml.safe_dump(profiles.as_dict(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return path

    def _ensure_theme_doc(self, place: Place, docs) -> None:
        profiles = theme_profiles_from_doc(
            docs.raw.get("theme"), default_theme=self.theme_name,
        )
        if not profiles.active:
            profiles.active = self.theme_name
        if profiles.active and profiles.profile(profiles.active) is None:
            profile = profiles.profile(profiles.active, create=True)
            assert profile is not None
            profile.display = {
                p: copy.deepcopy(self._display_for(place, p, docs)) for p in PAPERS
            }
        docs.raw["theme"] = profiles.as_dict()

    def ensure_theme_doc(self, docs) -> None:
        self._ensure_theme_doc(self.ctx.place, docs)

    def _build(self, place: Place, paper: str) -> Context:
        docs = load_docs(place)
        self._ensure_theme_doc(place, docs)
        theme_doc = theme_profiles_from_doc(
            docs.raw.get("theme") or {}, default_theme=self.theme_name,
        )
        ir = build_editor_ir(
            place, paper, self.theme_name, self.dpi,
            theme_override_path=self._write_theme_doc(docs.raw, theme_doc, place, paper),
            display=self._display_for(place, paper, docs),
            basemap=self.basemap,
        )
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
        if self.ctx.pending and force:
            # 强制切换会丢弃未保存改动；先落一份可恢复的 YAML 草稿。
            slug = self.ctx.place.id.replace("/", "_")
            backup = ROOT / "cache" / "editor" / slug / self.paper / "pending_backup.yaml"
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text(
                yaml.safe_dump(self.ctx.docs.raw, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
            self.last_switch_backup = backup
        new_ctx = self._build(resolve_place(place_id), paper)
        old = self.ctx
        self.ctx = new_ctx
        self.place_id = place_id
        self.paper = paper
        old.session.close()

    def display_for_raw(self, raw: dict) -> dict:
        class _Docs:
            pass
        d = _Docs()
        d.raw = raw
        return self._display_for(self.ctx.place, self.ctx.paper, d)

    def rebuild_display(self, raw: dict) -> dict:
        profiles = theme_profiles_from_doc(
            raw.get("theme") or {}, default_theme=self.theme_name,
        )
        return build_editor_ir(
            self.ctx.place, self.ctx.paper, self.theme_name, self.dpi,
            theme_override_path=self._write_theme_doc(raw, profiles),
            display=self.display_for_raw(raw),
            basemap=self.basemap,
        )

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
            theme_override_path=self._write_theme_doc(self.ctx.docs.raw),
            display=self._display_for(self.ctx.place, self.ctx.paper, self.ctx.docs),
            basemap=self.basemap,
        )

    def rebuild_ir(self, palette: dict[str, str], raw: dict | None = None) -> dict:
        raw = raw or self.ctx.docs.raw

        class _Docs:
            pass

        docs = _Docs()
        docs.raw = raw
        doc_profiles = theme_profiles_from_doc(raw.get("theme") or {})
        doc_profile = doc_profiles.profile(create=True)
        assert doc_profile is not None
        doc_profile.palette = dict(palette)
        return build_editor_ir(
            self.ctx.place, self.ctx.paper, self.theme_name, self.dpi,
            theme_override_path=self._write_theme_doc(raw, doc_profiles),
            display=self._display_for(self.ctx.place, self.ctx.paper, docs),
            basemap=self.basemap,
        )

    def export_pdf(self, draft: bool = False) -> dict:
        theme = self.theme_name or "mediterranean_summer_plus"
        t0 = time.perf_counter()
        env = os.environ.copy()
        command = [
            sys.executable,
            "-m",
            "wayfolio",
            "--root",
            str(ROOT),
            "build",
            "--place",
            self.ctx.place.id,
            "--paper",
            self.ctx.paper,
            "--basemap",
            self.basemap,
            "--dpi",
            str(self.dpi),
        ]
        if self.basemap == "vector":
            command += ["--theme", theme]
        if draft:
            command.append("--draft")
        proc = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0:
            raise RuntimeError("构建失败：\n" + output[-3000:])
        slug = Path(*[part.capitalize() for part in self.ctx.place.id.split("/")])
        name = self.basemap
        if self.basemap == "vector":
            name += f"_{theme}"
        if self.dpi != 150:
            name += f"_{self.dpi}dpi"
        if draft:
            name += "_draft"
        pdf = ROOT / "out" / slug / self.ctx.paper / f"{name}.pdf"
        return {
            "ok": True,
            "elapsed_s": round(time.perf_counter() - t0, 1),
            "pdf": str(pdf.relative_to(ROOT)) if pdf.exists() else None,
            "output": output[-3000:],
        }

    def switch_theme(self, theme_name: str) -> dict:
        from ..theme import load_theme as _load
        _load(theme_name)  # 校验存在
        ctx = self.ctx
        profiles = theme_profiles_from_doc(ctx.docs.raw.get("theme"), default_theme=self.theme_name)
        current_name = self.theme_name
        displays = {
            p: copy.deepcopy(self._display_for(ctx.place, p, ctx.docs))
            for p in PAPERS
        }
        current = profiles.profile(current_name, create=True)
        if current is not None:
            current.display.update(displays)
        target = profiles.profile(theme_name, create=True)
        assert target is not None
        for p, display in displays.items():
            if p not in target.display:
                target.display[p] = display
        target_displays = {
            p: target.display.get(p, displays[p]) for p in PAPERS
        }
        for key in legend_conflicts(ctx.docs.raw.get("legend") or {}, target_displays, target.legend_hidden):
            if key not in target.legend_hidden:
                target.legend_hidden.append(key)
        override = _write_preview_theme(
            ctx.place, ctx.paper, target.palette, theme_name,
            display=target.display.get(ctx.paper),
            legend_hidden=target.legend_hidden,
            icon_style=target.icon_style,
        )
        ir = build_editor_ir(
            ctx.place, ctx.paper, theme_name, self.dpi, theme_override_path=override,
            display=self._display_for(ctx.place, ctx.paper, ctx.docs),
            basemap=self.basemap,
        )
        cfg = ir.setdefault("meta", {}).setdefault("config", {})
        cfg["layout_content"] = ctx.docs.raw["layout"]
        cfg["card_content"] = ctx.docs.raw["card"]
        cfg["footer_content"] = ctx.docs.raw["footer"]
        cfg["legend_content"] = rewrite_legend_for_config(ctx.docs.raw["legend"], cfg)
        profiles.active = theme_name
        write_theme_profiles(ctx.place.theme_override, profiles)
        ctx.docs.raw["theme"] = profiles.as_dict()
        ctx.saved["theme"] = copy.deepcopy(ctx.docs.raw["theme"])
        self.theme_name = theme_name
        ctx.theme_name = theme_name
        return ctx.session.rebuild(ir)

    def options(self) -> dict:
        return {
            "places": [{"id": p.id, "name": p.name} for p in available_places()],
            "papers": list(PAPERS),
            "themes": [
                {"id": t.id, "name": t.name, "description": t.description}
                for t in available_themes()
            ],
            "theme": self.theme_name,
        }

    def close(self) -> None:
        self.ctx.session.close()
