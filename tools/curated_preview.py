#!/usr/bin/env python3
"""用「策展 POI 层」出一版预览，跑完自动还原配置。

项目默认画高德 POI（display.amap_pois=true），策展 POI 层（place.yaml）是关的。
这个脚本临时把两者对调、把新增图例打开，出一张对照版，结束后按原字节还原，
所以不会把仓库留在半改状态。

用法：
    .venv/bin/python tools/curated_preview.py --place beijing/haidian/zizhuyuan
    .venv/bin/python tools/curated_preview.py --place ... --paper a0 --out out/x.pdf

原理：
  - theme_override.yaml 的每个 profile：a3.pois=true / amap_pois=false / amap_labels=false
  - legend.yaml 里 show=false 的分类项临时置 true（默认只开 entrance/bridge/service）
  - 调 wayfolio build，最后把两个文件按原样写回（异常也还原）
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEGEND_ITEMS = "entrance,bridge,service"


def patch_theme(path: Path, paper: str) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for profile in (data.get("profiles") or {}).values():
        display = (profile.get("display") or {}).get(paper)
        if display is None:
            continue
        display["pois"] = True
        display["amap_pois"] = False
        display["amap_labels"] = False
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def patch_legend(path: Path, categories: set[str]) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for item in ((data.get("legend") or {}).get("categories") or {}).get("items") or []:
        if item.get("category") in categories:
            item["show"] = True
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="策展 POI 层预览构建")
    ap.add_argument("--place", default="beijing/haidian/zizhuyuan")
    ap.add_argument("--paper", default="a3", choices=["a3", "a0", "a4"])
    ap.add_argument("--theme", default="mediterranean_summer_plus")
    ap.add_argument("--out", default=None)
    ap.add_argument("--labels", default="default", choices=["default", "all"],
                    help="all 收全部等级，用于校对草稿")
    ap.add_argument("--legend-items", default=DEFAULT_LEGEND_ITEMS,
                    help="临时打开的图例分类，逗号分隔（默认 entrance,bridge,service）")
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "src"))
    from wayfolio.place import resolve_place  # noqa: E402

    place = resolve_place(args.place)
    theme_path = Path(place.theme_override)
    legend_path = Path(place.legend)
    out = Path(args.out or ROOT / "out" / f"curated_{args.paper}.pdf")

    originals = {p: p.read_bytes() for p in (theme_path, legend_path)}
    try:
        patch_theme(theme_path, args.paper)
        patch_legend(legend_path, {s.strip() for s in args.legend_items.split(",") if s.strip()})
        cmd = [
            sys.executable, "-m", "wayfolio", "build",
            "--place", args.place,
            "--paper", args.paper,
            "--basemap", "vector",
            "--theme", args.theme,
            "--out", str(out),
            "--labels", args.labels,
            "--skip-verify",
        ]
        print("+", " ".join(cmd), file=sys.stderr)
        subprocess.run(cmd, check=True)
        print(f"策展版预览：{out}")
        return 0
    finally:
        for path, blob in originals.items():
            path.write_bytes(blob)
        print("配置已还原", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
