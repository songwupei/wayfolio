"""YAML 读写：预览用普通 dict，保存用 ruamel round-trip 保留注释。"""

from __future__ import annotations

import copy
import difflib
import io
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from ruamel.yaml import YAML

from ..place import Place
from .schema import check_patch_path, set_path, validate_docs

ROOT_KEYS = {
    "layout": None,
    "card": "card",
    "footer": "footer",
    "legend": "legend",
    "theme": None,
    "labels": None,
    "display": None,
}


@dataclass
class Docs:
    place: Place
    raw: dict[str, dict]
    files: dict[str, Path]


def _read(path: Path, root: str | None) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if root:
        data = data.get(root, {}) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} 顶层不是映射")
    return data


def load_docs(place: Place) -> Docs:
    files = {
        "layout": place.layout,
        "card": place.card,
        "footer": place.footer,
        "legend": place.legend,
        "theme": place.theme_override,
        "labels": place.labels_override,
        "display": place.display,
    }
    raw = {}
    for name, path in files.items():
        if not path.exists() and name == "theme":
            raw[name] = {"version": 3, "active": None, "profiles": {}}
        elif not path.exists() and name == "labels":
            raw[name] = {"version": 1, "labels": {}, "poi_labels": {}, "roads": [], "transit": []}
        elif not path.exists() and name == "display":
            raw[name] = {"version": 1, "display": {"a3": {}, "a0": {}}}
        else:
            raw[name] = _read(path, ROOT_KEYS[name])
    theme = raw.get("theme") or {}
    if int(theme.get("version", 1)) < 3 or "profiles" not in theme:
        active = theme.get("theme") or theme.get("active")
        palette = theme.get("palette") or {}
        profiles = {}
        if active:
            profiles[str(active)] = {
                "palette": palette,
                "display": {},
                "legend_hidden": [],
            }
        raw["theme"] = {"version": 3, "active": active, "profiles": profiles}
    validate_docs(raw)
    return Docs(place=place, raw=raw, files=files)


def apply_patches(raw: dict[str, dict], patches: list[dict]) -> dict[str, dict]:
    """把 patch 应用到副本；返回新文档并做整体校验。"""
    out = copy.deepcopy(raw)
    for item in patches:
        path = str(item.get("path", ""))
        doc, parts = check_patch_path(path)
        set_path(out[doc], parts, item.get("value"))
    validate_docs(out)
    return out


def diff_docs(current: dict[str, dict], saved: dict[str, dict]) -> dict[str, Any]:
    """把当前文档相对已保存基线的差异展开成 patch（供撤销/重做后计算 pending）。"""
    out: dict[str, Any] = {}

    def walk(cur, base, prefix: str) -> None:
        if isinstance(cur, dict) and isinstance(base, dict):
            for key, value in cur.items():
                path = f"{prefix}/{key}"
                if key not in base:
                    out[path] = copy.deepcopy(value)
                else:
                    walk(value, base[key], path)
        elif cur != base:
            out[prefix] = copy.deepcopy(cur)

    for namespace, value in current.items():
        walk(value, saved.get(namespace, {}), f"/{namespace}")
    return out


def _ruamel():
    ry = YAML()
    ry.preserve_quotes = True
    ry.width = 4096
    return ry


def _atomically_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".editor-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def save_patches(docs: Docs, patches: list[dict]) -> list[dict]:
    """按命名空间写回 YAML；返回每个文件的 diff。"""
    apply_patches(docs.raw, patches)  # 只做校验
    grouped: dict[str, list[dict]] = {}
    for item in patches:
        doc, _ = check_patch_path(str(item.get("path", "")))
        grouped.setdefault(doc, []).append(item)

    ry = _ruamel()
    changes = []
    for doc, items in grouped.items():
        path = docs.files[doc]
        if path.exists():
            before = path.read_text(encoding="utf-8")
            data = ry.load(before)
        elif doc == "theme":
            before = ""
            data = ry.load("version: 1\npalette: {}\n")
        elif doc == "labels":
            before = ""
            data = ry.load("version: 1\nlabels: {}\npoi_labels: {}\nroads: []\ntransit: []\n")
        elif doc == "display":
            before = ""
            data = ry.load("version: 1\ndisplay:\n  a3: {}\n  a0: {}\n")
        else:
            raise FileNotFoundError(path)
        root = ROOT_KEYS[doc]
        container = data[root] if root else data
        for item in items:
            _, parts = check_patch_path(str(item["path"]))
            set_path(container, parts, item["value"])
        stream = io.StringIO()
        ry.dump(data, stream)
        after = stream.getvalue()
        if after == before:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        _atomically_write(path, after)
        diff = "\n".join(
            difflib.unified_diff(
                before.splitlines(), after.splitlines(),
                fromfile=str(path), tofile=str(path), lineterm="", n=2,
            )
        )
        changes.append({"file": str(path), "diff": diff})
    return changes
