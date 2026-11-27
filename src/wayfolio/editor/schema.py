"""编辑器配置模型：只校验可编辑的 token，未知字段保留。

`layout.yaml` 目前承载大量 Typst 排版 token，短期不可能全部建模；
这里对已知字段做类型/范围校验，其余用 extra="allow" 透传，避免阻塞旧配置。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..theme import PALETTE_KEYS

Anchor = Literal["top-left", "top-right", "bottom-left", "bottom-right", "top-center", "bottom-center"]
CornerAnchor = Literal["top-left", "top-right", "bottom-left", "bottom-right"]
Valign = Literal["top", "center", "bottom"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="allow")


class Padding(_Base):
    top: float = Field(default=0, ge=0)
    right: float = Field(default=0, ge=0)
    bottom: float = Field(default=0, ge=0)
    left: float = Field(default=0, ge=0)


class Gap(_Base):
    title_rule_pt: float = Field(default=0, ge=-200)
    rule_coords_pt: float = Field(default=0, ge=-200)
    coords_bottom_pt: float = Field(default=0, ge=-200)


class Typography(_Base):
    size_pt: float | None = Field(default=None, gt=0, le=400)
    weight: int | str | None = None
    tracking_em: float | None = Field(default=None, ge=-0.5, le=2)


class CardLayout(_Base):
    anchor: CornerAnchor = "top-right"
    x_mm: float = 0
    y_mm: float = 0
    line_spacing: float = Field(default=1.0, ge=0.5, le=2.0)
    width_mm: float = Field(default=340, gt=0, le=2000)
    opacity: float = Field(default=0.7, ge=0, le=1)
    padding_mm: Padding | None = None
    gap: Gap | None = None
    height_mm: float | Literal["auto"] | None = None
    valign: Valign = "top"
    fit: Literal["reflow", "shrink", "clip"] = "reflow"


class LegendColumns(_Base):
    categories: int | Literal["auto"] = "auto"
    transit: int | Literal["auto"] = "auto"


class LegendLayout(_Base):
    anchor: CornerAnchor = "bottom-left"
    x_mm: float = 0
    y_mm: float = 0
    line_spacing: float = Field(default=1.0, ge=0.5, le=2.0)
    width_mm: float | Literal["auto"] | None = None
    height_mm: float | Literal["auto"] | None = None
    valign: Valign = "top"
    fit: Literal["reflow", "shrink", "clip"] = "reflow"
    columns: LegendColumns | None = None
    background_opacity: float = Field(default=0.95, ge=0, le=1)
    border_opacity: float = Field(default=0.35, ge=0, le=1)
    title_gap_mm: float = Field(default=2.5, ge=0, le=50)
    group_gap_mm: float = Field(default=3.0, ge=0, le=50)


class FooterLayout(_Base):
    anchor: Anchor = "bottom-center"
    x_mm: float = 0
    y_mm: float = 0
    size_pt: float | None = Field(default=None, gt=0, le=200)


class AttributionLayout(FooterLayout):
    anchor: Anchor = "bottom-right"


class PaperLayout(_Base):
    title: Typography | None = None
    subtitle: Typography | None = None
    coordinates: Typography | None = None
    brand: Typography | None = None
    notes: Typography | None = None
    card: CardLayout | None = None
    legend: LegendLayout | None = None
    footer: FooterLayout | None = None
    attribution: AttributionLayout | None = None
    transit: dict[str, Any] | None = None
    pois: dict[str, Any] | None = None


class LayoutConfig(_Base):
    version: int = 1
    fonts: dict[str, list[str] | str] = Field(default_factory=dict)
    papers: dict[str, PaperLayout] = Field(default_factory=dict)
    road_labels: dict[str, Any] | None = None


class TextBlock(_Base):
    show: bool = True
    text: str = ""


class CardContent(_Base):
    title: TextBlock | None = None
    subtitle: TextBlock | None = None
    coordinates: TextBlock | None = None
    brand: TextBlock | None = None
    notes: TextBlock | None = None


class FooterContent(_Base):
    show: bool = True
    lines: list[str] = Field(default_factory=list)


class LegendContent(_Base):
    show: bool = True


class LabelEntry(_Base):
    text: str | None = None
    lonlat: list[float] | None = None
    angle: float | None = None
    size: float | None = Field(default=None, gt=0, le=200)
    offset: list[float] | None = None
    show: bool = True
    manual: bool = True

    @field_validator("offset")
    @classmethod
    def _offset(cls, v):
        if v is None:
            return v
        if len(v) != 2:
            raise ValueError("offset 需要 [x, y]")
        return v

    @field_validator("lonlat")
    @classmethod
    def _lonlat(cls, v):
        if v is None:
            return v
        if len(v) != 2:
            raise ValueError("lonlat 需要 [lon, lat]")
        return v


class LabelsDoc(_Base):
    version: int = 1
    labels: dict[str, LabelEntry] = Field(default_factory=dict)
    poi_labels: dict[str, LabelEntry] = Field(default_factory=dict)
    roads: list[dict[str, Any]] = Field(default_factory=list)
    transit: list[dict[str, Any]] = Field(default_factory=list)


class DisplaySection(_Base):
    card: bool | None = None
    pois: bool | None = None
    amap_pois: bool | None = None
    amap_labels: bool | None = None
    amap_poi_levels: list[int] | None = None
    amap_poi_categories: list[str] | None = None
    transit: bool | None = None
    transit_stations: bool | None = None
    transit_lines: list[str] | None = None
    rail: bool | None = None
    rail_lines: list[str] | None = None
    rail_stations: bool | None = None
    trip: bool | None = None
    boundary: bool | None = None
    grid: bool | None = None
    grid_style: Literal["solid", "dashed", "dotted"] | None = None
    legend: bool | None = None


class DisplayDoc(_Base):
    version: int = 1
    display: dict[str, DisplaySection] = Field(default_factory=dict)


class ThemeProfileModel(_Base):
    palette: dict[str, str] = Field(default_factory=dict)
    display: dict[str, dict[str, Any]] = Field(default_factory=dict)
    legend_hidden: list[str] = Field(default_factory=list)
    icon_style: Literal["auto", "badge", "ring"] = "auto"

    @field_validator("palette")
    @classmethod
    def _profile_palette(cls, v: dict[str, str]) -> dict[str, str]:
        for key, value in v.items():
            if key not in PALETTE_KEYS:
                raise ValueError(f"未知主题色：{key}")
            if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
                raise ValueError(f"颜色 {key}={value} 不是 #RRGGBB")
        return v


class ThemeOverride(_Base):
    version: int = 3
    active: str | None = None
    profiles: dict[str, ThemeProfileModel] = Field(default_factory=dict)
    # legacy v1 fields
    theme: str | None = None
    palette: dict[str, str] = Field(default_factory=dict)

    @field_validator("palette")
    @classmethod
    def _palette(cls, v: dict[str, str]) -> dict[str, str]:
        for key, value in v.items():
            if key not in PALETTE_KEYS:
                raise ValueError(f"未知主题色：{key}")
            if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
                raise ValueError(f"颜色 {key}={value} 不是 #RRGGBB")
        return v


EDITABLE_ROOTS = ("/layout", "/card", "/footer", "/legend", "/theme", "/labels", "/display")
DOC_KEYS = {
    "layout": "layout",
    "card": "card",
    "footer": "footer",
    "legend": "legend",
    "theme": "theme",
    "labels": "labels",
    "display": "display",
}


def validate_docs(docs: dict[str, dict]) -> dict[str, Any]:
    """校验四份文档；返回解析后的对象，失败抛 pydantic ValidationError。"""
    return {
        "layout": LayoutConfig.model_validate(docs["layout"]),
        "card": CardContent.model_validate(docs["card"]),
        "footer": FooterContent.model_validate(docs["footer"]),
        "legend": LegendContent.model_validate(docs["legend"]),
        "theme": ThemeOverride.model_validate(docs["theme"]),
        "labels": LabelsDoc.model_validate(docs["labels"]),
        "display": DisplayDoc.model_validate(docs["display"]),
    }


def split_path(path: str) -> tuple[str, list[str]]:
    """把 `/layout/papers/a3/card/x_mm` 拆成 (命名空间, 段列表)。"""
    if not path.startswith("/"):
        raise ValueError("path 必须以 / 开头")
    parts = [p for p in path.split("/") if p]
    if not parts or parts[0] not in DOC_KEYS:
        raise ValueError(f"未知命名空间：{path}")
    return parts[0], parts[1:]


def get_path(value: Any, parts: list[str]) -> Any:
    cur = value
    for part in parts:
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            if part not in cur:
                raise KeyError(part)
            cur = cur[part]
        else:
            raise KeyError(part)
    return cur


def set_path(value: Any, parts: list[str], new: Any) -> None:
    if not parts:
        raise ValueError("不能替换根节点")
    cur = value
    for part in parts[:-1]:
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            if part not in cur:
                cur[part] = {}
            cur = cur[part]
        else:
            raise KeyError(part)
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = new
    elif isinstance(cur, dict):
        cur[last] = new
    else:
        raise KeyError(last)


def check_patch_path(path: str) -> tuple[str, list[str]]:
    doc, parts = split_path(path)
    if not parts:
        raise ValueError("path 不能指向整个文档")
    if parts[0] in ("version",):
        raise ValueError("version 不允许通过编辑器修改")
    return doc, parts
