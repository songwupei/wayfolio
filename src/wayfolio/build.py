"""IR 构建服务：CLI 与编辑器共用。"""

from __future__ import annotations

from pathlib import Path


def resolve_theme_selection(theme, profiles, basemap):
    """选中主题与 profile：显式 --theme 优先，未指定时回落到 active。"""
    from .theme import load_theme

    requested = theme.id if theme is not None and basemap == "vector" else None
    profile = profiles.profile(requested) if requested else profiles.profile()
    selected = requested or (profiles.active if basemap == "vector" else None)
    if selected and (theme is None or theme.id != selected):
        theme = load_theme(selected)
    return theme, profile


def _filter_legend_by_drawn(legend_doc: dict, display: dict, plan_obj) -> dict:
    """图例只列图上真画了的类别：高德类别看 display，策展 POI 看页内实际点。"""
    if legend_doc.get("categories") is None:
        return legend_doc
    drawn: set[str] = set()
    if display.get("amap_pois", True):
        listed = display.get("amap_poi_categories")
        if listed:
            drawn |= {str(x) for x in listed}
    for page in getattr(plan_obj, "pages", []) or []:
        for q in getattr(page, "pois", []) or []:
            kind = q.get("kind")
            if kind:
                drawn.add(str(kind))
    for item in legend_doc["categories"].get("items") or []:
        cat = item.get("category")
        if cat and cat not in drawn:
            item["show"] = False
    return legend_doc


def make_ir(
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
    theme_override_path=None,
    labels_override_path=None,
    icon_style: str | None = None,
):
    from .basemap import HOT_URL, AmapTileProvider, OsmFullProvider, OsmProvider, StubProvider
    from .config import load_bundle
    from .grid import get_paper
    from .ir import build_ir
    from .models import load_park, load_trip, validate_pair
    from .planner import build_plan
    from .routing import AmapWalkingRouter, StraightRouter
    from .labels import load_labels_override
    from .legend_mask import apply_hidden
    from .theme import load_palette_override, load_theme
    from .theme_profiles import load_theme_profiles

    if labels_override_path is None and card_path:
        candidate = Path(card_path).parent / "labels_override.yaml"
        if candidate.exists():
            labels_override_path = candidate
    labels_override = load_labels_override(labels_override_path)

    if theme_override_path is None and card_path:
        candidate = Path(card_path).parent / "theme_override.yaml"
        if candidate.exists():
            theme_override_path = candidate
    profiles = load_theme_profiles(theme_override_path)
    # 显式 --theme 优先；profile 也跟着显式主题走，
    # 避免把 active 主题的 palette/display 套到别的主题上。
    theme, profile = resolve_theme_selection(theme, profiles, basemap)
    if icon_style == "auto":
        icon_style = None
    if icon_style is None and profile is not None:
        icon_style = getattr(profile, "icon_style", "auto")
    palette_override = (
        (profile.palette if profile is not None else load_palette_override(theme_override_path))
        if basemap == "vector"
        else {}
    )
    if palette_override and theme is not None:
        theme = theme.with_palette(palette_override)
    if profile is not None and profile.display:
        merged_display = dict(display or {})
        merged_display.update(profile.display.get(str(paper).lower(), {}) or {})
        display = merged_display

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
        from .basemap.vector import VectorProvider

        provider = VectorProvider(
            theme=theme,
            poi_data=poi_data,
            amap_pois=(display or {}).get("amap_pois", True),
            amap_labels=(display or {}).get("amap_labels", True),
            transit_path=transit_path,
            transit=(display or {}).get("transit", True),
            transit_stations=(display or {}).get("transit_stations", True),
            visual_scale=paper_obj.visual_scale,
            design_width=2000.0 if paper_obj.name == "A0" else 1028.0,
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
            labels_override=labels_override,
            amap_poi_levels=(display or {}).get("amap_poi_levels"),
            amap_poi_categories=(display or {}).get("amap_poi_categories"),
            transit_lines=(display or {}).get("transit_lines"),
            icon_style=icon_style,
            label_lang=lang,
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
        from .icons import resolve_style

        bundle["icon_theme"] = {
            "id": theme.id,
            "style": resolve_style(theme, icon_style),
        }
    elif palette_override:
        bundle.setdefault("style", {}).setdefault("palette", {}).update(palette_override)
    poi_cfg = Path("config/poi_layers.yaml")
    if basemap == "vector" and poi_cfg.exists():
        import yaml

        layers = yaml.safe_load(poi_cfg.read_text(encoding="utf-8")).get("layers", {})
        bundle["poi_layers"] = {
            k: {
                "name": v.get("name", k),
                "color": v.get("color", "#6E7A6B"),
                "icon": v.get("icon", ""),
                "map_icon": v.get("map_icon", False),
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
        card_doc = doc.get("card", doc) or {}
        if lang == "en":
            from .localize import localize_card

            card_doc = localize_card(card_doc, park_obj.park.name_en)
        bundle["card_content"] = card_doc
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
        legend_doc = doc.get("legend", doc) or {}
        if profile is not None:
            legend_doc = apply_hidden(legend_doc, profile.legend_hidden)
        legend_doc = _filter_legend_by_drawn(legend_doc, display or {}, plan_obj)
        if theme is not None:
            from .icons import rewrite_legend_icons

            legend_doc = rewrite_legend_icons(legend_doc, theme, icon_style)
        if lang == "en":
            from .localize import localize_legend

            legend_doc = localize_legend(legend_doc)
        bundle["legend_content"] = legend_doc
    if layout_doc:
        if lang == "en":
            # 英文标题更宽：A3 54pt 会顶出 102mm 卡片，按 0.92 收一档。
            for paper_cfg in (layout_doc.get("papers") or {}).values():
                title_cfg = paper_cfg.get("title") or {}
                if title_cfg.get("size_pt"):
                    title_cfg["size_pt"] = round(float(title_cfg["size_pt"]) * 0.92, 1)
                subtitle_cfg = paper_cfg.get("subtitle") or {}
                if subtitle_cfg.get("size_pt"):
                    subtitle_cfg["size_pt"] = round(float(subtitle_cfg["size_pt"]) * 0.8, 1)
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
