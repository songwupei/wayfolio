"""控制台入口：先解析 --root/工作区，再导入 Typer app。

paths.ROOT 在模块导入时求值，所以必须在导入 wayfolio.cli 之前设置
WAYFOLIO_ROOT 并切到工作区目录。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _extract_root(argv: list[str]) -> tuple[str | None, list[str]]:
    root: str | None = None
    rest: list[str] = []
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("--root", "--workspace"):
            if index + 1 >= len(argv):
                raise SystemExit(f"{arg} 需要一个目录")
            root = argv[index + 1]
            index += 2
            continue
        if arg.startswith("--root=") or arg.startswith("--workspace="):
            root = arg.split("=", 1)[1]
            index += 1
            continue
        rest.append(arg)
        index += 1
    return root, rest


def main() -> None:
    root, argv = _extract_root(sys.argv[1:])
    cwd = Path.cwd()
    if root is None and (cwd / "data" / "places.yaml").exists():
        root = str(cwd)
    if root is not None:
        workspace = Path(root).expanduser().resolve()
        if not workspace.is_dir():
            raise SystemExit(f"工作区不存在：{workspace}")
        os.environ["WAYFOLIO_ROOT"] = str(workspace)
        os.chdir(workspace)
    sys.argv = [sys.argv[0], *argv]
    from .cli import app

    app()
