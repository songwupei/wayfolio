"""命令行入口。"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import typer

from . import __version__

app = typer.Typer(
    name="wayfolio",
    help="途册 Wayfolio —— 把公园与行程编译成 A4 册子与 A0 挂图。",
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


def _make_ir(
    park: Path,
    trip: Path,
    paper: str,
    basemap: str,
    style: Path,
    route: str,
    dpi: int = 150,
    lang: str = "zh",
    labels: str = "default",
    theme=None,
    poi_data=None,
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
):
    from .basemap import HOT_URL, AmapTileProvider, OsmFullProvider, OsmProvider, StubProvider, VectorProvider
    from .config import load_bundle
    from .grid import get_paper
    from .ir import build_ir
    from .models import load_park, load_trip, validate_pair
    from .planner import build_plan
    from .routing import AmapWalkingRouter, StraightRouter
    
    if theme is not None and basemap != "vector":
        raise ValueError("--theme 目前只支持 --basemap vector")

    paper_obj = get_paper(paper)
    import yaml
    layout_doc = {}
    if layout_path and Path(layout_path).exists():
        layout_doc = yaml.safe_load(Path(layout_path).read_text(encoding="utf-8")) or {}
    transit_cfg = (
        layout_doc.get("papers", {})
        .get(paper_obj.name.lower(), {})
        .get("transit", {})
    )
    transit_style = transit_cfg.get("style", "color")
    transit_labels = dict(transit_cfg.get("labels", {}))
    poi_cfg = (
        layout_doc.get("papers", {})
        .get(paper_obj.name.lower(), {})
        .get("pois", {})
    )
    road_cfg = layout_doc.get("road_labels", {})
    if transit_label_path and Path(transit_label_path).exists():
        doc = yaml.safe_load(Path(transit_label_path).read_text(encoding="utf-8")) or {}
        transit_labels.update(doc.get("transit_label", doc) or {})
    if basemap == "stub":
        provider = StubProvider()
    elif basemap == "osm":
        provider = OsmProvider()
    elif basemap == "osm-full":
        provider = OsmFullProvider()
    elif basemap == "osm-hot":
        provider = OsmProvider(
            url=HOT_URL,
            name="osm-hot",
            cache_key="hot",
            attribution="© OpenStreetMap contributors · HOT style",
            max_zoom=18,  # HOT 只出到 z18，z19 会超时/404
            timeout=12,
            shards="abc",
            workers=2,
            pause=1.0,
        )
    elif basemap == "amap":
        provider = AmapTileProvider()
    elif basemap == "amap-en":
        provider = AmapTileProvider(lang="en")
    elif basemap == "vector":
        provider = VectorProvider(
            theme=theme,
            poi_data=poi_data,
            amap_pois=(display or {}).get("amap_pois", True),
            amap_labels=(display or {}).get("amap_labels", True),
            transit_path=transit_path,
            transit=(display or {}).get("transit", True),
            transit_stations=(display or {}).get("transit_stations", True),
            visual_scale=paper_obj.visual_scale,
            transit_style=transit_style,
            transit_label_mode=transit_labels.get("mode", "auto"),
            transit_label_spacing=transit_labels.get("spacing", 400),
            transit_label_allow_overlap=transit_labels.get("allow_overlap", False),
            transit_label_size=transit_labels.get("text_size", 10),
            transit_label_font=transit_labels.get("font", "IBM Plex Sans"),
            transit_label_halo_width=transit_labels.get("halo_width", 1.6),
            transit_label_padding=transit_labels.get("padding", 2),
            transit_label_keep_upright=transit_labels.get("keep_upright", True),
            transit_label_placement=transit_labels.get("placement", "line"),
            transit_label_color=transit_labels.get("color", "line"),
            transit_label_halo_color=transit_labels.get("halo_color", "paper"),
            poi_icon_scale=poi_cfg.get("icon_scale", paper_obj.visual_scale),
            poi_label_scale=poi_cfg.get("label_scale", 1.0),
            road_label_max_per_name=road_cfg.get("max_per_name", 2),
        )
    else:
        raise ValueError(f"未知 basemap：{basemap}")

    park_obj = load_park(park)
    trip_obj = load_trip(trip)
    validate_pair(park_obj, trip_obj)

    if route == "straight":
        router = StraightRouter()
    elif route == "amap":
        router = AmapWalkingRouter()
        if not router.available:
            raise ValueError("--route amap 需要 AMAP_API_KEY_S")
    elif route == "auto":
        candidate = AmapWalkingRouter()
        router = candidate if candidate.available else StraightRouter()
    else:
        raise ValueError(f"未知 route：{route}")

    from .planner import build_poster_plan

    crs = "gcj02" if basemap in ("amap", "amap-en") else "wgs84"
    plan_obj = (
        build_poster_plan(park_obj, trip_obj, paper_obj, crs_name=crs, lang=lang, labels=labels, router=router)
        if paper_obj.mode == "poster"
        else build_plan(park_obj, trip_obj, paper_obj, crs_name=crs, router=router, lang=lang, labels=labels)
    )
    paper_cfg = f"config/paper_{paper_obj.name.lower()}.yaml"
    layers_cfg = "config/layers_poster.yaml" if paper_obj.mode == "poster" else "config/layers_booklet.yaml"
    bundle = load_bundle(
        Path(paper_cfg), Path(style), Path(layers_cfg), Path("config/vector.yaml")
    )
    if theme is not None:
        theme.apply_typst(bundle)
    poi_cfg = Path("config/poi_layers.yaml")
    if basemap == "vector" and poi_cfg.exists():
        import yaml

        layers = yaml.safe_load(poi_cfg.read_text(encoding="utf-8")).get("layers", {})
        bundle["poi_layers"] = {
            k: {
                "name": v.get("name", k),
                "color": v.get("color", "#6E7A6B"),
                "icon": v.get("icon", ""),
            }
            for k, v in layers.items()
            if v.get("enabled", True)
        }
    if poster_title not in ("full", "compact", "none"):
        raise ValueError("--poster-title 只能是 full / compact / none")
    if not 0 <= poster_title_opacity <= 1:
        raise ValueError("--poster-title-opacity 必须在 0–1")
    bundle["poster"] = {"title_mode": poster_title, "title_opacity": poster_title_opacity}
    if display is not None:
        bundle["display"] = display
    if card_path and Path(card_path).exists():
        import yaml

        doc = yaml.safe_load(Path(card_path).read_text(encoding="utf-8")) or {}
        bundle["card_content"] = doc.get("card", doc) or {}
    elif poster_path and Path(poster_path).exists():
        # 旧配置兼容：poster.yaml 同时含 card + footer
        import yaml

        doc = yaml.safe_load(Path(poster_path).read_text(encoding="utf-8")) or {}
        bundle["card_content"] = doc.get("poster", doc) or {}
    if footer_path and Path(footer_path).exists():
        import yaml

        doc = yaml.safe_load(Path(footer_path).read_text(encoding="utf-8")) or {}
        bundle["footer_content"] = doc.get("footer", doc) or {}
    if legend_path and Path(legend_path).exists():
        import yaml

        doc = yaml.safe_load(Path(legend_path).read_text(encoding="utf-8")) or {}
        bundle["legend_content"] = doc.get("legend", doc) or {}
    if layout_doc:
        bundle["layout_content"] = layout_doc
    if display and display.get("boundary"):
        from .boundary import attach_boundary

        boundary_file = boundary_path or (card_path.parent / "boundary.geojson" if card_path else None)
        if boundary_file:
            attach_boundary(plan_obj, boundary_file, crs_name=crs)
    ir = build_ir(plan_obj, provider, paper_obj, dpi=dpi, style=None, config=bundle)
    if theme is not None:
        ir["meta"]["theme"] = theme.id
    return ir, paper_obj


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


@app.command()
def doctor(
    network: bool = typer.Option(False, "--network", help="额外探测高德静态图与 OSM 瓦片。"),
) -> None:
    """检查 Python、Typst、字体、目录与密钥。"""
    from .doctor import run

    raise typer.Exit(run(network=network))


@app.command()
def plan(
    park: Path = typer.Option(Path("config/park_zizhuyuan.yaml"), "-p", "--park"),
    trip: Path = typer.Option(Path("config/trip_day1_2.yaml"), "-t", "--trip"),
    place_id: str | None = typer.Option(None, "--place", help="地点 id，如 beijing/haidian/zizhuyuan"),
    poster_title: str = typer.Option("compact", "--poster-title", help="A0 标题卡：full / compact / none"),
    poster_title_opacity: float = typer.Option(0.70, "--poster-title-opacity", help="A0 标题卡不透明度 0–1"),
    paper: str = typer.Option("a4", "--paper", help="a4 / a0 / a3"),
    basemap: str = typer.Option("stub", "--basemap", help="stub / osm / osm-hot / osm-full / amap / amap-en / vector"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    route: str = typer.Option("auto", "--route", help="auto / amap / straight"),
    lang_opt: str = typer.Option("auto", "--lang", help="auto / zh / en；auto 按底图判断"),
    labels: str = typer.Option("default", "--labels", help="default / all（all 收全部 POI 等级）"),
    theme_name: str | None = typer.Option(None, "--theme", help="vector 主题名或 JSON 路径"),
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
        ir, _ = _make_ir(
            park, trip, paper, basemap, style, route,
            lang=lang, labels=labels, theme=theme_obj, poi_data=poi_data,
            poster_title=poster_title, poster_title_opacity=poster_title_opacity,
            card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
            boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
            transit_label_path=transit_label_path,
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
    from .postprocess import add_bookmarks
    from .verify import verify as run_verify

    lang = resolve_lang(basemap, lang_opt)
    ir, paper_obj = _make_ir(
        park, trip, paper, basemap, style, route, dpi,
        lang=lang, labels=labels, theme=theme, poi_data=poi_data,
        poster_title=poster_title, poster_title_opacity=poster_title_opacity,
        card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
        boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
        transit_label_path=transit_label_path,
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
def build(
    park: Path = typer.Option(Path("config/park_zizhuyuan.yaml"), "-p", "--park"),
    trip: Path = typer.Option(Path("config/trip_day1_2.yaml"), "-t", "--trip"),
    place_id: str | None = typer.Option(None, "--place", help="地点 id，如 beijing/haidian/zizhuyuan"),
    poster_title: str = typer.Option("compact", "--poster-title", help="A0 标题卡：full / compact / none"),
    poster_title_opacity: float = typer.Option(0.70, "--poster-title-opacity", help="A0 标题卡不透明度 0–1"),
    paper: str = typer.Option("a4", "--paper", help="a4 / a0 / a3"),
    basemap: str = typer.Option("osm", "--basemap", help="osm / osm-hot / osm-full / amap / amap-en / vector / stub"),
    style: Path = typer.Option(Path("config/style_paper_b.yaml"), "--style"),
    route: str = typer.Option("auto", "--route", help="auto / amap / straight"),
    lang_opt: str = typer.Option("auto", "--lang", help="auto / zh / en；auto 按底图判断"),
    labels: str = typer.Option("default", "--labels", help="default / all（all 收全部 POI 等级）"),
    basemap_only: bool = typer.Option(False, "--basemap-only", help="只出满版底图，无网格/POI/图例"),
    theme_name: str | None = typer.Option(None, "--theme", help="vector 主题名或 JSON 路径"),
    all_themes: bool = typer.Option(False, "--all-themes", help="vector 全部主题各出一份"),
    out: Path | None = typer.Option(None, "-o", "--out"),
    dpi: int = typer.Option(150, "--dpi"),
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
                    skip_verify=skip_verify, theme=theme,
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
                skip_verify=skip_verify, theme=theme_obj,
                poi_data=poi_data, slug_override=slug_override, place_id=place_id,
                poster_title=poster_title, poster_title_opacity=poster_title_opacity,
                card_path=card_path, footer_path=footer_path, display=display, transit_path=transit_path,
                boundary_path=boundary_path, legend_path=legend_path, layout_path=layout_path,
                transit_label_path=transit_label_path,
            )
    except (ValueError, OSError) as exc:
        typer.echo(f"build 失败：{exc}", err=True)
        raise typer.Exit(2) from exc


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
