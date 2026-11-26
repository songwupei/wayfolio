"""编辑器 HTTP API。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..place import Place
from .patch import Docs, apply_patches, load_docs, save_patches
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


def create_app(
    *,
    place: Place,
    paper: str,
    session: PreviewSession,
    docs: Docs,
) -> FastAPI:
    app = FastAPI(title="wayfolio editor", docs_url=None, redoc_url=None)
    pending: dict[str, Any] = {}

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
        try:
            if patches:
                docs.raw = apply_patches(docs.raw, patches)
                for item in patches:
                    pending[item["path"]] = item["value"]
            result = session.update(docs.raw)
        except Exception as exc:  # noqa: BLE001 - 返回给前端展示
            raise HTTPException(422, str(exc)) from exc
        return {
            **result,
            "docs": docs.raw,
            "pending": pending,
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/save")
    def save(body: SaveBody):
        if not pending:
            return {"changes": [], "docs": docs.raw}
        patches = [{"path": k, "value": v} for k, v in pending.items()]
        try:
            changes = save_patches(docs, patches)
            fresh = load_docs(place)
            docs.raw = fresh.raw
            pending.clear()
            result = session.update(docs.raw)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, str(exc)) from exc
        return {
            "changes": changes, "docs": docs.raw, "pending": pending,
            "rev": result["rev"], "boxes": result["boxes"],
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.post("/api/reload")
    def reload_docs():
        fresh = load_docs(place)
        docs.raw = fresh.raw
        pending.clear()
        result = session.update(docs.raw)
        return {
            **result, "docs": docs.raw, "pending": pending,
            "png": f"/api/page.png?rev={result['rev']}",
        }

    @app.on_event("shutdown")
    def _shutdown():
        session.close()

    return app
