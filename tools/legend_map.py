#!/usr/bin/env python3
"""把导览牌的图例类别映射到 place.yaml 的 kind 与 legend.yaml 的图例项。

牌面是「别人怎么标」，数据是「我们怎么标」。这个工具把两边摊在一张表上，
算出哪些能直接沿用、哪些要补图例、哪些要新增 kind，并做一致性校验。

数据源是 `surveys/*.yaml`（一次调查一个文件）里的 `legend` / `labels` 段；
`place.yaml` 只提供生效的 kind 统计。合并规则与渲染一致：同 id 以
place.yaml 为准。

用法：
    # 出映射表（写到 reference/<survey-id>/，同时打印）
    .venv/bin/python tools/legend_map.py --place beijing/haidian/zizhuyuan

    # 只校验，不改文件；有结构性问题时返回非 0
    .venv/bin/python tools/legend_map.py --place beijing/haidian/zizhuyuan --check

    # 指定调查档案 / 输出目录
    .venv/bin/python tools/legend_map.py --place beijing/haidian/zizhuyuan \
        --survey surveys/2026-12-06_xiaodongmen.yaml --out /tmp

标记方式：只改 survey 文件里 `legend` 每条的 decision / kind / merge_into，
decision 有 adopt（已存在） / extend（数据在用、补进图层） / new / merge / skip。
再跑一次本工具即可，表会自动重算。

依赖：.venv（PyYAML）。不导入 wayfolio 包，避免和 pydantic 版本耦合。
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ("adopt", "extend", "new", "merge", "skip")


# ---------------------------------------------------------------- 读取

def find_survey(place_dir: Path) -> Path | None:
    """地点目录下 surveys/*.yaml，取文件名最新（即日期最近）的一份。"""
    candidates = sorted(place_dir.glob("surveys/*.yaml"))
    return candidates[-1] if candidates else None


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_kinds(place_yaml: Path, place_dir: Path) -> tuple[Counter, dict]:
    """place.yaml + surveys 候选 → (kind 计数, 名称→kind)。

    与渲染层的合并规则一致：同 id 以 place.yaml 为准，survey 只补缺。
    """
    data = load_yaml(place_yaml)
    pois = list(data.get("pois") or [])
    known = {p.get("id") for p in pois}
    for survey in sorted(place_dir.glob("surveys/*.yaml")):
        doc = load_yaml(survey)
        for candidate in doc.get("candidates") or []:
            pid = candidate.get("id")
            if pid in known:
                continue
            known.add(pid)
            pois.append(candidate)
    kinds: Counter = Counter()
    names: dict[str, str] = {}
    for poi in pois:
        kind = poi.get("kind") or "sight"
        kinds[kind] += 1
        names[poi.get("name") or poi.get("zh") or ""] = kind
    return kinds, names


def load_layers(path: Path) -> dict:
    """config/poi_layers.yaml → {kind: {icon, name, ...}}。"""
    return (load_yaml(path).get("layers") or {})


def load_legend_items(path: Path) -> dict:
    """legend.yaml → 图例里真正显示的分类项，key 为 category。"""
    if not path.exists():
        return {}
    data = load_yaml(path)
    items: dict = {}
    for cat in ((data.get("legend") or {}).get("categories") or {}).get("items") or []:
        key = cat.get("category") or (cat.get("layer") or "").split(".")[-1]
        if key:
            items[key] = cat
    for cat in ((data.get("legend") or {}).get("transit") or {}).get("items") or []:
        key = cat.get("category") or "metro"
        items.setdefault(key, cat)
    return items


def board_counts(labels: list[dict]) -> Counter:
    """survey 的 labels → 牌面各类别下的命名对象数。"""
    return Counter(row.get("category") or row.get("board_category") for row in labels)


# ---------------------------------------------------------------- 计算

def resolve_row(cat: dict, layers: dict, data_kinds: Counter, legend_items: dict) -> dict:
    """单条牌面类别的落点与状态。"""
    decision = cat.get("decision", "adopt")
    kind = cat.get("kind") or ""
    target = (cat.get("merge_into") or kind) if decision == "merge" else kind

    if decision == "skip":
        kind_state, legend_state, action = "—", "—", "不采纳"
    elif decision == "merge":
        kind_state = "图层有" if target in layers else ("数据有" if target in data_kinds else "缺失")
        legend_state = "图例有" if target in legend_items else "图例缺"
        action = f"并入 {target}"
    else:
        kind_state = "图层有" if kind in layers else ("数据有" if kind in data_kinds else "需新增")
        legend_state = "图例有" if kind in legend_items else "图例缺"
        if kind in layers and kind in legend_items:
            action = "直接沿用"
        elif kind in layers:
            action = "补图例"
        elif kind in data_kinds:
            action = "补图层+图例"
        else:
            action = "新增 kind"

    return {
        "kind_state": kind_state,
        "legend_state": legend_state,
        "action": action,
        "target": target,
        "in_data": data_kinds.get(target, 0) if decision != "skip" else 0,
        "in_layers": target in layers if decision != "skip" else False,
        "in_legend": target in legend_items if decision != "skip" else False,
    }


def validate(categories: list[dict], layers: dict, data_kinds: Counter) -> tuple[list[str], list[str]]:
    """结构性问题（errors）与提示（warnings）。"""
    errors, warnings = [], []
    seen = set()
    for cat in categories:
        zh = cat.get("zh") or "?"
        if zh in seen:
            errors.append(f"「{zh}」重复出现")
        seen.add(zh)

        decision = cat.get("decision", "")
        if decision not in DECISIONS:
            errors.append(f"「{zh}」decision={decision!r} 不在 {DECISIONS}")
            continue
        if decision == "skip":
            continue
        kind = cat.get("kind") or ""
        if not kind:
            errors.append(f"「{zh}」缺少 kind")
        if decision == "adopt" and kind not in layers:
            errors.append(f"「{zh}」adopt 但 kind={kind!r} 不在 poi_layers")
        if decision == "extend" and kind not in data_kinds:
            errors.append(f"「{zh}」extend 但 kind={kind!r} 在 place.yaml/surveys 里没有条目")
        if decision == "merge":
            target = cat.get("merge_into")
            if not target:
                errors.append(f"「{zh}」merge 但缺少 merge_into")
            elif target not in layers:
                warnings.append(f"「{zh}」merge 目标 {target!r} 不在 poi_layers")
        if decision == "new":
            if not cat.get("legend_label"):
                warnings.append(f"「{zh}」new 但没有 legend_label，图例文案待定")
            if not cat.get("icon_plan"):
                warnings.append(f"「{zh}」new 但没记 icon_plan（图标从哪来）")
    return errors, warnings


# ---------------------------------------------------------------- 输出

def render_markdown(categories, rows, layers, data_kinds, legend_items, board_total, survey_name) -> str:
    lines = []
    lines.append("# 牌面图例 → kind / 图例 映射表\n")
    lines.append(f"> 数据源：`{survey_name}`；由 `tools/legend_map.py` 生成。\n")
    lines.append("> 改 survey 的 `legend` 段后重跑即可。\n")

    summary = Counter(r["action"] for r in rows.values())
    lines.append("## 汇总\n")
    for key, n in sorted(summary.items(), key=lambda kv: -kv[1]):
        lines.append(f"- {key}：{n} 类")
    lines.append(f"- 牌面命名对象合计：{board_total}\n")

    lines.append("## 映射表\n")
    lines.append("| # | 牌面类别 | 牌面英文 | 牌面数 | 目标 kind | 数据条数 | kind 状态 | 图例状态 | 动作 | 备注 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for cat in categories:
        r = rows[cat["zh"]]
        note = (cat.get("note") or "").replace("|", "/")
        if cat.get("done"):
            note = f"{note}｜✅ {cat['done']}" if note else f"✅ {cat['done']}"
        if cat.get("icon_plan"):
            note = f"{note}｜图标：{cat['icon_plan']}" if note else f"图标：{cat['icon_plan']}"
        lines.append(
            f"| {cat.get('seq', '')} | {cat['zh']} | {cat.get('en', '')} | "
            f"{r['board_count']} | {r['target'] or '—'} | {r['in_data']} | "
            f"{r['kind_state']} | {r['legend_state']} | {r['action']} | {note} |"
        )
    lines.append("")

    # 词表缺口：数据里用了、图层/图例里没有的 kind
    missing_layer = {k: n for k, n in data_kinds.items() if k not in layers}
    missing_legend = {k: n for k, n in data_kinds.items() if k not in legend_items}
    lines.append("## 缺口\n")
    if missing_layer:
        lines.append("**place.yaml/surveys 用了但 poi_layers 没有的 kind**（渲染时没有图标/样式）：\n")
        for k, n in sorted(missing_layer.items(), key=lambda kv: -kv[1]):
            lines.append(f"- `{k}`：{n} 条")
        lines.append("")
    if missing_legend:
        lines.append("**place.yaml/surveys 用了但 legend.yaml 没有图例项**（图上有，图例里没有）：\n")
        for k, n in sorted(missing_legend.items(), key=lambda kv: -kv[1]):
            lines.append(f"- `{k}`：{n} 条")
        lines.append("")
    if not missing_layer and not missing_legend:
        lines.append("- 无。\n")

    lines.append("## 下一步\n")
    lines.append("1. 在 survey 的 `legend` 段逐条定 `decision`（adopt / new / merge / skip）。")
    lines.append("2. 跑 `--check`，把结构性问题清掉。")
    lines.append("3. `new` 的条目补齐图标（`assets/amap-icons/badges/*.png`）与图例文案。")
    lines.append("4. 改 kind 前，先用本表估算影响面（数据条数列）。")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- 主流程

def main() -> int:
    ap = argparse.ArgumentParser(description="牌面图例 ↔ kind / legend 映射表")
    ap.add_argument("--place", help="地点 id，如 beijing/haidian/zizhuyuan")
    ap.add_argument("--park", type=Path, help="直接给 place.yaml，绕过 --place")
    ap.add_argument("--legend", type=Path, help="legend.yaml，默认取 place 同目录")
    ap.add_argument("--layers", type=Path, default=ROOT / "config/poi_layers.yaml")
    ap.add_argument("--survey", type=Path, help="调查档案，默认取 surveys/ 下最新")
    ap.add_argument("--out", type=Path, help="输出目录，默认为 reference/<survey-id>/")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    # 解析地点
    if args.park:
        park = args.park
        place_dir = park.parent
    elif args.place:
        from wayfolio.place import resolve_place  # 延迟导入，--park 模式下不需要

        place = resolve_place(args.place)
        park, place_dir = place.park, place.dir
    else:
        ap.error("需要 --place 或 --park")

    survey_path = args.survey or find_survey(place_dir)
    if not survey_path:
        print(f"找不到调查档案：{place_dir}/surveys/*.yaml", file=sys.stderr)
        return 2
    if not park.exists():
        print(f"找不到 {park}", file=sys.stderr)
        return 2

    survey = load_yaml(survey_path)
    categories = survey.get("legend") or []
    if not categories:
        print(f"{survey_path} 里没有 legend 段", file=sys.stderr)
        return 2

    data_kinds, _ = load_kinds(park, place_dir)
    layers = load_layers(args.layers)
    legend_items = load_legend_items(args.legend or (place_dir / "legend.yaml"))
    counts = board_counts(survey.get("labels") or [])

    rows = {}
    for cat in categories:
        row = resolve_row(cat, layers, data_kinds, legend_items)
        row["board_count"] = counts.get(cat["zh"], cat.get("board_count", 0))
        rows[cat["zh"]] = row

    errors, warnings = validate(categories, layers, data_kinds)
    board_total = sum(r["board_count"] for r in rows.values())

    # 数据侧缺口，一并报出来
    missing = {k: n for k, n in data_kinds.items() if k not in layers or k not in legend_items}
    for k, n in missing.items():
        where = []
        if k not in layers:
            where.append("poi_layers")
        if k not in legend_items:
            where.append("legend.yaml")
        warnings.append(f"kind={k!r}（{n} 条）未登记于 {' 与 '.join(where)}")

    md = render_markdown(categories, rows, layers, data_kinds, legend_items, board_total, survey_path.name)

    if args.check:
        for w in warnings:
            print(f"WARN  {w}")
        for e in errors:
            print(f"ERROR {e}")
        print(f"\n{len(categories)} 类，{len(errors)} 错 / {len(warnings)} 提示")
        return 1 if errors else 0

    out_dir = args.out or (place_dir / "reference" / str(survey.get("id") or survey_path.stem))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "legend_mapping.md").write_text(md, encoding="utf-8")
    with (out_dir / "legend_mapping.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seq", "board_zh", "board_en", "board_count", "kind", "data_count",
                    "kind_state", "legend_state", "action", "decision", "note"])
        for cat in categories:
            r = rows[cat["zh"]]
            w.writerow([cat.get("seq", ""), cat["zh"], cat.get("en", ""), r["board_count"],
                        r["target"], r["in_data"], r["kind_state"], r["legend_state"],
                        r["action"], cat.get("decision", ""), cat.get("note", "")])

    print(md)
    if warnings:
        print("提示：")
        for w in warnings:
            print(f"  WARN {w}")
    if errors:
        print("错误：")
        for e in errors:
            print(f"  ERROR {e}")
        return 1
    print(f"已写入 {out_dir / 'legend_mapping.md'} 与 legend_mapping.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
