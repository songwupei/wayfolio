"""命令行入口。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import typer

from . import __version__
from .build import make_ir

app = typer.Typer(
    name="wayfolio",
    help="途册 Wayfolio —— 把公园与行程编译成 A4 册子与 A3/A0 挂图。",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"wayfolio {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="显示版本后退出。"
    ),
) -> None:
    """途册 Wayfolio。"""


LANGS = ("auto", "zh", "en")


def resolve_lang(basemap: str, lang: str) -> str:
    """auto：底图名以 -en 结尾就是英文版，否则中文版。"""
    if lang not in LANGS:
        raise ValueError(f"未知语言：{lang}（可选 {', '.join(LANGS)}）")
    if lang == "auto":
        return "en" if basemap.endswith("-en") else "zh"
    return lang


def lang_suffix(basemap: str, lang: str) -> str:
    """文件名里的语言后缀；底图名已带 -en 时不重复。"""
    return "_en" if lang == "en" and not basemap.endswith("-en") else ""


def output_name(stem: str, paper: str, basemap: str, lang: str) -> str:
    return f"{stem}_{paper.lower()}_{basemap}{lang_suffix(basemap, lang)}.pdf"


themes_app = typer.Typer(help="vector 主题清单与预览。", no_args_is_help=True)
app.add_typer(themes_app, name="themes")


@themes_app.command("list")
def themes_list() -> None:
    """列出 themes/vector 下可用主题。"""
    from .theme import available_themes

    for theme in available_themes():
        flag = "" if theme.print_safe else "  [非印刷安全]"
        typer.echo(f"{theme.id:28s} {theme.name}{flag}")
        if theme.description:
            typer.echo(f"{'':28s} {theme.description}")


@themes_app.command("show")
def themes_show(name: str = typer.Argument(..., help="主题名或 JSON 路径")) -> None:
    """打印一个主题的完整调色板。"""
    from .theme import load_theme

    try:
        theme = load_theme(name)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    typer.echo(json.dumps({
        "id": theme.id,
        "name": theme.name,
        "description": theme.description,
        "print_safe": theme.print_safe,
        "palette": theme.palette,
    }, ensure_ascii=False, indent=2))


config_app = typer.Typer(help="配置校验与快照。", no_args_is_help=True)
app.add_typer(config_app, name="config")


@config_app.command("validate")
def config_validate(
    paper: Path = typer.Option(Path("config/paper_a4.yaml"), "--paper"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    layers: Path = typer.Option(Path("config/layers_booklet.yaml"), "--layers"),
    vector: Path | None = typer.Option(Path("config/vector.yaml"), "--vector"),
) -> None:
    """校验 paper / style / layers / vector 配置。"""
    from .config import load_bundle

    try:
        bundle = load_bundle(paper, style, layers, vector)
        w, h = bundle["paper"]["content"]
    except Exception as exc:  # noqa: BLE001 - 校验命令需要展示所有错误
        typer.echo(f"配置无效：{exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(
        f"OK：{bundle['paper']['id']} 版心 {w:.1f}×{h:.1f}mm，"
        f"{bundle['style']['id']}，{len(bundle['layers']['order'])} 个图层"
    )


@config_app.command("show")
def config_show(
    paper: Path = typer.Option(Path("config/paper_a4.yaml"), "--paper"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    layers: Path = typer.Option(Path("config/layers_booklet.yaml"), "--layers"),
    vector: Path | None = typer.Option(Path("config/vector.yaml"), "--vector"),
) -> None:
    """打印解析后的配置快照。"""
    from .config import load_bundle

    try:
        bundle = load_bundle(paper, style, layers, vector)
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"配置无效：{exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(json.dumps(bundle, ensure_ascii=False, indent=2))


source_app = typer.Typer(help="矢量源数据区域包（FlatGeobuf）。", no_args_is_help=True)
app.add_typer(source_app, name="source")


def _load_vector_config(path: Path) -> dict:
    import yaml

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not data.get("datasets"):
        raise ValueError(f"{path} 没有 datasets")
    return data


@source_app.command("pack")
def source_pack(
    region: str | None = typer.Option(None, "--region", "-r", help="区域名；省略则构建全部区域"),
    refresh: bool = typer.Option(False, "--refresh", help="强制重建"),
    vector: Path = typer.Option(Path("config/vector.yaml"), "--vector"),
    regions: Path = typer.Option(Path("config/source_regions.yaml"), "--regions"),
    cache_dir: Path = typer.Option(Path("cache/sources"), "--cache-dir"),
) -> None:
    """构建/复用区域源包。"""
    from .source import build_region, load_regions

    try:
        cfg = _load_vector_config(vector)
        names = [region] if region else sorted(load_regions(regions))
    except Exception as exc:  # noqa: BLE001 - CLI 需要展示配置错误
        typer.echo(f"source pack 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    if not names:
        typer.echo("没有配置区域；先编辑 config/source_regions.yaml。", err=True)
        raise typer.Exit(2)
    for name in names:
        try:
            result = build_region(
                name,
                cfg,
                regions_path=regions,
                cache_dir=cache_dir,
                refresh=refresh,
                log=lambda message: typer.echo(message, err=True),
            )
        except Exception as exc:  # noqa: BLE001
            typer.echo(f"{name}: 失败：{exc}", err=True)
            raise typer.Exit(2) from exc
        action = "复用" if result.reused else "构建"
        typer.echo(
            f"{name}: {action} {result.dir.name}，"
            f"{len(result.manifest['datasets'])} 个数据集，"
            f"{result.size_bytes / 1024 / 1024:.2f} MB，"
            f"{result.elapsed_s:.1f}s"
        )


@source_app.command("status")
def source_status(
    vector: Path = typer.Option(Path("config/vector.yaml"), "--vector"),
    regions: Path = typer.Option(Path("config/source_regions.yaml"), "--regions"),
    cache_dir: Path = typer.Option(Path("cache/sources"), "--cache-dir"),
) -> None:
    """列出区域包、体积和源数据状态。"""
    from .source import status_all

    try:
        cfg = _load_vector_config(vector)
        rows = status_all(cfg, regions_path=regions, cache_dir=cache_dir)
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"source status 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    if not rows:
        typer.echo("没有配置区域。")
        return
    for row in rows:
        generation = row["generation"] or "-"
        size = f"{row['bytes'] / 1024 / 1024:.2f} MB" if row["bytes"] else "-"
        typer.echo(
            f"{row['region']:16s} {row['status']:11s} {generation:30s} "
            f"{row['datasets']} 个数据集  {size}"
        )
        for name, reason in row.get("stale") or []:
            typer.echo(f"  stale: {name}（{reason}）")
        for name, reason in row.get("unavailable") or []:
            typer.echo(f"  unavailable: {name}（{reason}）")


@source_app.command("check")
def source_check(
    region: str | None = typer.Option(None, "--region", "-r", help="区域名；省略则检查全部"),
    strict: bool = typer.Option(False, "--strict", help="源不可用也算失败"),
    vector: Path = typer.Option(Path("config/vector.yaml"), "--vector"),
    regions: Path = typer.Option(Path("config/source_regions.yaml"), "--regions"),
    cache_dir: Path = typer.Option(Path("cache/sources"), "--cache-dir"),
) -> None:
    """检查源包是否存在、是否落后于外部 GPKG。"""
    from .source import check_region, load_regions

    try:
        cfg = _load_vector_config(vector)
        names = [region] if region else sorted(load_regions(regions))
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"source check 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    if not names:
        typer.echo("没有配置区域。", err=True)
        raise typer.Exit(2)
    bad = False
    for name in names:
        try:
            row = check_region(name, cfg, regions_path=regions, cache_dir=cache_dir)
        except Exception as exc:  # noqa: BLE001
            typer.echo(f"{name}: 失败：{exc}", err=True)
            bad = True
            continue
        status = row["status"]
        if status == "ok":
            typer.echo(f"{name}: ok（{row['generation']}）")
        elif status == "missing":
            typer.echo(f"{name}: missing", err=True)
            bad = True
        elif status == "stale":
            typer.echo(f"{name}: stale（{row['generation']}）", err=True)
            for item, reason in row["stale"]:
                typer.echo(f"  - {item}: {reason}", err=True)
            bad = True
        else:
            typer.echo(
                f"{name}: 源不可用，无法校验（沿用 {row['generation']}）", err=True
            )
            if strict:
                bad = True
    if bad:
        raise typer.Exit(1)


cache_app = typer.Typer(help="渲染缓存（cache/vector）管理；不动 cache/sources。", no_args_is_help=True)
app.add_typer(cache_app, name="cache")


@cache_app.command("status")
def cache_status(
    cache_dir: Path = typer.Option(Path("cache/vector"), "--cache-dir"),
) -> None:
    """查看渲染缓存目录数、体积和最大目录。"""
    from .cache_admin import scan_render_cache

    entries = scan_render_cache(cache_dir)
    if not entries:
        typer.echo("没有渲染缓存。")
        return
    total = sum(item.size for item in entries)
    manifested = sum(1 for item in entries if item.has_manifest)
    groups = {item.group for item in entries}
    typer.echo(
        f"渲染目录 {len(entries)} 个，合计 {total / 1024 / 1024:.1f} MB；"
        f"{manifested} 个有 manifest，{len(groups)} 个 bbox/px 组。"
    )
    for item in sorted(entries, key=lambda entry: entry.size, reverse=True)[:5]:
        typer.echo(
            f"  {item.dir.name}  {item.size / 1024 / 1024:7.2f} MB  "
            f"{item.theme or '-'}  {item.last_used_iso}"
        )


@cache_app.command("prune")
def cache_prune(
    max_gb: float | None = typer.Option(
        None, "--max-gb", min=0, help="总大小上限（GB）；不传则只按每组保留数"
    ),
    keep: int = typer.Option(3, "--keep", min=1, help="每个 bbox/px 组保留最近几份"),
    protect_minutes: int = typer.Option(
        10, "--protect-minutes", min=0, help="最近 N 分钟内的目录不删"
    ),
    yes: bool = typer.Option(False, "--yes", help="真正删除；默认 dry-run"),
    cache_dir: Path = typer.Option(Path("cache/vector"), "--cache-dir"),
) -> None:
    """按组保留 + 总大小上限清理 cache/vector；默认 dry-run。"""
    from .cache_admin import plan_prune, prune_render_cache, scan_render_cache

    entries = scan_render_cache(cache_dir)
    if not entries:
        typer.echo("没有渲染缓存。")
        return
    max_bytes = int(max_gb * 1024**3) if max_gb is not None else None
    plan = plan_prune(
        entries,
        keep_per_group=keep,
        max_bytes=max_bytes,
        protect_minutes=protect_minutes,
    )
    cap = f"，上限 {max_gb:.2f} GB" if max_gb is not None else ""
    typer.echo(
        f"扫描 {len(entries)} 个目录，{plan.total_bytes / 1024 / 1024:.1f} MB；"
        f"每组保留 {keep} 份{cap}。"
    )
    if not plan.delete:
        typer.echo("没有需要删除的目录。")
        return
    typer.echo(
        f"计划删除 {len(plan.delete)} 个目录，释放 "
        f"{plan.freed_bytes / 1024 / 1024:.1f} MB；"
        f"剩余 {plan.after_bytes / 1024 / 1024:.1f} MB。"
    )
    result = prune_render_cache(
        plan, cache_dir, dry_run=not yes, log=lambda message: typer.echo(message)
    )
    for path, error in result.errors:
        typer.echo(f"跳过 {path}: {error}", err=True)
    if max_bytes is not None and plan.after_bytes > max_bytes:
        typer.echo(
            f"注意：受保护目录或每组保留数限制，剩余仍高于上限 "
            f"{max_bytes / 1024 / 1024 / 1024:.2f} GB。",
            err=True,
        )
    if yes:
        typer.echo(f"已删除 {len(result.deleted)} 个目录，释放 {result.freed_bytes / 1024 / 1024:.1f} MB。")
    else:
        typer.echo("dry-run：未删除；确认后加 --yes 执行。")


@app.command()
def init(
    dest: Path = typer.Argument(Path("."), help="工作区目录"),
    force: bool = typer.Option(False, "--force", help="覆盖非空目录里的模板文件"),
) -> None:
    """从内置模板创建一个 wayfolio 工作区。"""
    from .workspace import init_workspace

    try:
        path = init_workspace(dest, force=force)
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"init 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"工作区已创建：{path}")
    typer.echo("下一步：")
    typer.echo(f"  wayfolio --root {path} demo --basemap osm")
    typer.echo(f"  wayfolio --root {path} build --place demo/park --paper a3 --basemap osm")


@app.command()
def demo(
    paper: str = typer.Option("a3", "--paper", help="a4 / a3 / a0"),
    basemap: str = typer.Option("osm", "--basemap", help="osm / stub"),
    reset: bool = typer.Option(False, "--reset", help="重建示例工作区"),
) -> None:
    """创建/复用示例工作区，并直接出一张 PDF。"""
    from .workspace import demo_workspace

    try:
        workspace = demo_workspace(reset=reset)
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"demo 工作区失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    command = [
        sys.executable,
        "-m",
        "wayfolio",
        "--root",
        str(workspace),
        "build",
        "--place",
        "demo/park",
        "--paper",
        paper,
        "--basemap",
        basemap,
        "--route",
        "straight",
    ]
    typer.echo("运行：" + " ".join(command))
    result = subprocess.run(command, cwd=workspace)
    raise typer.Exit(result.returncode)


@app.command()
def doctor(
    network: bool = typer.Option(False, "--network", help="额外探测高德静态图与 OSM 瓦片。"),
) -> None:
    """检查 Python、Typst、字体、目录与密钥。"""
    from .doctor import run

    raise typer.Exit(run(network=network))


@app.command()
def plan(
    park: Path = typer.Option(Path("examples/workspace/data/demo/place.yaml"), "-p", "--park"),
    trip: Path = typer.Option(Path("examples/workspace/data/demo/trip.yaml"), "-t", "--trip"),
    place_id: str | None = typer.Option(None, "--place", help="地点 id，如 demo/park"),
    poster_title: str = typer.Option("compact", "--poster-title", help="挂图标题卡：full / compact / none"),
    poster_title_opacity: float = typer.Option(0.70, "--poster-title-opacity", help="挂图标题卡不透明度 0–1"),
    paper: str = typer.Option("a4", "--paper", help="a4 / a3 / a0"),
    basemap: str = typer.Option("stub", "--basemap", help="stub / osm / osm-hot / osm-full / amap / amap-en / vector"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    route: str = typer.Option("auto", "--route", help="auto / amap / straight"),
    lang_opt: str = typer.Option("auto", "--lang", help="auto / zh / en；auto 按底图判断"),
    labels: str = typer.Option("default", "--labels", help="default / all（all 收全部 POI 等级）"),
    theme_name: str | None = typer.Option(None, "--theme", help="vector 主题名或 JSON 路径"),
    icon_style: str | None = typer.Option(None, "--icon-style", help="badge / ring / 跟随主题"),
    out: Path = typer.Option(Path("cache/ir.json"), "--out"),
) -> None:
    """只生成 IR，便于调试与校验。"""
    from .ir import validate_ir, write_ir
    from .place import resolve_place
    from .theme import load_theme

    poi_data = None
    card_path = None
    footer_path = None
    poster_path = None
    display = None
    transit_path = None
    boundary_path = None
    legend_path = None
    layout_path = None
    transit_label_path = None
    if place_id:
        try:
            place = resolve_place(place_id)
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        park, trip = place.park, place.trip
        poi_data = place.pois
        card_path = place.card
        footer_path = place.footer
        transit_path = place.transit
        boundary_path = place.boundary
        legend_path = place.legend
        layout_path = place.layout
        transit_label_path = place.transit_label
        from .display import load_display

        display = load_display(place.display, paper)

    try:
        lang = resolve_lang(basemap, lang_opt)
        theme_obj = load_theme(theme_name) if theme_name else None
        ir, _ = make_ir(
            park, trip, paper, basemap, style, route,
            lang=lang, labels=labels, theme=theme_obj, poi_data=poi_data,
            poster_title=poster_title, poster_title_opacity=poster_title_opacity,
            card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
            boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
            transit_label_path=transit_label_path, icon_style=icon_style,
        )
        problems = validate_ir(ir)
        if problems:
            typer.echo("IR 校验失败：", err=True)
            for item in problems:
                typer.echo(f"  - {item}", err=True)
            raise typer.Exit(2)
        write_ir(ir, out)
    except (ValueError, OSError) as exc:
        typer.echo(f"plan 失败：{exc}", err=True)
        raise typer.Exit(2) from exc

    meta = ir["meta"]
    typer.echo(
        f"IR 已写入 {out}：{meta['page_count']} 页（正文 {meta['body_page_count']}），"
        f"{meta['paper']} / {meta['crs']} / {meta.get('lang', 'zh')} / "
        f"路线 {meta['route_source']} / {meta['attribution']}"
    )


def _build_once(
    *,
    park: Path,
    trip: Path,
    paper: str,
    basemap: str,
    style: Path,
    route: str,
    lang_opt: str,
    labels: str,
    basemap_only: bool,
    out: Path | None,
    dpi: int,
    skip_verify: bool,
    draft: bool = False,
    icon_style: str | None = None,
    theme=None,
    poi_data=None,
    slug_override: str | None = None,
    place_id: str | None = None,
    poster_title: str = "compact",
    poster_title_opacity: float = 0.70,
    card_path=None,
    footer_path=None,
    poster_path=None,
    display=None,
    transit_path=None,
    boundary_path=None,
    legend_path=None,
    layout_path=None,
    transit_label_path=None,
) -> Path:
    from .ir import validate_ir, write_ir
    from .postprocess import add_bookmarks, stamp_draft
    from .verify import verify as run_verify

    lang = resolve_lang(basemap, lang_opt)
    ir, paper_obj = make_ir(
        park, trip, paper, basemap, style, route, dpi,
        lang=lang, labels=labels, theme=theme, poi_data=poi_data,
        poster_title=poster_title, poster_title_opacity=poster_title_opacity,
        card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
        boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
        transit_label_path=transit_label_path, icon_style=icon_style,
    )
    problems = validate_ir(ir)
    if problems:
        raise ValueError("；".join(problems))
    suffix = lang_suffix(basemap, lang)
    label_suffix = "_all" if labels == "all" else ""
    plain_suffix = "_basemap" if basemap_only else ""
    theme_suffix = f"_{theme.id}" if theme is not None else ""
    if basemap_only:
        ir["meta"]["basemap_only"] = True
    ir_path = (
        Path("cache")
        / f"ir_{paper_obj.name.lower()}_{basemap}{suffix}{label_suffix}{plain_suffix}{theme_suffix}.json"
    )
    write_ir(ir, ir_path)

    slug = slug_override or park.stem.removeprefix("park_") or "mapbook"
    if place_id:
        folder = Path("out") / Path(*[p.capitalize() for p in place_id.split("/")])
        folder = folder / paper_obj.name.lower()
        if basemap_only:
            folder = folder / "basemap"
        name = basemap
        if lang == "en" and not basemap.endswith("-en"):
            name += "_en"
        if theme is not None:
            name += f"_{theme.id}"
        if labels == "all":
            name += "-all"
        if basemap_only:
            name += "_basemap"
        target = out or (folder / f"{name}.pdf")
    else:
        if basemap_only:
            base = Path("out") / (
                f"{slug}_{paper_obj.name.lower()}_{basemap}"
                f"{lang_suffix(basemap, lang)}_basemap"
            )
        else:
            base = Path("out") / output_name(slug, paper_obj.name, basemap, lang)
            base = base.with_suffix("")
        target = out or base.with_name(base.name + theme_suffix).with_suffix(".pdf")
    if out is None and dpi != 150:
        # 150dpi 是默认产物名；300dpi 等加后缀，避免覆盖正式版。
        target = target.with_name(f"{target.stem}_{dpi}dpi{target.suffix}")
    if draft:
        target = target.with_name(f"{target.stem}_draft{target.suffix}")
    target.parent.mkdir(parents=True, exist_ok=True)

    typst = shutil.which("typst")
    if not typst:
        raise ValueError("找不到 typst，可先安装或检查 PATH。")
    if basemap_only:
        template = "typst/basemap.typ"
    else:
        if paper_obj.name == "A3":
            template = "typst/poster_a3.typ"
        elif paper_obj.mode == "poster":
            template = "typst/poster.typ"
        else:
            template = "typst/main.typ"
    cmd = [
        typst, "compile", template, str(target),
        "--input", f"ir_path={ir_path}", "--root", ".",
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise ValueError("Typst 编译失败：\n" + (exc.stderr or "")[:2000]) from exc

    add_bookmarks(target, ir)
    if draft:
        stamp_draft(target)
    meta = ir["meta"]
    typer.echo(
        f"已生成 {target}：{meta['page_count']} 页，{meta.get('lang', 'zh')} 版，"
        f"路线 {meta['route_source']}，书签已写入"
    )

    if not skip_verify:
        ok, issues = run_verify(target, ir)
        if not ok:
            raise ValueError("verify 发现问题：\n" + "\n".join(f"  - {item}" for item in issues))
        typer.echo("verify：全部通过")
    return target


@app.command()
def editor(
    place_id: str = typer.Option("demo/park", "--place"),
    paper: str = typer.Option("a3", "--paper", help="a3 / a0"),
    theme_name: str = typer.Option("mediterranean_summer_plus", "--theme"),
    basemap: str = typer.Option("vector", "--basemap", help="vector / osm / stub"),
    port: int = typer.Option(8765, "--port"),
    dpi: int = typer.Option(150, "--dpi"),
    no_browser: bool = typer.Option(False, "--no-browser"),
) -> None:
    """启动本地版式编辑器（拖拽 → 预览 → 写回 YAML）。"""
    try:
        from .editor.server import run
    except ImportError as exc:
        typer.echo('缺少编辑器依赖：uv pip install -e ".[editor]"', err=True)
        raise typer.Exit(2) from exc
    try:
        run(
            place_id=place_id, paper=paper, theme_name=theme_name,
            basemap=basemap, port=port, dpi=dpi, open_browser=not no_browser,
        )
    except (ValueError, OSError, RuntimeError) as exc:
        typer.echo(f"editor 启动失败：{exc}", err=True)
        raise typer.Exit(2) from exc


@app.command()
def build(
    park: Path = typer.Option(Path("examples/workspace/data/demo/place.yaml"), "-p", "--park"),
    trip: Path = typer.Option(Path("examples/workspace/data/demo/trip.yaml"), "-t", "--trip"),
    place_id: str | None = typer.Option(None, "--place", help="地点 id，如 demo/park"),
    poster_title: str = typer.Option("compact", "--poster-title", help="挂图标题卡：full / compact / none"),
    poster_title_opacity: float = typer.Option(0.70, "--poster-title-opacity", help="挂图标题卡不透明度 0–1"),
    paper: str = typer.Option("a4", "--paper", help="a4 / a3 / a0"),
    basemap: str = typer.Option("osm", "--basemap", help="osm / osm-hot / osm-full / amap / amap-en / vector / stub"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    route: str = typer.Option("auto", "--route", help="auto / amap / straight"),
    lang_opt: str = typer.Option("auto", "--lang", help="auto / zh / en；auto 按底图判断"),
    labels: str = typer.Option("default", "--labels", help="default / all（all 收全部 POI 等级）"),
    basemap_only: bool = typer.Option(False, "--basemap-only", help="只出满版底图，无网格/POI/图例"),
    theme_name: str | None = typer.Option(None, "--theme", help="vector 主题名或 JSON 路径"),
    icon_style: str | None = typer.Option(None, "--icon-style", help="badge / ring / 跟随主题"),
    all_themes: bool = typer.Option(False, "--all-themes", help="vector 全部主题各出一份"),
    out: Path | None = typer.Option(None, "-o", "--out"),
    dpi: int = typer.Option(150, "--dpi"),
    draft: bool = typer.Option(False, "--draft", help="加 DRAFT 水印，输出 *_draft.pdf"),
    skip_verify: bool = typer.Option(False, "--skip-verify"),
) -> None:
    """一条命令：IR → Typst → 书签 → 校验。"""
    from .place import resolve_place
    from .theme import available_themes, load_theme

    poi_data = None
    poster_path = None
    display = None
    transit_path = None
    boundary_path = None
    legend_path = None
    layout_path = None
    transit_label_path = None
    slug_override = None
    if place_id:
        try:
            place = resolve_place(place_id)
        except ValueError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(2) from exc
        park, trip = place.park, place.trip
        poi_data = place.pois
        card_path = place.card
        footer_path = place.footer
        transit_path = place.transit
        boundary_path = place.boundary
        legend_path = place.legend
        layout_path = place.layout
        transit_label_path = place.transit_label
        from .display import load_display

        display = load_display(place.display, paper)
        slug_override = place.id.split("/")[-1]

    if all_themes and theme_name:
        typer.echo("--theme 与 --all-themes 不能同时使用。", err=True)
        raise typer.Exit(2)
    if all_themes and out is not None:
        typer.echo("--all-themes 不能配合 -o/--out。", err=True)
        raise typer.Exit(2)

    try:
        if all_themes:
            if basemap != "vector":
                raise ValueError("--all-themes 只支持 --basemap vector")
            for theme in available_themes():
                _build_once(
                    park=park, trip=trip, paper=paper, basemap=basemap,
                    style=style, route=route, lang_opt=lang_opt, labels=labels,
                    basemap_only=basemap_only, out=None, dpi=dpi,
                    skip_verify=skip_verify, draft=draft, icon_style=icon_style, theme=theme,
                    poi_data=poi_data, slug_override=slug_override, place_id=place_id,
                    poster_title=poster_title, poster_title_opacity=poster_title_opacity,
                    card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
                    boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
                    transit_label_path=transit_label_path,
                )
        else:
            theme_obj = load_theme(theme_name) if theme_name else None
            _build_once(
                park=park, trip=trip, paper=paper, basemap=basemap,
                style=style, route=route, lang_opt=lang_opt, labels=labels,
                basemap_only=basemap_only, out=out, dpi=dpi,
                skip_verify=skip_verify, draft=draft, icon_style=icon_style, theme=theme_obj,
                poi_data=poi_data, slug_override=slug_override, place_id=place_id,
                poster_title=poster_title, poster_title_opacity=poster_title_opacity,
                card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
                boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
                transit_label_path=transit_label_path,
            )
    except (ValueError, OSError) as exc:
        typer.echo(f"build 失败：{exc}", err=True)
        raise typer.Exit(2) from exc


@app.command("build-set")
def build_set(
    edition: str | None = typer.Option(
        None, "--edition", help="edition 名称；默认读 config/editions.yaml 的 default"
    ),
    place_id: str | None = typer.Option(
        None, "--place", help="地点 id，如 beijing/haidian/yuyuantan"
    ),
    route: str = typer.Option("amap", "--route", help="auto / amap / straight"),
    only: str | None = typer.Option(None, "--only", help="只跑这些底图，逗号分隔"),
    dry_run: bool = typer.Option(False, "--dry-run", help="只打印命令，不构建"),
    strict: bool = typer.Option(False, "--strict", help="任一失败即返回非零"),
    report: Path | None = typer.Option(None, "--report", help="报告路径"),
    config: Path = typer.Option(
        Path("config/editions.yaml"), "--config", help="edition 配置文件"
    ),
) -> None:
    """按 edition 一次生成多底图 / 多 DPI。"""
    from .build_set import EditionError, get_edition, run_edition

    if not place_id:
        typer.echo(
            "build-set 需要 --place，例如 --place beijing/haidian/yuyuantan",
            err=True,
        )
        raise typer.Exit(2)
    try:
        selected = get_edition(edition, config)
        code = run_edition(
            selected,
            place_id,
            route=route,
            only=only,
            dry_run=dry_run,
            strict=strict,
            report_path=report,
        )
    except (EditionError, OSError, ValueError) as exc:
        typer.echo(f"build-set 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    raise typer.Exit(code)


@app.command()
def verify(
    pdf: Path = typer.Argument(..., help="待校验的 PDF。"),
    ir: Path = typer.Option(..., "--ir", help="对应的 IR JSON。"),
) -> None:
    """校验页数、书签、导航页码、DPI、空白页与字体。"""
    from .verify import verify as run_verify

    try:
        data = json.loads(ir.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        typer.echo(f"读 IR 失败：{exc}", err=True)
        raise typer.Exit(2) from exc
    ok, issues = run_verify(pdf, data)
    if ok:
        typer.echo(f"{pdf}：全部通过")
        return
    typer.echo(f"{pdf}：{len(issues)} 个问题", err=True)
    for item in issues:
        typer.echo(f"  - {item}", err=True)
    raise typer.Exit(1)
