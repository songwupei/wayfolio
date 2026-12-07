"""输入 YAML 的 pydantic 模型与跨文件校验。"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from .crs import BBox

POI_ID = re.compile(r"^P\d{2,3}$")


class POI(BaseModel):
    id: str
    raw_name: str | None = None
    name: str
    name_en: str | None = None
    level: int = Field(default=1, ge=1, le=3)
    kind: str = "sight"
    # 标签内容：None 走默认规则（entrance 用名字，其余用编号）；
    # "id" / "name" 可单点覆盖默认。
    label_mode: str | None = None
    # 标签位置：left/right 覆盖按 x 自动判断；offset 是 (dx, dy) 微调，单位 pt。
    label_side: str | None = None
    label_offset: tuple[float, float] | None = None
    show_icon: bool = True
    show_label: bool = True
    aliases: list[str] = []
    parent: str | None = None
    source: str | None = None
    source_id: str | None = None
    gcj: tuple[float, float] | None = None
    lonlat: tuple[float, float]

    @field_validator("id")
    @classmethod
    def _check_id(cls, value: str) -> str:
        if not POI_ID.match(value):
            raise ValueError(f"POI id 必须是 P01… 形式：{value}")
        return value

    @field_validator("label_mode")
    @classmethod
    def _check_label_mode(cls, value: str | None) -> str | None:
        if value not in (None, "id", "name"):
            raise ValueError(f"label_mode 只能是 id / name：{value}")
        return value

    @field_validator("label_side")
    @classmethod
    def _check_label_side(cls, value: str | None) -> str | None:
        if value not in (None, "left", "right"):
            raise ValueError(f"label_side 只能是 left / right：{value}")
        return value

    @property
    def lon(self) -> float:
        return self.lonlat[0]

    @property
    def lat(self) -> float:
        return self.lonlat[1]


class GridConfig(BaseModel):
    cols: list[str] = ["A", "B", "C"]
    rows: list[int] = [1, 2, 3]

    @field_validator("cols")
    @classmethod
    def _cols_ok(cls, value: list[str]) -> list[str]:
        if not value or len(set(value)) != len(value):
            raise ValueError("cols 不能为空或重复")
        if any(len(c) != 1 or not c.isalpha() for c in value):
            raise ValueError("cols 必须是单个字母")
        return value

    @field_validator("rows")
    @classmethod
    def _rows_ok(cls, value: list[int]) -> list[int]:
        if not value or len(set(value)) != len(value):
            raise ValueError("rows 不能为空或重复")
        return value


class ParkMeta(BaseModel):
    name: str
    name_en: str | None = None
    bbox: tuple[float, float, float, float]

    @field_validator("bbox")
    @classmethod
    def _bbox_ok(cls, value: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        BBox(*value)  # 抛出 ValueError
        return value


class ParkFile(BaseModel):
    park: ParkMeta
    grid: GridConfig = GridConfig()
    pois: list[POI]

    @model_validator(mode="after")
    def _pois_ok(self) -> "ParkFile":
        ids = [p.id for p in self.pois]
        if len(set(ids)) != len(ids):
            raise ValueError("POI id 重复")
        bbox = BBox(*self.park.bbox)
        for poi in self.pois:
            if not bbox.contains(poi.lon, poi.lat):
                raise ValueError(f"{poi.id} {poi.name} 不在公园 bbox 内")
            if poi.parent and poi.parent not in ids:
                raise ValueError(f"{poi.id} 的 parent {poi.parent} 不存在")
        return self

    @property
    def bbox_obj(self) -> BBox:
        return BBox(*self.park.bbox)

    def poi_map(self) -> dict[str, POI]:
        return {p.id: p for p in self.pois}


class DayPlan(BaseModel):
    day: int = Field(ge=1)
    bbox: tuple[float, float, float, float]
    pois: list[str] = []
    route: list[str] = []

    @field_validator("bbox")
    @classmethod
    def _bbox_ok(cls, value: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        BBox(*value)
        return value

    @property
    def bbox_obj(self) -> BBox:
        return BBox(*self.bbox)


class TripMeta(BaseModel):
    name: str | None = None
    name_en: str | None = None
    days: list[DayPlan]

    @model_validator(mode="after")
    def _days_ok(self) -> "TripMeta":
        nums = [d.day for d in self.days]
        if len(set(nums)) != len(nums):
            raise ValueError("day 编号重复")
        return self


class TripFile(BaseModel):
    trip: TripMeta


def validate_pair(park: ParkFile, trip: TripFile) -> None:
    """跨文件校验：POI 引用、路线节点、当日 bbox 与公园的关系。"""
    known = set(park.poi_map())
    park_box = park.bbox_obj
    for day in trip.trip.days:
        unknown = set(day.pois) - known
        if unknown:
            raise ValueError(f"Day {day.day} 引用了不存在的 POI：{sorted(unknown)}")
        bad_route = set(day.route) - set(day.pois)
        if bad_route:
            raise ValueError(f"Day {day.day} 路线节点不在当日 POI 内：{sorted(bad_route)}")
        if not park_box.intersects(day.bbox_obj):
            raise ValueError(f"Day {day.day} 的 bbox 与公园不相交")


def load_park(path: Path, *, surveys: bool = True) -> ParkFile:
    """读取 place.yaml，并默认合并同目录 `surveys/*.yaml` 的调查候选。

    `place.yaml` 是金标准：同 id 的条目不会被 survey 覆盖；survey 只补缺，
    规则见 :mod:`wayfolio.survey`。找不到 `surveys/` 时行为与以前一致。
    """
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if surveys:
        from .survey import merge_pois, warn_notes

        merged, notes = merge_pois(path.parent, data.get("pois") or [])
        data["pois"] = merged
        warn_notes(notes, stacklevel=3)
    return ParkFile.model_validate(data)


def load_trip(path: Path) -> TripFile:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return TripFile.model_validate(data)
