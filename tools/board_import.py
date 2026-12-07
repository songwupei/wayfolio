#!/usr/bin/env python3
"""把导览牌上「数据里还没有」的地点导入 `surveys/*.yaml`。

一次调查一个文件，编号在导入时冻结；渲染层只读 place.yaml + surveys 的合并
结果，不再由构建过程分配编号。

算法分两档：
  A 档：survey 的 `sources` 里给了现成坐标（OSM 几何 / 高德 POI），level 2；
  B 档：只有牌面百分比，用 `anchors` 拟合的仿射反算，level 3 + show_icon:false，
        默认不出现在任何版面，`wayfolio build --labels all` 时以「只有名字」
        的形式校对。

用法：
    # 试算：只打印新增候选，不写文件
    .venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan

    # 冻结编号并写回 survey（同时回填 labels[].poi）
    .venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan --apply

    # 校验 survey 候选与牌面/坐标源是否一致
    .venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan --check
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = "出入口"
POI_ID = re.compile(r"^P(\d{2,3})$")


# ---------------------------------------------------------------- 仿射

def fit_affine(anchors: list[dict]) -> tuple[list[float], list[float], float]:
    """最小二乘拟合 lon = a·x + b·y + c，lat = d·x + e·y + f，返回 (lon, lat, 残差 m)。"""
    def solve(rows: list[list[float]], ys: list[float]) -> list[float]:
        a = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
        b = [sum(r[i] * y for r, y in zip(rows, ys)) for i in range(3)]
        for i in range(3):
            p = max(range(i, 3), key=lambda r: abs(a[r][i]))
            a[i], a[p], b[i], b[p] = a[p], a[i], b[p], b[i]
            for r in range(i + 1, 3):
                f = a[r][i] / a[i][i]
                for c in range(i, 3):
                    a[r][c] -= f * a[i][c]
                b[r] -= f * b[i]
        out = [0.0] * 3
        for i in reversed(range(3)):
            out[i] = (b[i] - sum(a[i][j] * out[j] for j in range(i + 1, 3))) / a[i][i]
        return out

    rows = [[1.0, a["x_pct"], a["y_pct"]] for a in anchors]
    lon = solve(rows, [a["lonlat"][0] for a in anchors])
    lat = solve(rows, [a["lonlat"][1] for a in anchors])

    mx = 111320 * math.cos(math.radians(39.941))
    my = 110540
    errs = []
    for a in anchors:
        pl = lon[0] + lon[1] * a["x_pct"] + lon[2] * a["y_pct"]
        pa = lat[0] + lat[1] * a["x_pct"] + lat[2] * a["y_pct"]
        errs.append(math.hypot((pl - a["lonlat"][0]) * mx, (pa - a["lonlat"][1]) * my))
    return lon, lat, max(errs)


def project(lon: list[float], lat: list[float], x: float, y: float) -> tuple[float, float]:
    return (lon[0] + lon[1] * x + lon[2] * y, lat[0] + lat[1] * x + lat[2] * y)


def distance_m(a, b) -> float:
    mx = 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    my = 110540
    return math.hypot((a[0] - b[0]) * mx, (a[1] - b[1]) * my)


# ---------------------------------------------------------------- 数据

def find_survey(place_dir: Path, explicit: Path | None) -> Path:
    if explicit:
        return explicit
    from wayfolio.survey import survey_files

    files = survey_files(place_dir)
    if not files:
        raise SystemExit(f"{place_dir}/surveys/ 下没有调查档案")
    return files[-1]


def load_doc(path: Path) -> dict:
    from wayfolio.survey import load_survey

    return load_survey(path)


def next_ids(used: set[str], n: int) -> list[str]:
    if not used:
        num = 1
    else:
        num = max(int(POI_ID.match(i).group(1)) for i in used if POI_ID.match(i)) + 1
    out = []
    while len(out) < n:
        cand = f"P{num:02d}"
        if cand not in used:
            out.append(cand)
        num += 1
    return out


def kind_for(category: str, legend: list[dict], fallback: dict, override: dict, zh: str) -> str:
    if zh in override:
        return override[zh]
    for cat in legend or []:
        if cat.get("zh") == category:
            kind = cat.get("kind") or "sight"
            return (fallback or {}).get(kind, kind)
    return "sight"


def board_row_name(row: dict) -> str:
    return row.get("zh") or row.get("name_zh") or ""


def derive_candidates(doc: dict, have_names: set[str]) -> tuple[list[dict], float]:
    """按 labels + anchors + sources 反算「还没入库」的候选。"""
    anchors = doc.get("anchors") or []
    if not anchors:
        return [], 0.0
    lon, lat, residual = fit_affine(anchors)
    sources = doc.get("sources") or {}
    fallback = doc.get("kind_fallback") or {}
    override = doc.get("kind_override") or {}
    legend = doc.get("legend") or []
    out = []
    for row in doc.get("labels") or []:
        zh = board_row_name(row)
        if not zh or row.get("poi") or zh in have_names:
            continue
        category = row.get("category") or row.get("board_category") or ""
        if category == GATES:
            # 门是人工确认后直接进 place.yaml 的骨架，不自动导入。
            continue
        source_info = sources.get(zh)
        if source_info:
            lonlat = tuple(source_info["lonlat"])
            source = source_info.get("source", "survey")
            source_id = source_info.get("source_id")
            level, show_icon = 2, True
        else:
            x, y = row.get("x_pct"), row.get("y_pct")
            if x is None or y is None:
                continue
            lonlat = project(lon, lat, float(x), float(y))
            source, source_id = "park-board", None
            level, show_icon = 3, False
        out.append({
            "zh": zh,
            "name_en": row.get("en") or row.get("name_en") or zh,
            "level": level,
            "kind": kind_for(category, legend, fallback, override, zh),
            "source": source,
            "source_id": source_id,
            "show_icon": show_icon,
            "lonlat": [round(lonlat[0], 6), round(lonlat[1], 6)],
        })
    return out, residual


def _scalar(value: str) -> str:
    """把文本安全地写进 YAML（含冒号/井号/引号的名字不会破坏结构）。"""
    import json

    return json.dumps(str(value), ensure_ascii=False)


def candidate_block(c: dict) -> str:
    lines = [
        f"- id: {c['id']}",
        f"  raw_name: {_scalar(c['zh'])}",
        f"  name: {_scalar(c['zh'])}",
        f"  name_en: {_scalar(c['name_en'])}",
        f"  level: {c['level']}",
        f"  kind: {_scalar(c['kind'])}",
        f"  show_icon: {'true' if c['show_icon'] else 'false'}",
        "  show_label: true",
        f"  source: {_scalar(c['source'])}",
    ]
    if c.get("source_id"):
        lines.append(f"  source_id: {_scalar(c['source_id'])}")
    lines += [
        "  gcj:",
        f"  - {c['gcj'][0]:.6f}",
        f"  - {c['gcj'][1]:.6f}",
        "  lonlat:",
        f"  - {c['lonlat'][0]:.6f}",
        f"  - {c['lonlat'][1]:.6f}",
    ]
    return "\n".join(lines)


def append_candidates(text: str, blocks: list[str]) -> str:
    """在 `candidates:` 末尾、下一个顶层键之前插入条目，保留注释。"""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^candidates:\s*(\[\])?\s*$", line):
            start = i
            inline_empty = line.strip() == "candidates: []"
            break
    if start is None:
        raise SystemExit("survey 文件里找不到顶层 candidates:")
    if inline_empty:
        lines[start] = "candidates:"
        insert_at = start + 1
    else:
        insert_at = len(lines)
        for j in range(start + 1, len(lines)):
            if lines[j] and not lines[j].startswith((" ", "-", "#")):
                insert_at = j
                break
    body = "\n".join(blocks).splitlines()
    # 去掉插入点前的多余空行，统一留一个空行分隔
    while insert_at > start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    lines[insert_at:insert_at] = body
    return "\n".join(lines) + "\n"


def _patch_flow_line(line: str, pid: str) -> str:
    """处理单行 flow 风格：`- {seq: B50, ..., poi: P06, match: variant}`。"""
    has_poi = bool(re.search(r"\bpoi:\s*[^,}]+", line))
    has_match = bool(re.search(r"\bmatch:\s*[^,}]+", line))
    if has_poi:
        line = re.sub(r"\bpoi:\s*[^,}]+", f"poi: {pid}", line)
        if has_match:
            line = re.sub(r"\bmatch:\s*[^,}]+", "match: imported", line)
        else:
            line = line.replace("}", ", match: imported}", 1)
        return line
    if has_match:
        return re.sub(r"\bmatch:\s*[^,}]+", f"poi: {pid}, match: imported", line)
    return line.replace("}", f", poi: {pid}, match: imported}}", 1)


def patch_labels(text: str, assignments: dict[str, str]) -> str:
    """把新导入的 `labels[].poi` / `match` 回填到 survey，保留注释。"""
    if not assignments:
        return text
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        flow = re.match(r"^(\s*)- \{seq:\s*([^,}]+)", line)
        if flow:
            seq = flow.group(2).strip().strip("'\"")
            if seq in assignments:
                line = _patch_flow_line(line, assignments[seq])
            out.append(line)
            i += 1
            continue
        match = re.match(r"^(\s*)- seq:\s*(\S+)\s*$", line)
        if not match:
            out.append(line)
            i += 1
            continue
        indent, seq = match.group(1), match.group(2).strip("'\"")
        block = [line]
        i += 1
        # 一个 label 块到下一个 "- seq:" 或下一个顶层键为止（含空行/缩进字段）。
        while i < len(lines):
            nxt = lines[i]
            if nxt.startswith("- ") or (nxt and not nxt.startswith((" ", "\t"))):
                break
            block.append(nxt)
            i += 1
        if seq not in assignments:
            out.extend(block)
            continue
        pid = assignments[seq]
        new_block: list[str] = []
        wrote_poi = False
        for b in block:
            if re.match(r"^\s*poi:", b):
                new_block.append(re.sub(r"^(\s*poi:\s*).*$", rf"\g<1>{pid}", b))
                wrote_poi = True
            elif re.match(r"^\s*match:", b):
                if not wrote_poi:
                    new_block.append(f"{indent}  poi: {pid}")
                    wrote_poi = True
                new_block.append(re.sub(r"^(\s*match:\s*).*$", r"\g<1>imported", b))
            elif re.match(r"^\s*note:", b) and not wrote_poi:
                new_block.append(f"{indent}  poi: {pid}")
                new_block.append(f"{indent}  match: imported")
                wrote_poi = True
                new_block.append(b)
            else:
                new_block.append(b)
        if not wrote_poi:
            new_block.append(f"{indent}  poi: {pid}")
            new_block.append(f"{indent}  match: imported")
        out.extend(new_block)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- 校验

def check_survey(doc: dict, park, path: Path) -> tuple[list[str], list[str]]:
    from wayfolio.survey import candidate_to_poi

    errors: list[str] = []
    warnings: list[str] = []
    origin = f"surveys/{path.name}"
    candidates = doc.get("candidates") or []
    labels = {board_row_name(r): r for r in doc.get("labels") or []}
    sources = doc.get("sources") or {}
    anchors = doc.get("anchors") or []
    if not anchors:
        errors.append(f"{origin}: 没有 anchors，无法复核牌面坐标")
        lon = lat = None
        residual = 0.0
    else:
        lon, lat, residual = fit_affine(anchors)

    seen: set[str] = set()
    for index, candidate in enumerate(candidates):
        name = candidate.get("name") or candidate.get("zh") or f"#{index}"
        try:
            poi = candidate_to_poi(candidate, origin)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if poi["id"] in seen:
            errors.append(f"{origin}: 候选 id {poi['id']} 重复")
        seen.add(poi["id"])
        if poi["level"] == 1:
            errors.append(f"{origin}: 「{name}」是 level 1；候选默认只能 2/3，请在 place.yaml 显式升级")
        row = labels.get(name)
        if not row:
            errors.append(f"{origin}: 候选「{name}」在 labels 里没有对应牌面条目")
            continue
        if not row.get("poi"):
            warnings.append(f"{origin}: 「{name}」的 label 还没回填 poi（可跑 --apply）")
        expected_level = 2 if name in sources else 3
        if poi["level"] != expected_level:
            warnings.append(
                f"{origin}: 「{name}」level={poi['level']}，按来源应为 {expected_level}"
            )
        if name in sources:
            expected = sources[name]["lonlat"]
            tag = "坐标源"
        elif lon is not None and row.get("x_pct") is not None:
            expected = project(lon, lat, float(row["x_pct"]), float(row["y_pct"]))
            tag = "牌面反算"
        else:
            continue
        drift = distance_m(expected, poi["lonlat"])
        if drift > 2.0:
            errors.append(
                f"{origin}: 「{name}」坐标与{tag}相差 {drift:.1f} m"
                "（手工校正过就同步更新 labels/sources）"
            )

    # 牌面标签指向的 P 编号必须在合并后的地点数据里真实存在。
    known = {p.id for p in park.pois}
    for name, row in labels.items():
        pid = row.get("poi")
        if pid and pid not in known:
            errors.append(f"{origin}: label「{name}」指向不存在的 {pid}")
        if row.get("match") == "imported" and not pid:
            errors.append(f"{origin}: label「{name}」标了 imported 但没有 poi")
    return errors, warnings


# ---------------------------------------------------------------- 主流程

def main() -> int:
    ap = argparse.ArgumentParser(description="牌面缺失地点 → surveys/*.yaml")
    ap.add_argument("--place", default="beijing/haidian/zizhuyuan")
    ap.add_argument("--survey", type=Path, help="调查档案；默认取 surveys/ 下最新")
    ap.add_argument("--apply", action="store_true", help="冻结编号并写回 survey")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "src"))
    from wayfolio.crs import wgs84_to_gcj02
    from wayfolio.models import load_park
    from wayfolio.place import resolve_place

    place = resolve_place(args.place)
    survey_path = find_survey(Path(place.dir), args.survey)
    doc = load_doc(survey_path)
    park = load_park(place.park)

    if args.check:
        errors, warnings = check_survey(doc, park, survey_path)
        print(f"{survey_path.name}: {len(doc.get('candidates') or [])} 个候选")
        for w in warnings:
            print(f"WARN  {w}")
        for e in errors:
            print(f"ERROR {e}")
        print(f"\n{len(errors)} 错 / {len(warnings)} 提示")
        return 1 if errors else 0

    have = {p.name for p in park.pois}
    new, residual = derive_candidates(doc, have)
    used = {p.id for p in park.pois}
    ids = next_ids(used, len(new))
    for pid, c in zip(ids, new):
        c["id"] = pid
        c["gcj"] = wgs84_to_gcj02(*c["lonlat"])

    print(f"锚点 {len(doc.get('anchors') or [])} 个，仿射最大残差 {residual:.0f} m")
    for c in new:
        tag = "A" if c["level"] == 2 else "B"
        print(f"{c['id']:4s} {tag} lv{c['level']} {c['kind']:8s} {c['zh']:8s} "
              f"{c['lonlat'][0]:.5f},{c['lonlat'][1]:.5f}  {c['source']}")
    print(f"\n新增 {len(new)} 条（A 档 {sum(1 for c in new if c['level'] == 2)}，"
          f"B 档 {sum(1 for c in new if c['level'] == 3)}）")

    if not args.apply:
        if new:
            print("未写文件；加 --apply 冻结编号并写回 survey。")
        return 0
    if not new:
        print("没有需要导入的新地点。")
        return 0

    text = survey_path.read_text(encoding="utf-8")
    text = append_candidates(text, [candidate_block(c) for c in new])
    assignments = {}
    for c in new:
        for row in doc.get("labels") or []:
            if board_row_name(row) == c["zh"] and not row.get("poi"):
                assignments[str(row["seq"])] = c["id"]
    text = patch_labels(text, assignments)
    survey_path.write_text(text, encoding="utf-8")
    print(f"已写入 {survey_path}（{len(new)} 条，编号已冻结）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
