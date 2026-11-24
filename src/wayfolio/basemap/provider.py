"""底图 provider 接口与共用的像素尺寸计算。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..crs import BBox
from ..grid import PaperProfile
from ..style import Style


@dataclass(frozen=True, slots=True)
class Basemap:
    path: Path
    bbox: BBox
    px: tuple[int, int]
    dpi: float
    attribution: str
    provider: str


class Provider(Protocol):
    name: str

    def fetch(
        self,
        bbox: BBox,
        px: tuple[int, int],
        dpi: float,
        style: Style | None = None,
    ) -> Basemap: ...


def px_for(paper: PaperProfile, dpi: int = 150) -> tuple[int, int]:
    """按版心尺寸与目标 DPI 算像素。"""
    w = round(paper.content_w_mm / 25.4 * dpi)
    h = round(paper.content_h_mm / 25.4 * dpi)
    return w, h


def effective_dpi(paper: PaperProfile, px: tuple[int, int]) -> float:
    return px[0] / (paper.content_w_mm / 25.4)
