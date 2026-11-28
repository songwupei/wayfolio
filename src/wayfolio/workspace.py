"""用户工作区：从包内模板复制 data/config/themes/typst/assets。"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from .paths import template_root


def init_workspace(destination: Path | str, *, force: bool = False) -> Path:
    dest = Path(destination).expanduser().resolve()
    template = template_root()
    if dest.exists() and any(dest.iterdir()) and not force:
        raise FileExistsError(f"{dest} 不是空目录；加 --force 覆盖模板文件")
    dest.mkdir(parents=True, exist_ok=True)
    for item in template.iterdir():
        if item.name in (".git", "__pycache__"):
            continue
        target = dest / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)
    (dest / "cache").mkdir(exist_ok=True)
    (dest / "out").mkdir(exist_ok=True)
    (dest / ".wayfolio-workspace").write_text("1\n", encoding="utf-8")
    return dest


def demo_workspace(*, reset: bool = False) -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    dest = base / "wayfolio" / "demo"
    if reset and dest.exists():
        shutil.rmtree(dest)
    return init_workspace(dest, force=True)
