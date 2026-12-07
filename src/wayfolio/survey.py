"""调查档案（`surveys/*.yaml`）的读取、校验与合并。

约定
----
- 一次实地调查 = `surveys/` 下的一个 YAML，`schema: wayfolio/survey@1`；
- `place.yaml` 是金标准：同 id 的条目以 `place.yaml` 为准，survey 只补缺；
- survey 候选默认 level 2/3，要上挂图必须在 `place.yaml` 里显式升为 1；
- 编号（P 编号）在导入时一次性分配并写回 survey，构建时不再分配；
- 同名且 25m 内视为同一点：只补英文名/别名，不新增条目；
- 原始照片路径、EXIF、缩略图等只属于证据，`publish.can_publish: false` 时
  由 :func:`redact_for_public` 裁掉。

模块本身不依赖 pydantic 模型，只处理原始 dict；这样导入工具也能单独使用。
"""

from __future__ import annotations

import copy
import math
import re
import warnings
from pathlib import Path

import yaml

SURVEYS_DIRNAME = "surveys"
SCHEMA = "wayfolio/survey@1"
NEAR_DUPLICATE_M = 25.0
POI_ID = re.compile(r"^P(\d{2,3})$")


class SurveyError(ValueError):
    """调查档案结构非法。"""


class SurveyWarning(UserWarning):
    """调查档案合并时值得记录、但不阻断构建的情况。"""


# ---------------------------------------------------------------- 读取

def surveys_dir(place_dir: Path) -> Path:
    return Path(place_dir) / SURVEYS_DIRNAME


def survey_files(place_dir: Path) -> list[Path]:
    """地点目录下所有调查档案，按文件名（即调查日期）排序。"""
    root = surveys_dir(place_dir)
    if not root.is_dir():
        return []
    return sorted(p for p in root.glob("*.yaml") if p.is_file())


def load_survey(path: Path) -> dict:
    path = Path(path)
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:  # pragma: no cover - 报错文案
        raise SurveyError(f"{path.name}: YAML 解析失败：{exc}") from exc
    if not isinstance(doc, dict):
        raise SurveyError(f"{path.name}: 调查档案必须是 mapping")
    schema = doc.get("schema")
    if schema != SCHEMA:
        raise SurveyError(f"{path.name}: schema 应为 {SCHEMA}，实际 {schema!r}")
    if not doc.get("id"):
        raise SurveyError(f"{path.name}: 缺少 id")
    return doc


def load_surveys(place_dir: Path) -> list[tuple[Path, dict]]:
    return [(path, load_survey(path)) for path in survey_files(place_dir)]


# ---------------------------------------------------------------- 几何

def _distance_m(lonlat_a, lonlat_b) -> float:
    """两点距离（米），小范围用等距圆柱近似即可。"""
    lon1, lat1 = float(lonlat_a[0]), float(lonlat_a[1])
    lon2, lat2 = float(lonlat_b[0]), float(lonlat_b[1])
    mx = 111_320.0 * math.cos(math.radians((lat1 + lat2) / 2))
    my = 110_540.0
    return math.hypot((lon1 - lon2) * mx, (lat1 - lat2) * my)


# ---------------------------------------------------------------- 候选 → POI

def _poi_id(candidate: dict, origin: str) -> str:
    raw = candidate.get("id")
    if not raw:
        raise SurveyError(
            f"{origin}: 候选「{candidate.get('name') or candidate.get('zh') or '?'}」缺少 id；"
            "先在导入工具里冻结编号（tools/board_import.py --apply），"
            "构建阶段不再自动分配。"
        )
    value = str(raw)
    if not POI_ID.match(value):
        raise SurveyError(f"{origin}: 非法 POI id {value!r}，应为 P01 形式")
    return value


def candidate_to_poi(candidate: dict, origin: str) -> dict:
    """把 survey 里的候选条目规范成 place.yaml 的 POI 结构。"""
    from .crs import wgs84_to_gcj02

    if not isinstance(candidate, dict):
        raise SurveyError(f"{origin}: candidates 里的条目必须是 mapping")
    name = candidate.get("name") or candidate.get("zh")
    if not name:
        raise SurveyError(f"{origin}: 候选缺少 name/zh")
    lonlat = candidate.get("lonlat")
    if not lonlat or len(lonlat) != 2:
        raise SurveyError(f"{origin}: 候选「{name}」缺少 lonlat")
    pid = _poi_id(candidate, origin)
    level = int(candidate.get("level", 2))
    if level < 1 or level > 3:
        raise SurveyError(f"{origin}: 候选「{name}」level={level} 越界")

    poi = {
        "id": pid,
        "raw_name": candidate.get("raw_name") or name,
        "name": name,
        "name_en": candidate.get("name_en") or candidate.get("en"),
        "level": level,
        "kind": candidate.get("kind") or "sight",
        "show_icon": bool(candidate.get("show_icon", level <= 2)),
        "show_label": bool(candidate.get("show_label", True)),
        "source": candidate.get("source"),
        "source_id": candidate.get("source_id"),
        "lonlat": [float(lonlat[0]), float(lonlat[1])],
    }
    gcj = candidate.get("gcj")
    poi["gcj"] = [float(gcj[0]), float(gcj[1])] if gcj else list(wgs84_to_gcj02(*poi["lonlat"]))
    for key in ("aliases", "parent", "label_mode", "label_side", "label_offset"):
        if candidate.get(key) is not None:
            poi[key] = candidate[key]
    return poi


# ---------------------------------------------------------------- 合并

def _find_near_duplicate(existing: list[dict], name: str, lonlat) -> tuple[dict, float] | None:
    names = {name}
    best = None
    for poi in existing:
        known = {poi.get("name")} | set(poi.get("aliases") or [])
        if not (known & names):
            continue
        distance = _distance_m(poi["lonlat"], lonlat)
        if distance <= NEAR_DUPLICATE_M and (best is None or distance < best[1]):
            best = (poi, distance)
    return best


def _merge_names(target: dict, extra: dict) -> None:
    """同名近邻：把 survey 的英文名/别名补到已有条目上。"""
    if not target.get("name_en") and extra.get("name_en"):
        target["name_en"] = extra["name_en"]
    aliases = list(target.get("aliases") or [])
    for value in [extra.get("name"), extra.get("name_en"), *(extra.get("aliases") or [])]:
        if value and value != target.get("name") and value not in aliases:
            aliases.append(value)
    if aliases:
        target["aliases"] = aliases


def merge_pois(place_dir: Path, pois: list[dict]) -> tuple[list[dict], list[str]]:
    """把 `surveys/*.yaml` 的候选并进 place.yaml 的 POI 列表。

    返回 ``(合并后的列表, 提示列表)``；不修改传入列表里的原始对象顺序，
    但会就地补全同名近邻的英文名/别名（列表本身来自刚读出的 YAML，安全）。
    """
    place_dir = Path(place_dir)
    merged = list(pois or [])
    notes: list[str] = []
    place_ids = {p.get("id") for p in merged}
    added: list[dict] = []
    seen_ids: set[str] = set()

    for path, doc in load_surveys(place_dir):
        origin = f"{SURVEYS_DIRNAME}/{path.name}"
        candidates = doc.get("candidates") or []
        if not isinstance(candidates, list):
            raise SurveyError(f"{origin}: candidates 必须是列表")
        for candidate in candidates:
            poi = candidate_to_poi(candidate, origin)
            pid = poi["id"]
            if pid in seen_ids:
                raise SurveyError(f"{origin}: 候选 id {pid} 在多个调查档案里重复")
            seen_ids.add(pid)
            if pid in place_ids:
                # place.yaml 是金标准：同 id 整条以 place 为准。
                continue
            if poi["level"] == 1:
                notes.append(
                    f"{origin}: 「{poi['name']}」在 survey 里是 level 1，"
                    "已按规则降为 level 2；要上挂图请在 place.yaml 显式升为 1。"
                )
                poi["level"] = 2

            duplicate = _find_near_duplicate(merged + added, poi["name"], poi["lonlat"])
            if duplicate is not None:
                target, distance = duplicate
                _merge_names(target, poi)
                notes.append(
                    f"{origin}: 「{poi['name']}」与 {target.get('id')} 同名且相距 "
                    f"{distance:.0f} m，视为同一点，只补英文名/别名。"
                )
                continue

            added.append(poi)

    def sort_key(poi: dict):
        match = POI_ID.match(str(poi.get("id") or ""))
        return (int(match.group(1)) if match else 10_000, poi.get("id") or "")

    return merged + sorted(added, key=sort_key), notes


def warn_notes(notes: list[str], *, stacklevel: int = 2) -> None:
    for note in notes:
        warnings.warn(note, SurveyWarning, stacklevel=stacklevel)


# ---------------------------------------------------------------- 公开裁剪

def redact_for_public(doc: dict) -> dict:
    """按 `publish.can_publish` 裁掉原始照片相关的证据字段。

    公开仓库只接受派生数据：路径、EXIF、原件缩略图一律不带。
    """
    publish = doc.get("publish") or {}
    if publish.get("can_publish", True):
        return doc
    out = copy.deepcopy(doc)
    source = out.get("source")
    if isinstance(source, dict):
        source.pop("path", None)
        source.pop("exif", None)
        source["redacted"] = True
    out.pop("artifacts", None)
    return out
