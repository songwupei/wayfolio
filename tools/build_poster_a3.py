"""从 typst/poster.typ 生成 A3 缩放模板 typst/poster_a3.typ。

A3 版心 390×267mm，A0 版心 1139×791mm：
- 几何按 390/1139 ≈ 0.342 缩放；
- 字号用 0.75 的 type scale，避免缩得太小。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    src = (ROOT / "typst" / "poster.typ").read_text(encoding="utf-8")
    # gs/ts 必须在模板最前面定义：后面 legend-auto-grid 等函数也会用到 ts。
    src = src.replace(
        '#let display = cfg.at("display", default: (:))',
        '#let display = cfg.at("display", default: (:))\n'
        "// A3: 版面按 A0 版心等比缩放，字号用较温和的 type scale\n"
        "#let gs = 0.342\n#let ts = 0.75",
    )
    # 避免缩放 pm.width_mm * 1mm 这类单位换算
    src = re.sub(r"(?<!\* )(\d+(?:\.\d+)?)mm\b", r"\1mm * gs", src)
    src = re.sub(r"(?<!\* )(\d+(?:\.\d+)?)pt\b", r"\1pt * ts", src)
    # 图例标题/分组间距是 A0 mm token，A3 也要按版心缩放（* 1mm 被负向断言跳过）。
    src = src.replace(
        'legend-lay.at("title_gap_mm", default: 2.5) * 1mm',
        'legend-lay.at("title_gap_mm", default: 2.5) * 1mm * gs',
    )
    src = src.replace(
        'legend-lay.at("group_gap_mm", default: 3.0) * 1mm',
        'legend-lay.at("group_gap_mm", default: 3.0) * 1mm * gs',
    )
    # A3 图例不要跟着版心缩到 0.342；保留约 0.85 的可读尺寸
    src = src.replace("4.4mm * gs", "4.4mm * 1.0")
    src = src.replace("9mm * gs", "9mm * 1.0")
    out = ROOT / "typst" / "poster_a3.typ"
    out.write_text(src, encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
