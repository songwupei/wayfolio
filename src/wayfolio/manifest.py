"""扫描 `out/`，生成多地点、多 edition 的产物清单。

优先级：
1. 先读各 `paper/` 下的 `build-report-*.yaml`，里面有 pages / dpi / theme /
   verify / 耗时，是 edition 构建的权威记录；
2. 报告里没有的 PDF（历史产物、手动单版构建）按文件名推断 basemap / theme /
   dpi / lang / labels；
3. 每个地点写一份 `out/<Place>/manifest.yaml`，`out/manifest.yaml` 只做地点索引。

这样 `scripts/build_one.sh` 的单版构建和多地点 edition 构建都能被索引。
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pymupdf
import yaml

DEFAULTS = {
    "route": "amap",
    "style": "config/style_paper_b.yaml",
    "labels": "default",
    "lang": "zh",
    "dpi": 150,
}
PAPERS = ("a0", "a3", "a4")
SKIP_DIRS = {"archive", "_preview", "regression"}
BASEMAPS = ("amap-en", "amap", "osm-full", "osm-hot", "osm", "vector")
DPI_RE = re.compile(r"_(?P<dpi>\d+)dpi$")


def infer_output(path: Path) -> dict:
    """从文件名推断一份 PDF 的产物属性。"""
    stem = Path(path).stem
    basemap_only = stem.endswith("_basemap")
    if basemap_only:
        stem = stem[: -len("_basemap")]
    labels = "default"
    if stem.endswith("-all") or stem.endswith("_all"):
        labels = "all"
        stem = stem[: -4]
    lang = "zh"
    if stem.endswith("_en"):
        lang = "en"
        stem = stem[: -3]
    dpi = DEFAULTS["dpi"]
    match = DPI_RE.search(stem)
    if match:
        dpi = int(match.group("dpi"))
        stem = stem[: match.start()]

    basemap = next((name for name in BASEMAPS if stem == name or stem.startswith(name + "_")), "unknown")
    theme = None
    if basemap == "vector" and stem != "vector":
        theme = stem[len("vector_"):] or None
    if basemap == "amap-en":
        lang = "en"

    return {
        "basemap": basemap,
        "lang": lang,
        "labels": labels,
        "dpi": dpi,
        "theme": theme,
        "basemap_only": basemap_only,
    }


def _pdf_meta(path: Path) -> tuple[int, float]:
    try:
        with pymupdf.open(path) as doc:
            pages = doc.page_count
    except Exception:  # pragma: no cover - 坏 PDF 不让清单失败
        pages = 0
    return pages, round(path.stat().st_size / 1024 / 1024, 1)


def _place_root(out_root: Path, place_rel: Path) -> Path:
    return out_root / place_rel


def load_reports(out_root: Path, place_rel: Path) -> dict[str, dict]:
    """读该地点所有 paper 目录下的 build-report-*.yaml，按 PDF 相对 out 的路径索引。"""
    found: dict[str, dict] = {}
    out_resolved = out_root.resolve()
    repo_root = out_root.parent
    place_dir = _place_root(out_root, place_rel)
    for paper in PAPERS:
        pdir = place_dir / paper
        if not pdir.is_dir():
            continue
        for report_path in sorted(pdir.glob("build-report-*.yaml")):
            try:
                report = yaml.safe_load(report_path.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:  # pragma: no cover
                continue
            for item in report.get("items") or []:
                pdf = item.get("pdf")
                if not pdf:
                    continue
                candidate = Path(pdf)
                if not candidate.is_absolute():
                    candidate = repo_root / candidate
                try:
                    rel = candidate.resolve().relative_to(out_resolved)
                except ValueError:
                    continue
                found[str(rel)] = {**item, "report": report_path.name}
    return found


def scan_place(out_root: Path, place_rel: Path) -> list[dict]:
    """扫一个地点目录，返回所有 PDF 条目（报告优先，文件名兜底）。"""
    place_dir = _place_root(out_root, place_rel)
    reports = load_reports(out_root, place_rel)
    outputs: list[dict] = []
    for path in sorted(place_dir.rglob("*.pdf")):
        rel = path.relative_to(out_root)
        if SKIP_DIRS & set(rel.parts):
            continue
        paper = next((part for part in rel.parts if part in PAPERS), None)
        if paper is None:
            continue
        report = reports.get(str(rel))
        pages, size_mb = _pdf_meta(path)
        entry = {
            "path": str(rel),
            "paper": paper,
            **infer_output(path),
            "pages": report.get("pages", pages) if report else pages,
            "size_mb": report.get("size_mb", size_mb) if report else size_mb,
            "modified": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
        }
        if report:
            # 构建报告是 edition 的权威记录；文件名推断只补报告里没有的字段。
            for key in ("basemap", "dpi", "theme", "lang", "labels"):
                if report.get(key) is not None:
                    entry[key] = report[key]
            for key in ("verify", "status", "duration_s"):
                if report.get(key) is not None:
                    entry[key] = report[key]
            entry["source"] = report.get("report")
        else:
            entry["source"] = "filename"
        outputs.append(entry)
    outputs.sort(key=lambda item: (item["paper"], item["path"]))
    return outputs


def discover_places(out_root: Path) -> dict[str, Path]:
    """out/ 下真正有 PDF 的地点目录（相对路径字符串 → 绝对路径）。"""
    places: dict[str, Path] = {}
    for path in sorted(out_root.rglob("*.pdf")):
        rel = path.relative_to(out_root)
        if SKIP_DIRS & set(rel.parts):
            continue
        paper_index = next((i for i, part in enumerate(rel.parts) if part in PAPERS), None)
        if paper_index is None or paper_index == 0:
            continue
        place_rel = Path(*rel.parts[:paper_index])
        places[str(place_rel)] = out_root / place_rel
    return places


def place_id_for(rel: Path) -> str:
    return "/".join(part.lower() for part in rel.parts)


def load_place_meta(place_id: str) -> dict:
    """从地点注册表取 name / data dir；取不到就返回空。"""
    try:
        from .paths import ROOT
        from .place import resolve_place

        place = resolve_place(place_id)
        try:
            place_dir = str(Path(place.dir).resolve().relative_to(ROOT.resolve()))
        except ValueError:
            place_dir = str(place.dir)
        return {"name": place.name, "place_dir": place_dir}
    except Exception:
        return {}


def build_manifests(out_root: Path, place_meta: dict | None = None) -> dict:
    """写每个地点的 manifest.yaml 与全局 out/manifest.yaml，返回全局索引。"""
    out_root = Path(out_root)
    root = out_root.parent
    place_meta = place_meta or {}
    defaults = dict(DEFAULTS)
    if (root / "config/outputs.yaml").exists():
        try:
            cfg = yaml.safe_load((root / "config/outputs.yaml").read_text(encoding="utf-8")) or {}
            defaults.update(cfg.get("defaults") or {})
        except yaml.YAMLError:  # pragma: no cover
            pass

    index: dict[str, dict] = {}
    for place_rel_str in discover_places(out_root):
        place_rel = Path(place_rel_str)
        place_id = place_id_for(place_rel)
        outputs = scan_place(out_root, place_rel)
        if not outputs:
            continue
        meta = place_meta.get(place_id) or load_place_meta(place_id)
        manifest = {
            "version": 1,
            "place": place_id,
            "name": meta.get("name", place_id),
            "place_dir": meta.get("place_dir"),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "defaults": defaults,
            "outputs": outputs,
        }
        (out_root / place_rel / "manifest.yaml").write_text(
            yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        index[place_id] = {
            "name": meta.get("name", place_id),
            "dir": str(place_rel),
            "manifest": str(place_rel / "manifest.yaml"),
            "outputs": len(outputs),
            "papers": sorted({item["paper"] for item in outputs}),
        }

    global_manifest = {
        "version": 2,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "places": index,
    }
    (out_root / "manifest.yaml").write_text(
        yaml.safe_dump(global_manifest, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return global_manifest
