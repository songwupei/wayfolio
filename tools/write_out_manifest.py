#!/usr/bin/env python3
"""扫描 `out/`，生成多地点、多 edition 的产物清单。

- `out/<Place>/manifest.yaml`：单地点清单（含 build-report 里的 verify/耗时）；
- `out/manifest.yaml`：所有地点的索引（version 2）。

用法：
    .venv/bin/python tools/write_out_manifest.py
    .venv/bin/python tools/write_out_manifest.py --out-root /tmp/out
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 out/ 产物清单")
    ap.add_argument("--out-root", type=Path, default=ROOT / "out")
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "src"))
    from wayfolio.manifest import build_manifests
    from wayfolio.place import available_places

    meta = {}
    for place in available_places():
        try:
            place_dir = str(Path(place.dir).resolve().relative_to(ROOT.resolve()))
        except ValueError:
            place_dir = str(place.dir)
        meta[place.id] = {"name": place.name, "place_dir": place_dir}

    manifest = build_manifests(args.out_root, meta)
    total = sum(item["outputs"] for item in manifest["places"].values())
    print(f"wrote {args.out_root / 'manifest.yaml'} "
          f"({len(manifest['places'])} places, {total} artifacts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
