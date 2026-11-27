"""编辑器 HTTP API（多地点 / 多纸型会话）。"""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..icons import rewrite_legend_for_config
from ..labels import label_catalog, labels_from_doc, page_geometry, road_catalog, transit_catalog
from ..theme import PALETTE_KEYS
from ..legend_mask import conflicts as legend_conflicts
from ..theme_profiles import theme_profiles_from_doc
from .manager import EditorManager
from .patch import apply_patches, diff_docs, load_docs, save_patches
from .schema import validate_docs

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "web" / "editor"


class Patch(BaseModel):
    path: str
    value: Any


class PreviewBody(BaseModel):
    base_rev: int = 0
    patches: list[Patch] = []


class SaveBody(BaseModel):
    base_rev: int = 0


class RestoreBody(BaseModel):
    base_rev: int = 0
    docs: dict[str, Any]


class ExportBody(BaseModel):
    draft: bool = False


class ThemeBody(BaseModel):
    theme: str


class SwitchBody(BaseModel):
    place: str
    paper: str
    force: bool = False


def create_app(manager: EditorManager) -> FastAPI:
    app = FastAPI(title="wayfolio editor", docs_url=None, redoc_url=None)

    def effective_palette() -> dict[str, str]:
        cfg = manager.session.ir.get("meta", {}).get("config", {})
        palette = cfg.get("style", {}).get("palette", {})
        return {key: palette[key] for key in PALETTE_KEYS if key in palette}

    def _active_profile():
        profiles = theme_profiles_from_doc(manager.ctx.docs.raw.get("theme") or {})
        return profiles.profile()

    def _active_palette(raw: dict) -> dict[str, str]:
        profiles = theme_profiles_from_doc(raw.get("theme") or {})
        profile = profiles.profile()
        return dict(profile.palette) if profile is not None else {}

    def layer_options() -> dict:
        import yaml as _yaml
        poi_cfg = ROOT / "config" / "poi_layers.yaml"
        categories = []
        if poi_cfg.exists():
            layers = _yaml.safe_load(poi_cfg.read_text(encoding="utf-8")).get("layers", {})
            for key, value in layers.items():
                if value.get("enabled", True):
                    categories.append({"id": key, "label": value.get("name", key)})
        lines = []
        transit = manager.ctx.place.transit
        if transit.exists():
            data = _yaml.safe_load(transit.read_text(encoding="utf-8")) or {}
            for m in data.get("metro", []):
                lines.append({"id": m.get("id", ""), "label": m.get("label", m.get("name", ""))})
        return {
            "categories": categories,
            "levels": [1, 2, 3],
            "transit_lines": lines,
        }

    def _label_geometry(ir: dict) -> dict:
        g = page_geometry(ir)
        return {
            "bbox": g["bbox"].as_list(),
            "margin_mm": g["margin_mm"],
            "content_mm": list(g["content_mm"]),
        }

    def state_payload() -> dict:
        ctx = manager.ctx
        st = ctx.session.state()
        return {
            "place": ctx.place.id,
            "paper": ctx.paper,
            "docs": ctx.docs.raw,
            "boxes": st["boxes"],
            "rev": st["rev"],
            "pending": ctx.pending,
            "palette": effective_palette(),
            "icon_style": _active_profile().icon_style if _active_profile() else "auto",
            "legend_hidden": _active_profile().legend_hidden if _active_profile() else [],
            "layer_options": layer_options(),
            "legend_conflicts": legend_conflicts(
                ctx.docs.raw.get("legend") or {},
                {ctx.paper: (ctx.session.ir.get("meta", {}).get("config", {}).get("display") or {})},
                _active_profile().legend_hidden if _active_profile() else [],
            ),
            "labels": label_catalog(ctx.place, ctx.session.ir, labels_from_doc(ctx.docs.raw["labels"])),
            "label_geometry": _label_geometry(ctx.session.ir),
            "roads": road_catalog(ctx.session.ir, labels_from_doc(ctx.docs.raw["labels"])),
            "transit": transit_catalog(ctx.session.ir, labels_from_doc(ctx.docs.raw["labels"])),
            "png": f"/api/page.png?rev={st['rev']}",
            "options": manager.options(),
        }

    if WEB.exists():
        app.mount("/static", StaticFiles(directory=str(WEB)), name="static")

    @app.get("/")
    def index():
        target = WEB / "index.html"
        if not target.exists():
            raise HTTPException(500, "web/editor/index.html 不存在")
        return FileResponse(target)

    @app.get("/api/state")
    def state():
        return state_payload()

    @app.get("/api/page.png")
    def page_png():
        if not manager.session.png_path.exists():
            raise HTTPException(404, "预览还没生成")
        return FileResponse(manager.session.png_path, media_type="image/png")

    @app.get("/api/fonts")
    def fonts():
        import subprocess

        try:
            out = subprocess.run(
                ["fc-list", "--format", "%{family}\n"],
                capture_output=True, text=True, timeout=10,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            return {"families": []}
        families = sorted({
            family.strip()
            for line in out.splitlines()
            for family in line.split(",")
            if family.strip()
        })
        return {"families": families}

    @app.post("/api/switch")
    def switch(body: SwitchBody):
        try:
            manager.switch(body.place, body.paper, force=body.force)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return state_payload()

    @app.post("/api/preview")
    def preview(body: PreviewBody):
        ctx = manager.ctx
        if body.base_rev != ctx.session.rev:
            raise HTTPException(409, "预览版本已过期，请重新加载")
        patches = [p.model_dump() for p in body.patches]
        t0 = time.perf_counter()
        try:
            new_raw = apply_patches(ctx.docs.raw, patches) if patches else ctx.docs.raw
            paths = [str(item["path"]) for item in patches]
            theme_changed = any(path.startswith("/theme/") for path in paths)
            display_changed = any(path.startswith("/display/") for path in paths)
            map_display_keys = (
                "/amap_pois", "/amap_labels", "/amap_poi_levels", "/amap_poi_categories",
                "/pois", "/transit", "/transit_stations", "/transit_lines",
                "/rail", "/rail_lines", "/rail_stations", "/icon_style",
            )
            map_display_changed = display_changed and any(
                key in path for path in paths for key in map_display_keys
            )
            map_theme_changed = theme_changed and any(
                key in path for path in paths for key in map_display_keys
            )
            palette_changed = theme_changed and any("/palette/" in path for path in paths)
            if palette_changed or map_display_changed or map_theme_changed:
                if display_changed:
                    ir = manager.rebuild_display(new_raw)
                else:
                    ir = manager.rebuild_ir(_active_palette(new_raw), new_raw)
                cfg = ir.setdefault("meta", {}).setdefault("config", {})
                cfg["layout_content"] = new_raw["layout"]
                cfg["card_content"] = new_raw["card"]
                cfg["footer_content"] = new_raw["footer"]
                cfg["legend_content"] = rewrite_legend_for_config(new_raw["legend"], cfg)
                display = manager.display_for_raw(new_raw)
                cfg["display"] = display
                result = ctx.session.rebuild(ir)
            else:
                result = ctx.session.update(new_raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        ctx.docs.raw = new_raw
        for item in patches:
            ctx.pending[item["path"]] = item["value"]
        return {
            **result,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "docs": ctx.docs.raw,
            "pending": ctx.pending,
            "palette": effective_palette(),
            "icon_style": _active_profile().icon_style if _active_profile() else "auto",
            "legend_hidden": _active_profile().legend_hidden if _active_profile() else [],
            "layer_options": layer_options(),
            "legend_conflicts": legend_conflicts(
                ctx.docs.raw.get("legend") or {},
                {ctx.paper: (ctx.session.ir.get("meta", {}).get("config", {}).get("display") or {})},
                _active_profile().legend_hidden if _active_profile() else [],
            ),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/restore")
    def restore(body: RestoreBody):
        ctx = manager.ctx
        if body.base_rev != ctx.session.rev:
            raise HTTPException(409, "预览版本已过期，请重新加载")
        t0 = time.perf_counter()
        try:
            new_raw = copy.deepcopy(body.docs)
            validate_docs(new_raw)
            theme_changed = new_raw.get("theme") != ctx.docs.raw.get("theme")
            if theme_changed:
                ir = manager.rebuild_ir(new_raw["theme"].get("palette", {}))
                cfg = ir.setdefault("meta", {}).setdefault("config", {})
                cfg["layout_content"] = new_raw["layout"]
                cfg["card_content"] = new_raw["card"]
                cfg["footer_content"] = new_raw["footer"]
                cfg["legend_content"] = rewrite_legend_for_config(new_raw["legend"], cfg)
                result = ctx.session.rebuild(ir)
            else:
                result = ctx.session.update(new_raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        ctx.docs.raw = new_raw
        ctx.pending.clear()
        ctx.pending.update(diff_docs(ctx.docs.raw, ctx.saved))
        return {
            **result,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "docs": ctx.docs.raw,
            "pending": ctx.pending,
            "palette": effective_palette(),
            "icon_style": _active_profile().icon_style if _active_profile() else "auto",
            "legend_hidden": _active_profile().legend_hidden if _active_profile() else [],
            "layer_options": layer_options(),
            "legend_conflicts": legend_conflicts(
                ctx.docs.raw.get("legend") or {},
                {ctx.paper: (ctx.session.ir.get("meta", {}).get("config", {}).get("display") or {})},
                _active_profile().legend_hidden if _active_profile() else [],
            ),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/theme")
    def switch_theme(body: ThemeBody):
        t0 = time.perf_counter()
        try:
            result = manager.switch_theme(body.theme)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        ctx = manager.ctx
        ctx.pending = diff_docs(ctx.docs.raw, ctx.saved)
        return {
            **state_payload(),
            "rev": result["rev"],
            "boxes": result["boxes"],
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/apply_labels")
    def apply_labels():
        ctx = manager.ctx
        t0 = time.perf_counter()
        try:
            ir = manager.rebuild_labels(ctx.docs.raw["labels"])
            cfg = ir.setdefault("meta", {}).setdefault("config", {})
            cfg["layout_content"] = ctx.docs.raw["layout"]
            cfg["card_content"] = ctx.docs.raw["card"]
            cfg["footer_content"] = ctx.docs.raw["footer"]
            cfg["legend_content"] = rewrite_legend_for_config(ctx.docs.raw["legend"], cfg)
            result = ctx.session.rebuild(ir)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        return {
            **state_payload(),
            "rev": result["rev"],
            "boxes": result["boxes"],
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/save")
    def save(body: SaveBody):
        ctx = manager.ctx
        if not ctx.pending:
            return {"changes": [], "docs": ctx.docs.raw}
        patches = [{"path": k, "value": v} for k, v in ctx.pending.items()]
        labels_changed = any(k.startswith("/labels/") for k in ctx.pending)
        try:
            changes = save_patches(ctx.docs, patches)
            fresh = load_docs(ctx.place)
            ctx.docs.raw = fresh.raw
            manager.ensure_theme_doc(ctx.docs)
            ctx.saved = copy.deepcopy(ctx.docs.raw)
            ctx.pending.clear()
            if labels_changed:
                ir = manager.rebuild_labels(ctx.docs.raw["labels"])
                cfg = ir.setdefault("meta", {}).setdefault("config", {})
                cfg["layout_content"] = ctx.docs.raw["layout"]
                cfg["card_content"] = ctx.docs.raw["card"]
                cfg["footer_content"] = ctx.docs.raw["footer"]
                cfg["legend_content"] = rewrite_legend_for_config(ctx.docs.raw["legend"], cfg)
                result = ctx.session.rebuild(ir)
            else:
                result = ctx.session.update(ctx.docs.raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        return {
            "changes": changes, "docs": ctx.docs.raw, "pending": ctx.pending,
            "rev": result["rev"], "boxes": result["boxes"],
            "palette": effective_palette(),
            "icon_style": _active_profile().icon_style if _active_profile() else "auto",
            "legend_hidden": _active_profile().legend_hidden if _active_profile() else [],
            "layer_options": layer_options(),
            "legend_conflicts": legend_conflicts(
                ctx.docs.raw.get("legend") or {},
                {ctx.paper: (ctx.session.ir.get("meta", {}).get("config", {}).get("display") or {})},
                _active_profile().legend_hidden if _active_profile() else [],
            ),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/export")
    def export(body: ExportBody | None = None):
        if manager.ctx.pending:
            raise HTTPException(409, "有未保存改动，请先保存到 YAML")
        try:
            return manager.export_pdf(draft=bool(body and body.draft))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/reload")
    def reload_docs():
        ctx = manager.ctx
        had_theme = any(path.startswith("/theme/") for path in ctx.pending)
        had_labels = any(path.startswith("/labels/") for path in ctx.pending)
        fresh = load_docs(ctx.place)
        ctx.docs.raw = fresh.raw
        manager.ensure_theme_doc(ctx.docs)
        ctx.saved = copy.deepcopy(ctx.docs.raw)
        ctx.pending.clear()
        if had_labels:
            ir = manager.rebuild_labels(ctx.docs.raw["labels"])
            cfg = ir.setdefault("meta", {}).setdefault("config", {})
            cfg["layout_content"] = ctx.docs.raw["layout"]
            cfg["card_content"] = ctx.docs.raw["card"]
            cfg["footer_content"] = ctx.docs.raw["footer"]
            cfg["legend_content"] = rewrite_legend_for_config(ctx.docs.raw["legend"], cfg)
            result = ctx.session.rebuild(ir)
        elif had_theme:
            ir = manager.rebuild_ir(_active_palette(ctx.docs.raw))
            cfg = ir.setdefault("meta", {}).setdefault("config", {})
            cfg["layout_content"] = ctx.docs.raw["layout"]
            cfg["card_content"] = ctx.docs.raw["card"]
            cfg["footer_content"] = ctx.docs.raw["footer"]
            cfg["legend_content"] = rewrite_legend_for_config(ctx.docs.raw["legend"], cfg)
            result = ctx.session.rebuild(ir)
        else:
            result = ctx.session.update(ctx.docs.raw)
        return {
            **result, "docs": ctx.docs.raw, "pending": ctx.pending,
            "palette": effective_palette(),
            "icon_style": _active_profile().icon_style if _active_profile() else "auto",
            "legend_hidden": _active_profile().legend_hidden if _active_profile() else [],
            "layer_options": layer_options(),
            "legend_conflicts": legend_conflicts(
                ctx.docs.raw.get("legend") or {},
                {ctx.paper: (ctx.session.ir.get("meta", {}).get("config", {}).get("display") or {})},
                _active_profile().legend_hidden if _active_profile() else [],
            ),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.on_event("shutdown")
    def _shutdown():
        manager.close()

    return app
