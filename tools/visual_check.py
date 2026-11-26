#!/usr/bin/env python3
"""对比两份 PDF 的页面栅格差异，用于视觉回归。

用法：
  python tools/visual_check.py baseline.pdf candidate.pdf [--dpi 100] [--tol 1.5]

退出码：0 在容差内；1 超差或页数不同。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pymupdf


def mean_diff(a: pymupdf.Pixmap, b: pymupdf.Pixmap) -> float:
    if (a.width, a.height) != (b.width, b.height):
        raise ValueError(f"尺寸不同：{a.width}x{a.height} vs {b.width}x{b.height}")
    sa, sb = a.samples, b.samples
    if len(sa) != len(sb):
        raise ValueError("采样长度不同")
    total = 0
    count = 0
    # 只取 RGB 三个通道，忽略 alpha
    step = a.n
    for i in range(0, len(sa), step):
        for c in range(min(3, step)):
            total += abs(sa[i + c] - sb[i + c])
            count += 1
    return total / max(1, count)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--dpi", type=int, default=100)
    ap.add_argument("--tol", type=float, default=1.5, help="平均通道差容差（0–255）")
    args = ap.parse_args()

    base, cand = pymupdf.open(args.baseline), pymupdf.open(args.candidate)
    if base.page_count != cand.page_count:
        print(f"页数不同：{base.page_count} vs {cand.page_count}", file=sys.stderr)
        return 1
    worst = 0.0
    for i in range(base.page_count):
        pb = base[i].get_pixmap(dpi=args.dpi, colorspace=pymupdf.csRGB)
        pc = cand[i].get_pixmap(dpi=args.dpi, colorspace=pymupdf.csRGB)
        d = mean_diff(pb, pc)
        worst = max(worst, d)
        print(f"page {i + 1}: mean_diff={d:.3f}")
    ok = worst <= args.tol
    print(f"worst={worst:.3f} tol={args.tol} -> {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
