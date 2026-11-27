"""配置模型：paper / style / layers / vector。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LEN = re.compile(r"^-?\d+(\.\d+)?(mm|pt|px)$")
COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _mm(value: str) -> float:
    if not LEN.match(value):
        raise ValueError(f"长度格式错误：{value}")
    return float(value[:-2])


class PaperConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    id: str
    mode: Literal["booklet", "poster"]
    width: str
    height: str
    margins: dict[str, str] | str
    content: str = "auto"
    duplex: bool = True
    binding: Literal["left", "right", "none"] = "left"
    type_scale: float = 1.0
    bleed: str = "0mm"
    crop_marks: bool = False

    @field_validator("width", "height")
    @classmethod
    def _len(cls, v: str) -> str:
        _mm(v)
        return v

    @field_validator("margins")
    @classmethod
    def _margins(cls, v):
        if isinstance(v, str):
            _mm(v)
            return {"inside": v, "outside": v, "top": v, "bottom": v}
        if set(v) != {"inside", "outside", "top", "bottom"}:
            raise ValueError("margins 需要 inside/outside/top/bottom")
        for item in v.values():
            _mm(item)
        return v

    @property
    def content_mm(self) -> tuple[float, float]:
        w = _mm(self.width) - _mm(self.margins["inside"]) - _mm(self.margins["outside"])
        h = _mm(self.height) - _mm(self.margins["top"]) - _mm(self.margins["bottom"])
        if w <= 0 or h <= 0:
            raise ValueError("版心尺寸非正")
        return w, h


class FontRole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: list[str] = Field(min_length=1)
    size: str | None = None
    weight: int | str | None = None
    leading: float | None = None


class StyleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    id: str
    palette: dict[str, str]
    fonts: dict[str, FontRole]
    strokes: dict[str, str] = {}
    opacity: dict[str, float] = {}
    spacing: dict[str, str] = {}

    @field_validator("palette")
    @classmethod
    def _colors(cls, v: dict[str, str]) -> dict[str, str]:
        if not v:
            raise ValueError("palette 不能为空")
        for name, value in v.items():
            if not COLOR.match(value):
                raise ValueError(f"颜色 {name}={value} 不是 #RRGGBB")
        return v

    @field_validator("strokes")
    @classmethod
    def _strokes(cls, v: dict[str, str]) -> dict[str, str]:
        for value in v.values():
            _mm(value)
        return v

    @field_validator("opacity")
    @classmethod
    def _opacity(cls, v: dict[str, float]) -> dict[str, float]:
        if any(not 0 <= x <= 1 for x in v.values()):
            raise ValueError("opacity 必须在 0–1")
        return v


class Layer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    enabled: bool = True
    source: dict[str, Any] = {}
    filter: dict[str, Any] = {}
    style: dict[str, Any] = {}
    layout: dict[str, Any] = {}


class LayersConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    id: str
    order: list[str]
    layers: dict[str, Layer]

    @model_validator(mode="after")
    def _order_ok(self) -> "LayersConfig":
        if len(set(self.order)) != len(self.order):
            raise ValueError("order 有重复图层")
        missing = [x for x in self.order if x not in self.layers]
        if missing:
            raise ValueError(f"order 引用了不存在的图层：{missing}")
        return self


class VectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    datasets: dict[str, dict[str, Any]]
    renderer: dict[str, Any]
    cache: dict[str, Any] = {}
    source: dict[str, Any] = {}


def _load(path: Path, model):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return model.model_validate(data)


def load_bundle(
    paper: Path,
    style: Path,
    layers: Path,
    vector: Path | None = None,
) -> dict:
    paper_obj = _load(paper, PaperConfig)
    style_obj = _load(style, StyleConfig)
    layers_obj = _load(layers, LayersConfig)
    paper_data = paper_obj.model_dump()
    paper_data["content"] = [round(x, 3) for x in paper_obj.content_mm]
    paper_data["margins_mm"] = {k: _mm(v) for k, v in paper_obj.margins.items()}
    paper_data["width_mm"] = _mm(paper_obj.width)
    paper_data["height_mm"] = _mm(paper_obj.height)
    out = {
        "paper": paper_data,
        "style": style_obj.model_dump(),
        "layers": layers_obj.model_dump(),
    }
    if vector is not None:
        out["vector"] = _load(vector, VectorConfig).model_dump()
    return out
