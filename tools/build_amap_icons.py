"""从 assets/amap-icons/manifest.yaml 生成白圆底 POI 徽章。

依赖：rsvg-convert（librsvg）。
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "amap-icons"


def main() -> None:
    manifest = yaml.safe_load((ASSETS / "manifest.yaml").read_text(encoding="utf-8"))
    for key, item in (manifest.get("badges") or {}).items():
        source = ASSETS / item["source"]
        raw = source.read_text(encoding="utf-8")
        inner = re.search(r"<svg[^>]*>(.*)</svg>", raw, re.S).group(1)
        inner = re.sub(r'fill="[^"]*"', "", inner)
        color = item["color"]
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<circle cx="64" cy="64" r="56" fill="#FFFFFF" stroke="#D8D2C6" stroke-width="1.5"/>
<g transform="translate(35,35) scale(0.1133)" fill="{color}">{inner}</g>
</svg>'''
        tmp = ASSETS / f".{key}.svg"
        tmp.write_text(svg, encoding="utf-8")
        out = ASSETS / item["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["rsvg-convert", "-w", "128", "-h", "128", "-o", str(out), str(tmp)],
            check=True,
        )
        tmp.unlink(missing_ok=True)
        print(f"{key:8s} {item['glyph']:16s} -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
