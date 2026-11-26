"""编辑器 HTTP API。"""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..place import Place
from ..theme import PALETTE_KEYS
from .patch import Docs, apply_patches, diff_docs, load_docs, save_patches
from .schema import validate_docs
from .preview import PreviewSession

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


def create_app(
    *,
    place: Place,
    paper: str,
    session: PreviewSession,
    docs: Docs,
    rebuild_ir=None,
    export_pdf=None,
) -> FastAPI:
    app = FastAPI(title="wayfolio editor", docs_url=None, redoc_url=None)
    pending: dict[str, Any] = {}
    saved_docs = copy.deepcopy(docs.raw)

    def effective_palette() -> dict[str, str]:
        cfg = session.ir.get("meta", {}).get("config", {})
        palette = cfg.get("style", {}).get("palette", {})
        return {key: palette[key] for key in PALETTE_KEYS if key in palette}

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
        st = session.state()
        return {
            "place": place.id,
            "paper": paper,
            "docs": docs.raw,
            "boxes": st["boxes"],
            "rev": st["rev"],
            "pending": pending,
            "palette": effective_palette(),
            "png": f"/api/page.png?rev={st['rev']}",
        }

    @app.get("/api/page.png")
    def page_png():
        if not session.png_path.exists():
            raise HTTPException(404, "预览还没生成")
        return FileResponse(session.png_path, media_type="image/png")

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

    @app.post("/api/preview")
    def preview(body: PreviewBody):
        if body.base_rev != session.rev:
            raise HTTPException(409, "预览版本已过期，请重新加载")
        patches = [p.model_dump() for p in body.patches]
        t0 = time.perf_counter()
        try:
            new_raw = apply_patches(docs.raw, patches) if patches else docs.raw
            theme_changed = any(str(item["path"]).startswith("/theme/") for item in patches)
            if theme_changed:
                if rebuild_ir is None:
                    raise ValueError("当前会话不支持配色预览")
                ir = rebuild_ir(new_raw["theme"].get("palette", {}))
                cfg = ir.setdefault("meta", {}).setdefault("config", {})
                cfg["layout_content"] = new_raw["layout"]
                cfg["card_content"] = new_raw["card"]
                cfg["footer_content"] = new_raw["footer"]
                cfg["legend_content"] = new_raw["legend"]
                result = session.rebuild(ir)
            else:
                result = session.update(new_raw)
        except Exception as exc:  # noqa: BLE001 - 返回给前端展示
            raise HTTPException(422, str(exc)) from exc
        docs.raw = new_raw
        for item in patches:
            pending[item["path"]] = item["value"]
        return {
            **result,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "docs": docs.raw,
            "pending": pending,
            "palette": effective_palette(),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/restore")
    def restore(body: RestoreBody):
        nonlocal saved_docs
        if body.base_rev != session.rev:
            raise HTTPException(409, "预览版本已过期，请重新加载")
        t0 = time.perf_counter()
        try:
            new_raw = copy.deepcopy(body.docs)
            validate_docs(new_raw)
            theme_changed = new_raw.get("theme") != docs.raw.get("theme")
            if theme_changed:
                if rebuild_ir is None:
                    raise ValueError("当前会话不支持配色回退")
                ir = rebuild_ir(new_raw["theme"].get("palette", {}))
                cfg = ir.setdefault("meta", {}).setdefault("config", {})
                cfg["layout_content"] = new_raw["layout"]
                cfg["card_content"] = new_raw["card"]
                cfg["footer_content"] = new_raw["footer"]
                cfg["legend_content"] = new_raw["legend"]
                result = session.rebuild(ir)
            else:
                result = session.update(new_raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        docs.raw = new_raw
        pending.clear()
        pending.update(diff_docs(docs.raw, saved_docs))
        return {
            **result,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "docs": docs.raw,
            "pending": pending,
            "palette": effective_palette(),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/save")
    def save(body: SaveBody):
        nonlocal saved_docs
        if not pending:
            return {"changes": [], "docs": docs.raw}
        patches = [{"path": k, "value": v} for k, v in pending.items()]
        try:
            changes = save_patches(docs, patches)
            fresh = load_docs(place)
            docs.raw = fresh.raw
            saved_docs = copy.deepcopy(docs.raw)
            pending.clear()
            result = session.update(docs.raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        return {
            "changes": changes, "docs": docs.raw, "pending": pending,
            "rev": result["rev"], "boxes": result["boxes"],
            "palette": effective_palette(),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/export")
    def export():
        if pending:
            raise HTTPException(409, "有未保存改动，请先保存到 YAML")
        if export_pdf is None:
            raise HTTPException(400, "当前会话不支持导出")
        try:
            return export_pdf()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc

    @app.post("/api/reload")
    def reload_docs():
        nonlocal saved_docs
        had_theme = any(path.startswith("/theme/") for path in pending)
        fresh = load_docs(place)
        docs.raw = fresh.raw
        saved_docs = copy.deepcopy(docs.raw)
        pending.clear()
        if had_theme and rebuild_ir is not None:
            ir = rebuild_ir(docs.raw["theme"].get("palette", {}))
            cfg = ir.setdefault("meta", {}).setdefault("config", {})
            cfg["layout_content"] = docs.raw["layout"]
            cfg["card_content"] = docs.raw["card"]
            cfg["footer_content"] = docs.raw["footer"]
            cfg["legend_content"] = docs.raw["legend"]
            result = session.rebuild(ir)
        else:
            result = session.update(docs.raw)
        return {
            **result, "docs": docs.raw, "pending": pending,
            "palette": effective_palette(),
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.on_event("shutdown")
    def _shutdown():
        session.close()

    return app
