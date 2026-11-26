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
    }
    raw = {name: _read(path, ROOT_KEYS[name]) for name, path in files.items()}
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
        before = path.read_text(encoding="utf-8")
        data = ry.load(before)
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
        _atomically_write(path, after)
        diff = "\n".join(
            difflib.unified_diff(
                before.splitlines(), after.splitlines(),
                fromfile=str(path), tofile=str(path), lineterm="", n=2,
            )
        )
        changes.append({"file": str(path), "diff": diff})
    return changes
