"""路径边界：安装包资源 vs 用户工作区。

优先级：
1. 显式环境变量 WAYFOLIO_ROOT（launcher 的 --root 会设置）；
2. 当前目录含 data/places.yaml（在用户工作区里直接运行）；
3. 仓库 checkout（开发模式）；
4. 当前目录（交给命令报清晰的缺失错误）。
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_ROOT.parents[1]
PACKAGE_RESOURCES = PACKAGE_ROOT / "resources"


def _looks_like_workspace(path: Path) -> bool:
    return (path / "data" / "places.yaml").exists()


def project_root() -> Path:
    value = os.environ.get("WAYFOLIO_ROOT")
    if value:
        return Path(value).expanduser().resolve()
    cwd = Path.cwd().resolve()
    if _looks_like_workspace(cwd):
        return cwd
    if _looks_like_workspace(REPO_ROOT):
        return REPO_ROOT
    return cwd


ROOT = project_root()


def resources_root() -> Path:
    """打包后的资源根；仓库开发时回退仓库根目录。"""
    if PACKAGE_RESOURCES.is_dir():
        return PACKAGE_RESOURCES
    return REPO_ROOT


def template_root() -> Path:
    """公开工作区模板：安装后是 resources/workspace，开发时是 examples/workspace。"""
    installed = PACKAGE_RESOURCES / "workspace"
    if installed.is_dir():
        return installed
    dev = REPO_ROOT / "examples" / "workspace"
    if dev.is_dir():
        return dev
    raise FileNotFoundError(
        "找不到工作区模板；请确认 examples/workspace 或 wayfolio/resources/workspace 存在"
    )
