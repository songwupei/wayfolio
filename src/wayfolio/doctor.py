"""环境自检：Python、Typst、字体、目录、密钥，可选网络探测。

`wayfolio doctor` 的全部逻辑都在这里，返回 0 表示可开工，1 表示有 FAIL。
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONTS = ("Noto Serif CJK SC", "Noto Sans CJK SC")
SECRETS_HINT = "~/.config/bashrc/custom/.secrets.env"


@dataclass
class Check:
    name: str
    status: str  # OK / WARN / FAIL
    detail: str


def _run(cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def check_python() -> Check:
    v = sys.version_info
    detail = f"{v.major}.{v.minor}.{v.micro}"
    if v < (3, 12):
        return Check("Python", "FAIL", f"{detail}，需要 >= 3.12")
    if v >= (3, 15):
        return Check("Python", "WARN", f"{detail}，偏新，依赖轮子可能不全")
    return Check("Python", "OK", detail)


def check_typst() -> Check:
    exe = shutil.which("typst")
    if not exe:
        return Check("Typst", "FAIL", "未找到 typst，可 brew/pacman/cargo 安装")
    try:
        out = _run([exe, "--version"]).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Check("Typst", "FAIL", f"无法执行：{exc}")
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
    if not m:
        return Check("Typst", "WARN", out or "版本未知")
    ver = tuple(int(x) for x in m.groups())
    if ver < (0, 13, 0):
        return Check("Typst", "FAIL", f"{out}，需要 >= 0.13")
    return Check("Typst", "OK", out)


def check_fonts() -> Check:
    exe = shutil.which("typst")
    if not exe:
        return Check("字体", "FAIL", "Typst 不可用，无法检查")
    try:
        listing = _run([exe, "fonts"], timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        return Check("字体", "FAIL", f"typst fonts 失败：{exc}")
    missing = [f for f in FONTS if f not in listing]
    if missing:
        return Check("字体", "FAIL", "缺少：" + "、".join(missing))
    return Check("字体", "OK", "Noto Serif/Sans CJK SC 均在")


def check_dirs() -> Check:
    touched = []
    for rel in ("config", "typst", "cache", "out"):
        path = ROOT / rel
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".doctor-write-test"
            probe.write_text("", encoding="utf-8")
            probe.unlink()
            touched.append(rel)
        except OSError as exc:
            return Check("目录", "FAIL", f"{rel} 不可写：{exc}")
    return Check("目录", "OK", "config / typst / cache / out 可写")


def check_key() -> Check:
    key = os.environ.get("AMAP_API_KEY_S") or os.environ.get("AMAP_KEY")
    if not key:
        return Check(
            "高德 key",
            "WARN",
            f"未设置 AMAP_API_KEY_S；source {SECRETS_HINT} 后重试（只影响参考版）",
        )
    return Check("高德 key", "OK", f"{key[:4]}****（{len(key)} 位）")


def _probe_amap() -> Check:
    key = os.environ.get("AMAP_API_KEY_S") or os.environ.get("AMAP_KEY")
    if not key:
        return Check("高德 API", "WARN", "无 key，跳过")
    try:
        import httpx

        r = httpx.get(
            "https://restapi.amap.com/v3/staticmap",
            params={
                "location": "116.3138,39.9410",
                "zoom": "12",
                "size": "64*64",
                "key": key,
            },
            timeout=12,
        )
        # 成功时直接返回 PNG，失败时返回 JSON（status=0）
        if r.headers.get("content-type", "").startswith("image/"):
            return Check("高德 API", "OK", "静态图可用")
        try:
            payload = r.json()
        except ValueError:
            return Check("高德 API", "FAIL", f"非预期响应：HTTP {r.status_code}")
        if payload.get("status") == "1":
            return Check("高德 API", "OK", "静态图可用")
        return Check("高德 API", "FAIL", str(payload.get("info", "未知错误")))
    except Exception as exc:  # noqa: BLE001 - 自检需要吞掉所有异常
        return Check("高德 API", "FAIL", f"请求失败：{type(exc).__name__}")


def _probe_osm() -> Check:
    try:
        import httpx

        r = httpx.get(
            "https://a.tile.openstreetmap.fr/osmfr/12/3370/1552.png",
            headers={"User-Agent": "wayfolio/0.0.1 (doctor)"},
            timeout=12,
        )
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
            return Check("OSM 瓦片", "OK", "a.tile.openstreetmap.fr 可用")
        return Check("OSM 瓦片", "FAIL", f"HTTP {r.status_code}")
    except Exception as exc:  # noqa: BLE001
        return Check("OSM 瓦片", "FAIL", f"请求失败：{type(exc).__name__}")


def run(network: bool = False) -> int:
    checks = [
        check_python(),
        check_typst(),
        check_fonts(),
        check_dirs(),
        check_key(),
    ]
    if network:
        checks.extend([_probe_amap(), _probe_osm()])

    width = max(len(c.name) for c in checks)
    print("途册 Wayfolio · 环境自检")
    print("-" * 46)
    for c in checks:
        print(f"{c.name.ljust(width)}  {c.status:<4}  {c.detail}")
    print("-" * 46)

    fails = sum(c.status == "FAIL" for c in checks)
    warns = sum(c.status == "WARN" for c in checks)
    print(f"{len(checks)} 项：{fails} FAIL，{warns} WARN")
    if fails:
        return 1
    return 0
