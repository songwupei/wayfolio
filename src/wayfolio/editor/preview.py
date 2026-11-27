"""常驻 typst watch 预览会话：patch IR → 重编 → 栅格化 → 取盒。"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pymupdf

from ..place import Place
from ..display import load_display
from ..legend_mask import apply_hidden
from ..theme_profiles import theme_profiles_from_doc
from .boxes import extract_boxes

ROOT = Path(__file__).resolve().parents[3]


def content_texts(docs: dict) -> dict[str, list[str]]:
    """从卡片/图例文档里取需要参与溢出检测的文字。"""
    card = []
    for key in ("title", "subtitle", "coordinates", "brand", "notes"):
        item = (docs.get("card") or {}).get(key) or {}
        if item.get("show", True) and item.get("text"):
            card.append(str(item["text"]))
    lg = docs.get("legend") or {}
    legend = []
    if lg.get("show", True):
        if lg.get("title"):
            legend.append(str(lg["title"]))
        for section in ("levels", "categories", "transit"):
            block = lg.get(section) or {}
            if block.get("show", True):
                if block.get("title"):
                    legend.append(str(block["title"]))
                for item in block.get("items") or []:
                    if item.get("show", True) and item.get("label"):
                        legend.append(str(item["label"]))
        grid = lg.get("grid") or {}
        if grid.get("show"):
            legend.append(str(grid.get("label", "网格格线")))
        boundary = lg.get("boundary") or {}
        if boundary.get("show"):
            legend.append(str(boundary.get("label", "公园边界")))
    return {"card": card, "legend": legend}


def template_for(paper: str) -> str:
    if paper.lower() == "a3":
        return "/typst/poster_a3.typ"
    if paper.lower() == "a0":
        return "/typst/poster.typ"
    raise ValueError("编辑器目前只支持 A3 / A0")


class PreviewSession:
    def __init__(self, place: Place, paper: str, ir: dict, dpi: int = 150, footer_text=None, texts=None):
        self.place = place
        self.paper = paper.lower()
        self.ir = copy.deepcopy(ir)
        self.dpi = dpi
        paper_cfg = self.ir.get("meta", {}).get("config", {}).get("paper", {}) or {}
        margins = paper_cfg.get("margins_mm", {}) or {}
        self.margin_mm = float(margins.get("inside", 15.0))
        self.raster_dpi = 110 if self.paper == "a3" else 70
        self.footer_text = list(footer_text or [])
        self.texts = dict(texts or {"card": [], "legend": []})
        self._lock = threading.Lock()
        self._rev = 0
        self._log = None
        self._proc: subprocess.Popen | None = None

        slug = place.id.replace("/", "_")
        self.dir = ROOT / "cache" / "editor" / slug / self.paper
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ir_path = self.dir / "ir.json"
        self.rev_path = self.dir / "rev.txt"
        self.pdf_path = self.dir / "preview.pdf"
        self.png_path = self.dir / "preview.png"
        self.log_path = self.dir / "watch.log"
        self.wrapper = self.dir / "preview.typ"
        self._write_wrapper()

        self._write_ir()
        self.rev_path.write_text("0", encoding="utf-8")
        self._start_watch()
        self._wait_initial()
        self._wait_pdf_ready()
        self._raster()

    # ---------- 文件 ----------

    def _write_wrapper(self) -> None:
        rel_rev = self.rev_path.relative_to(ROOT).as_posix()
        self.wrapper.write_text(
            f'#let _rev = read("/{rel_rev}")\n'
            f'#include "{template_for(self.paper)}"\n',
            encoding="utf-8",
        )

    def _write_ir(self) -> None:
        tmp = self.ir_path.with_name("ir.json.tmp")
        tmp.write_text(json.dumps(self.ir, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.ir_path)

    def _ir_input(self) -> str:
        return self.ir_path.relative_to(ROOT).as_posix()

    # ---------- 进程 ----------

    def _start_watch(self) -> None:
        typst = shutil.which("typst")
        if not typst:
            raise RuntimeError("找不到 typst")
        if self.pdf_path.exists():
            self.pdf_path.unlink()
        self._log = self.log_path.open("wb")
        cmd = [
            typst, "watch", self.wrapper.relative_to(ROOT).as_posix(),
            self.pdf_path.relative_to(ROOT).as_posix(),
            "--input", f"ir_path={self._ir_input()}", "--root", ".",
        ]
        self._proc = subprocess.Popen(
            cmd, cwd=ROOT, stdout=self._log, stderr=subprocess.STDOUT
        )

    def _log_tail(self, limit: int = 4000) -> str:
        try:
            data = self.log_path.read_bytes()[-limit:]
            return data.decode("utf-8", "replace")
        except OSError:
            return ""

    def _check_alive(self) -> None:
        if self._proc is not None and self._proc.poll() is not None:
            raise RuntimeError("typst watch 已退出：\n" + self._log_tail())

    def ensure_alive(self) -> None:
        """watch 进程意外退出时，用当前 IR 重新拉起并重建预览。"""
        if self._proc is not None and self._proc.poll() is None:
            return
        self._stop_watch()
        self._write_ir()
        self._start_watch()
        self._wait_initial()
        self._wait_pdf_ready()
        self._raster()

    def _wait_pdf_ready(self, timeout: float = 5.0) -> None:
        """等 PDF 写完且能被 PyMuPDF 打开，避免读到半截文件。"""
        deadline = time.time() + timeout
        last_size = -1
        stable = 0
        while time.time() < deadline:
            try:
                size = self.pdf_path.stat().st_size
            except FileNotFoundError:
                size = 0
            stable = stable + 1 if size and size == last_size else 0
            last_size = size
            if stable >= 2:
                try:
                    doc = pymupdf.open(self.pdf_path)
                    if len(doc) > 0:
                        return
                except Exception:  # noqa: BLE001 - 文件还在写
                    pass
            time.sleep(0.02)
        raise RuntimeError("预览 PDF 未就绪：\n" + self._log_tail())

    def _wait_initial(self, timeout: float = 120.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            self._check_alive()
            if self.pdf_path.exists() and self.pdf_path.stat().st_size > 0:
                return
            time.sleep(0.05)
        raise RuntimeError("typst watch 首次编译超时：\n" + self._log_tail())

    def _wait_recompile(self, old_mtime: int, timeout: float = 20.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            self._check_alive()
            try:
                mtime = self.pdf_path.stat().st_mtime_ns
            except FileNotFoundError:
                mtime = 0
            if mtime and mtime != old_mtime:
                return
            time.sleep(0.005)
        raise RuntimeError("typst watch 重编超时：\n" + self._log_tail())

    # ---------- 预览 ----------

    def update(self, docs: dict[str, dict]) -> dict:
        with self._lock:
            self.ensure_alive()
            self.footer_text = list(docs.get("footer", {}).get("lines", []))
            self.texts = content_texts(docs)
            t0 = time.perf_counter()
            cfg = self.ir.setdefault("meta", {}).setdefault("config", {})
            cfg["layout_content"] = copy.deepcopy(docs["layout"])
            cfg["card_content"] = copy.deepcopy(docs["card"])
            cfg["footer_content"] = copy.deepcopy(docs["footer"])
            profiles = theme_profiles_from_doc(docs.get("theme") or {})
            profile = profiles.profile()
            from ..icons import rewrite_legend_for_config

            cfg["legend_content"] = rewrite_legend_for_config(
                apply_hidden(docs["legend"], profile.legend_hidden if profile else []),
                cfg,
            )
            display = load_display(self.place.display, self.paper)
            display.update(
                (docs.get("display", {}).get("display", {}) or {}).get(self.paper, {}) or {}
            )
            profiles = theme_profiles_from_doc(docs.get("theme") or {})
            profile = profiles.profile()
            if profile is not None:
                display.update(profile.display.get(self.paper, {}) or {})
            cfg["display"] = display
            self._write_ir()

            old_mtime = self.pdf_path.stat().st_mtime_ns if self.pdf_path.exists() else 0
            self._rev += 1
            self.rev_path.write_text(str(self._rev), encoding="utf-8")
            t_wait = time.perf_counter()
            self._wait_recompile(old_mtime)
            self._wait_pdf_ready()
            t_raster = time.perf_counter()
            self._raster()
            t_boxes = time.perf_counter()
            boxes = extract_boxes(self.pdf_path, self.margin_mm, self.footer_text, self.texts)
            return {
                "rev": self._rev,
                "boxes": boxes,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "debug": {
                    "wait_ms": round((t_raster - t_wait) * 1000, 1),
                    "raster_ms": round((t_boxes - t_raster) * 1000, 1),
                    "boxes_ms": round((time.perf_counter() - t_boxes) * 1000, 1),
                },
            }

    def _raster(self, dpi: int | None = None) -> None:
        doc = pymupdf.open(self.pdf_path)
        pix = doc[0].get_pixmap(dpi=dpi or self.raster_dpi)
        pix.save(self.png_path)

    @property
    def rev(self) -> int:
        return self._rev

    def rebuild(self, ir: dict) -> dict:
        """用新的基础 IR（如配色变化触发底图重绘）重启 watch。"""
        with self._lock:
            t0 = time.perf_counter()
            self._stop_watch()
            self.ir = copy.deepcopy(ir)
            self._write_ir()
            self._start_watch()
            self._wait_initial()
            self._wait_pdf_ready()
            self._raster()
            self._rev += 1
            boxes = extract_boxes(self.pdf_path, self.margin_mm, self.footer_text, self.texts)
            return {
                "rev": self._rev,
                "boxes": boxes,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

    def state(self) -> dict:
        self.ensure_alive()
        if not self.pdf_path.exists():
            self._wait_initial()
        if not self.png_path.exists():
            self._raster()
        boxes = extract_boxes(self.pdf_path, self.margin_mm, self.footer_text, self.texts)
        return {"rev": self._rev, "boxes": boxes}

    def _stop_watch(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        if self._log is not None:
            self._log.close()
            self._log = None

    def close(self) -> None:
        self._stop_watch()
