// 途册 Wayfolio · A0 单张挂图
// 编译：typst compile typst/poster.typ out/zizhuyuan_a0_osm.pdf \
//         --input ir_path=cache/ir_a0_osm.json --root .

#let ir = json("/" + sys.inputs.ir_path)
#let meta = ir.meta
#let i18n = meta.at("i18n", default: (:))
#let p = ir.pages.at(0)
#let cfg = meta.at("config", default: (:))
#let display = cfg.at("display", default: (:))
// A3: 版面按 A0 版心等比缩放，字号用较温和的 type scale
#let gs = 0.342
#let ts = 0.75
#let pm = cfg.paper
#let pal = cfg.at("style", default: (:)).at("palette", default: (:))
#let fonts = cfg.at("style", default: (:)).at("fonts", default: (:))
#let paper = rgb(pal.at("paper", default: "#F7F3EA"))
#let ink = rgb(pal.at("ink", default: "#1E2A22"))
#let green = rgb(pal.at("green", default: "#3C6E52"))
#let accent = rgb(pal.at("accent", default: "#B65C3A"))
#let muted = rgb(pal.at("muted", default: "#6E7A6B"))
#let serif = fonts.at("text", default: (:)).at("family", default: ("Noto Serif CJK SC",))
#let sans = fonts.at("label", default: (:)).at("family", default: ("Noto Sans CJK SC",))
#let display-font = fonts.at("display", default: (:)).at("family", default: serif)

// 设计 token：A0/A3 独立字号、字体、图例尺寸
#let layout = cfg.at("layout_content", default: (:))
#let lay = layout.at("papers", default: (:)).at(lower(meta.at("paper", default: "A0")), default: (:))
#let lfonts = layout.at("fonts", default: (:))
#let body-font = lfonts.at("body", default: serif)
#let label-font = lfonts.at("label", default: sans)
#let title-cfg-lay = lay.at("title", default: (:))
#let title-font = title-cfg-lay.at("font", default: lfonts.at("title", default: display-font))
#let title-size = title-cfg-lay.at("size_pt", default: 80) * 1pt
#let title-weight = title-cfg-lay.at("weight", default: 400)
#let title-tracking = title-cfg-lay.at("tracking_em", default: 0.0) * 1em
#let subtitle-size = lay.at("subtitle", default: (:)).at("size_pt", default: 27) * 1pt
#let coords-size = lay.at("coordinates", default: (:)).at("size_pt", default: 17) * 1pt
#let brand-size = lay.at("brand", default: (:)).at("size_pt", default: 13) * 1pt
#let brand-tracking = lay.at("brand", default: (:)).at("tracking_em", default: 0.24) * 1em
#let notes-size = lay.at("notes", default: (:)).at("size_pt", default: 16) * 1pt
#let legend-lay = lay.at("legend", default: (:))
#let legend-title-size = legend-lay.at("title_pt", default: 18) * 1pt
#let legend-group-size = legend-lay.at("group_pt", default: 11) * 1pt
#let legend-item-size = legend-lay.at("item_pt", default: 9.5) * 1pt
#let legend-icon-width = legend-lay.at("icon_mm", default: 4.4) * 1mm
#let legend-line-width = legend-lay.at("line_mm", default: 9) * 1mm

// 图例分组自动排版：等宽列，列数由可用宽度和实际 cell 宽度决定。
#let legend-auto-grid(cells, avail-w, gap, row-gap, manual: "auto") = context {
  if cells.len() > 0 {
    let widths = cells.map(c => measure(c).width)
    let cell-w = widths.fold(0pt * ts, calc.max)
    let n = if type(manual) == int {
      calc.min(calc.max(1, manual), cells.len())
    } else if avail-w == auto {
      cells.len()
    } else {
      calc.max(1, calc.min(
        cells.len(),
        calc.floor((avail-w + gap) / (cell-w + gap)),
      ))
    }
    let cols = if avail-w == auto { (auto,) * n } else { (1fr,) * n }
    grid(columns: cols, column-gutter: gap, row-gutter: row-gap, ..cells)
  }
}
#let card-lay = lay.at("card", default: (:))
#let card-pos = card-lay.at("position", default: "top-right")
#let card-offset = card-lay.at("offset_mm", default: (-14, 14))
#let card-opacity = card-lay.at("opacity", default: 0.70)
#let card-gap-cfg = card-lay.at("gap", default: (:))
#let card-rule-gap = card-gap-cfg.at("title_rule_pt", default: card-lay.at("rule_gap_pt", default: 11.3)) * 1pt
#let card-rule-coords-gap = card-gap-cfg.at("rule_coords_pt", default: 11.3) * 1pt
#let card-coords-bottom-gap = card-gap-cfg.at("coords_bottom_pt", default: 17.0) * 1pt
#let card-anchor = card-lay.at("anchor", default: none)
#let card-x = card-lay.at("x_mm", default: 14) * 1mm
#let card-y = card-lay.at("y_mm", default: 14) * 1mm
#let legend-pos = legend-lay.at("position", default: "bottom-left")
#let legend-offset = legend-lay.at("offset_mm", default: (14, -28))
#let legend-bg-opacity = legend-lay.at("background_opacity", default: 0.95)
#let legend-border-opacity = legend-lay.at("border_opacity", default: 0.35)
#let legend-anchor = legend-lay.at("anchor", default: none)
#let legend-x = legend-lay.at("x_mm", default: 14) * 1mm
#let legend-y = legend-lay.at("y_mm", default: 28) * 1mm
#let positions = (
  "top-left": top + left,
  "top-right": top + right,
  "bottom-left": bottom + left,
  "bottom-right": bottom + right,
)
#let card-align = positions.at(card-pos, default: top + right)
#let legend-align = positions.at(legend-pos, default: bottom + left)
#let footer-size = lay.at("footer", default: (:)).at("size_pt", default: 11.5) * 1pt
#let attribution-size = lay.at("attribution", default: (:)).at("size_pt", default: 9.5) * 1pt
#let footer-lay = lay.at("footer", default: (:))
#let footer-anchor = footer-lay.at("anchor", default: "bottom-center")
#let footer-x = footer-lay.at("x_mm", default: 0) * 1mm
#let footer-y = footer-lay.at("y_mm", default: 5) * 1mm
#let attribution-lay = lay.at("attribution", default: (:))
#let attribution-anchor = attribution-lay.at("anchor", default: "bottom-right")
#let attribution-x = attribution-lay.at("x_mm", default: 10) * 1mm
#let attribution-y = attribution-lay.at("y_mm", default: 18) * 1mm

#let place-anchored(anchor, x, y, body) = {
  if anchor == "top-left" {
    place(top + left, dx: x, dy: y, [#body])
  } else if anchor == "top-right" {
    place(top + right, dx: -x, dy: y, [#body])
  } else if anchor == "bottom-left" {
    place(bottom + left, dx: x, dy: -y, [#body])
  } else if anchor == "bottom-right" {
    place(bottom + right, dx: -x, dy: -y, [#body])
  } else if anchor == "top-center" {
    place(top + center, dx: x, dy: y, [#body])
  } else {
    place(bottom + center, dx: x, dy: -y, [#body])
  }
}

// 右上标题卡内容（place 目录 card.yaml；旧 IR 回落到 poster_content）
#let pc = cfg.at("card_content", default: cfg.at("poster_content", default: (:)))
#let pc-title = pc.at("title", default: (:))
#let title-text = pc-title.at("text", default: p.title)
#let title-show = pc-title.at("show", default: true)
#let sub-cfg = pc.at("subtitle", default: (:))
#let subtitle-text = sub-cfg.at("text", default: meta.at("trip", default: "") + i18n.poster.trip_suffix)
#let subtitle-show = sub-cfg.at("show", default: true)
#let coord-cfg = pc.at("coordinates", default: (:))
#let coords-text = coord-cfg.at("text", default: meta.center_label)
#let coords-show = coord-cfg.at("show", default: true)
#let brand-cfg = pc.at("brand", default: (:))
#let brand-text = brand-cfg.at("text", default: i18n.poster.brand)
#let brand-show = brand-cfg.at("show", default: true)
#let notes-cfg = pc.at("notes", default: (:))
#let notes-text = notes-cfg.at("text", default: i18n.poster.notes)
#let notes-show = notes-cfg.at("show", default: true)
// 图例独立配置 legend.yaml（旧 IR 回落到 card_content.legend）
#let lg = cfg.at("legend_content", default: pc.at("legend", default: (:)))
#let legend-show = display.at("legend", default: true) and lg.at("show", default: true)
#let legend-title = lg.at("title", default: i18n.poster.legend_title)
#let legend-title-show = lg.at("title_show", default: true)
#let poi-cfg = lg.at("categories", default: pc.at("legend", default: (:)))
#let poi-show = poi-cfg.at("show", default: true)
#let poi-title = poi-cfg.at("title", default: "POI 分类 / Categories")
#let poi-title-show = poi-cfg.at("title_show", default: true)
#let poi-items = poi-cfg.at("items", default: ()).filter(it => it.at("show", default: true))
#let card-legend-show = poi-cfg.at("card_show", default: false)
#let grid-cfg = lg.at("grid", default: (:))
#let grid-show = grid-cfg.at("show", default: true)
#let grid-label = grid-cfg.at("label", default: "网格格线")
// 兼容旧写法：levels 既可能是列表，也可能是 {show, items}
#let level-raw = lg.at("levels", default: ())
#let level-cfg = if type(level-raw) == dictionary { level-raw } else { ("show": true, "items": level-raw) }
#let levels-show = level-cfg.at("show", default: true)
#let level-items = level-cfg.at("items", default: ()).filter(it => it.at("show", default: true))
#let footer-raw = cfg.at("footer_content", default: pc.at("footer", default: (:)))
#let footer-cfg = if type(footer-raw) == array { ("show": true, "lines": footer-raw) } else { footer-raw }
#let footer-show = footer-cfg.at("show", default: true)
#let footer-lines = footer-cfg.at("lines", default: ())
#let transit-cfg = lg.at("transit", default: pc.at("transit_legend", default: (:)))
#let transit-show = transit-cfg.at("show", default: false)
#let transit-title = transit-cfg.at("title", default: "地铁 / Metro")
#let transit-title-show = transit-cfg.at("title_show", default: true)
#let transit-items = transit-cfg.at("items", default: ()).filter(it => it.at("show", default: true))
#let transit-station-label = transit-cfg.at("station_label", default: "地铁站")
#let boundary-cfg = lg.at("boundary", default: (:))
#let boundary-label = boundary-cfg.at("label", default: "公园边界")

#let cw = pm.content.at(0) * 1mm
#let ch = pm.content.at(1) * 1mm

#let mg = pm.margins_mm
#set page(width: pm.width_mm * 1mm, height: pm.height_mm * 1mm,
  margin: (inside: mg.inside * 1mm, outside: mg.outside * 1mm,
           top: mg.top * 1mm, bottom: mg.bottom * 1mm), fill: paper)
#set text(font: body-font, lang: i18n.lang, size: 10pt * ts, fill: ink)

#place(top + left, image("/" + p.image.path, width: cw, height: ch))
#if display.at("boundary", default: false) {
  for ring in p.at("boundary", default: ()) {
    for i in range(1, ring.len()) {
      place(top + left, line(
        start: (ring.at(i - 1).at(0) * cw, ring.at(i - 1).at(1) * ch),
        end: (ring.at(i).at(0) * cw, ring.at(i).at(1) * ch),
        stroke: (paint: green, thickness: 2.2pt * ts, dash: (5pt * ts, 3pt * ts))))
    }
  }
}

// 网格：底图之上、图例之下
#let grid-show = display.at("grid", default: true)
#let grid-style = display.at("grid_style", default: "solid")
#let grid-line-stroke = if grid-style == "dashed" {
  (paint: green.transparentize(58%), thickness: 0.7pt * ts, dash: (4pt * ts, 3pt * ts))
} else if grid-style == "dotted" {
  (paint: green.transparentize(58%), thickness: 0.7pt * ts, dash: (1pt * ts, 2.5pt * ts))
} else {
  0.9pt * ts + green.transparentize(50%)
}
#if grid-show [
#for c in p.cells {
  place(top + left, dx: c.x * cw, dy: c.y * ch,
    rect(width: c.w * cw, height: c.h * ch, stroke: grid-line-stroke))
  if c.w > 0.08 and c.h > 0.08 {
    place(top + left, dx: c.x * cw + 6mm * gs, dy: c.y * ch + 4mm * gs,
      box(fill: paper.transparentize(6%), inset: (x: 3mm * gs, y: 1.5mm * gs), radius: 1.5mm * gs)[
        #text(size: 22pt * ts, weight: "bold", fill: green)[#c.label]])
  }
  let days = p.at("day_labels", default: (:)).at(c.label, default: ())
  if display.at("trip", default: false) and days.len() > 0 {
    place(top + left, dx: (c.x + c.w) * cw - 38mm * gs, dy: c.y * ch + 4mm * gs,
      box(fill: paper.transparentize(4%), inset: (x: 3.5mm * gs, y: 1.5mm * gs), radius: 2mm * gs,
        stroke: 0.8pt * ts + accent.transparentize(50%))[
        #text(size: 15pt * ts, fill: accent, weight: "bold")[#days.map(d => "D" + str(d)).join(" ")]])
  }
}
]

// 路线：Day 1 实线 / Day 2 虚线
#if display.at("trip", default: false) [
#for seg in p.route {
  let pts = seg.at("points")
  let day = seg.at("day", default: 1)
  for i in range(1, pts.len()) {
    let a = (pts.at(i - 1).at(0) * cw, pts.at(i - 1).at(1) * ch)
    let b = (pts.at(i).at(0) * cw, pts.at(i).at(1) * ch)
    place(top + left, line(start: a, end: b, stroke: 5.4pt * ts + paper.transparentize(8%)))
    place(top + left, line(start: a, end: b, stroke: if day == 1 {
      2.4pt * ts + accent
    } else {
      (paint: green, thickness: 2.4pt * ts, dash: (5pt * ts, 3pt * ts))
    }))
  }
}
]

// POI：只画点 + 编号，名字交给索引
#let halo-id(body, size, colour) = box(baseline: 0.3em)[
  #for (dx, dy) in ((-1.2pt * ts, -1pt * ts), (0pt * ts, -1.3pt * ts), (1.2pt * ts, -1pt * ts),
                     (-1.4pt * ts, 0pt * ts), (1.4pt * ts, 0pt * ts),
                     (-1.2pt * ts, 1pt * ts), (0pt * ts, 1.3pt * ts), (1.2pt * ts, 1pt * ts)) {
    place(dx: dx, dy: dy, text(size: size, weight: "bold", fill: paper)[#body])
  }
  #text(size: size, weight: "bold", fill: colour)[#body]
]

#if display.at("pois", default: true) [
#for q in p.pois {
  let lvl = q.at("level", default: 1)
  let show-icon = q.at("show_icon", default: true)
  let show-label = q.at("show_label", default: true)
  let kcfg = cfg.at("poi_layers", default: (:)).at(q.at("kind", default: ""), default: (:))
  let badge = kcfg.at("map_icon", default: false) and kcfg.at("icon", default: "") != ""
  let dot = if show-icon {
    if badge {
      let bs = if lvl == 1 { 28pt * ts } else { 22pt * ts }
      box(height: bs, baseline: bs / 2)[#image("/assets/amap-icons/" + kcfg.icon, width: bs, height: bs)]
    } else {
      circle(radius: if lvl == 1 { 7pt * ts } else { 5pt * ts },
        fill: if lvl == 1 { green } else { paper },
        stroke: if lvl == 1 { 1.8pt * ts + paper } else { 1.8pt * ts + green })
    }
  } else { none }
  let ldx = q.at("label_dx", default: 0) * 1pt * ts
  let ldy = q.at("label_dy", default: 0) * 1pt * ts
  let label = if show-label {
    halo-id(q.at("label", default: q.id), if lvl == 1 { 15pt * ts } else { 12pt * ts }, if lvl == 1 { green } else { ink })
  } else { none }
  if show-icon and show-label {
    if q.at("anchor", default: "left") == "right" {
      place(top + right, dx: -(1 - q.x) * cw - 5pt * ts + ldx, dy: q.y * ch + ldy,
        box(baseline: 0.3em)[#label #h(4pt * ts) #dot])
    } else {
      place(top + left, dx: q.x * cw + ldx, dy: q.y * ch + ldy,
        box(baseline: 0.3em)[#dot #h(4pt * ts) #label])
    }
  } else if show-icon {
    place(top + left, dx: q.x * cw + ldx, dy: q.y * ch + ldy,
      box(baseline: 0.3em)[#dot])
  } else if show-label {
    if q.at("anchor", default: "left") == "right" {
      place(top + right, dx: -(1 - q.x) * cw - 5pt * ts + ldx, dy: q.y * ch + ldy,
        box(baseline: 0.3em)[#label])
    } else {
      place(top + left, dx: q.x * cw + ldx, dy: q.y * ch + ldy,
        box(baseline: 0.3em)[#label])
    }
  }
}
]

// 标题卡 / 页脚
#let poster_cfg = cfg.at("poster", default: (:))
#let title_mode = poster_cfg.at("title_mode", default: "compact")
#let title_opacity = poster_cfg.at("title_opacity", default: 0.70)
#let compact = title_mode == "compact"
#let full = title_mode == "full"
#let pl = cfg.at("poi_layers", default: (:))
#let card-fill = paper.transparentize((1 - card-opacity) * 100%)
#let card-width = card-lay.at("width_mm", default: if full { 470 } else { 340 }) * 1mm
#let card-height-raw = card-lay.at("height_mm", default: "auto")
#let card-height-auto = type(card-height-raw) == str
#let card-height = if card-height-auto { auto } else { card-height-raw * 1mm }
#let card-valign = card-lay.at("valign", default: "top")
#let card-fit = card-lay.at("fit", default: "reflow")
#let card-v-align = if card-valign == "center" { horizon } else if card-valign == "bottom" { bottom } else { top }
#let card-line-spacing = card-lay.at("line_spacing", default: 1.0)
#let card-v(x) = v(x * card-line-spacing)
#let pad-cfg = card-lay.at("padding_mm", default: (:))
#let pad-top = pad-cfg.at("top", default: if full { 15 } else { 10 }) * 1mm
#let pad-right = pad-cfg.at("right", default: if full { 15 } else { 10 }) * 1mm
#let pad-bottom = pad-cfg.at("bottom", default: if full { 15 } else { 10 }) * 1mm
#let pad-left = pad-cfg.at("left", default: if full { 15 } else { 10 }) * 1mm
#let rule-width = if full { 180mm * gs } else { 140mm * gs }

#if display.at("card", default: display.at("poster", default: true)) and title_mode != "none" {
  let card-body = block(
    width: card-width, height: card-height, fill: card-fill, clip: card-fit == "clip",
    inset: (top: pad-top, right: pad-right, bottom: pad-bottom, left: pad-left),
    radius: 3mm * gs,
    stroke: 0.4pt * ts + ink.transparentize(45%),
  )[
    // 卡片内部只用显式 v() 控制间距，避免段落行距叠加
    #set par(spacing: 0pt * ts)
    #let card-content = [
    #if full [
      #if brand-show [
        #text(size: brand-size, tracking: brand-tracking, fill: green)[#brand-text]
        #card-v(5mm * gs)
      ]
      #if title-show [
        #text(font: title-font, size: title-size, weight: title-weight, tracking: title-tracking, fill: ink)[#title-text]
        #card-v(card-rule-gap)
      ]
      #line(length: rule-width, stroke: 3.2pt * ts + accent)
      #card-v(card-rule-coords-gap)
      #if subtitle-show [
        #text(size: subtitle-size, fill: muted)[#subtitle-text]
        #card-v(2.5mm * gs)
      ]
      #if coords-show [
        #text(size: coords-size, fill: muted)[#coords-text]
        #card-v(8mm * gs)
      ]
      #if notes-show [
        #text(size: notes-size)[#notes-text]
        #card-v(7mm * gs)
      ]
    ] else [
      #if title-show [
        #text(font: title-font, size: title-size, weight: title-weight, tracking: title-tracking, fill: ink)[#title-text]
        #card-v(card-rule-gap)
      ]
      #line(length: rule-width, stroke: 3.2pt * ts + accent)
      #card-v(card-rule-coords-gap)
      #if coords-show [
        #text(size: coords-size, fill: muted)[#coords-text]
        #card-v(card-coords-bottom-gap)
      ]
    ]
    #if legend-show and poi-show and card-legend-show and poi-items.len() > 0 [
      #line(length: 100%, stroke: 0.3pt * ts + ink.transparentize(75%))
      #card-v(4mm * gs)
      #text(font: label-font, size: legend-group-size, fill: green, weight: "bold")[#poi-title]
      #card-v(2.5mm * gs)
      #grid(columns: (auto, auto, auto), row-gutter: 2.5mm * gs * card-line-spacing, column-gutter: if full { 12mm * gs } else { 8mm * gs },
        ..poi-items.map(it => box[
          #image("/" + it.icon, width: if full { 5.2mm * gs } else { 4.5mm * gs }) #h(1.4mm * gs) #text(size: if full { 11pt * ts } else { 10pt * ts })[#it.label]
        ]).flatten()
      )
    ] else if legend-show and poi-show and card-legend-show [
      #line(length: 100%, stroke: 0.3pt * ts + ink.transparentize(75%))
      #card-v(4mm * gs)
      #text(font: label-font, size: legend-group-size, fill: green, weight: "bold")[#poi-title]
      #card-v(2.5mm * gs)
      #grid(columns: (auto, auto, auto), row-gutter: 2.5mm * gs * card-line-spacing, column-gutter: if full { 12mm * gs } else { 8mm * gs },
        ..pl.values().map(l => box[
          #image("/assets/amap-icons/" + l.icon, width: if full { 5.2mm * gs } else { 4.5mm * gs }) #h(1.4mm * gs) #text(size: if full { 11pt * ts } else { 10pt * ts })[#l.name]
        ]).flatten()
      )
    ]
    ]
    #if card-height-auto {
      card-content
    } else if card-fit == "shrink" {
      context {
        let avail-w = card-width - pad-left - pad-right
        let avail-h = card-height - pad-top - pad-bottom
        let natural = measure(block(width: avail-w)[#card-content])
        let factor = if natural.height > avail-h and natural.height > 0pt * ts {
          calc.max(0.5, avail-h / natural.height)
        } else {
          1.0
        }
        align(left + card-v-align, scale(factor * 100%, reflow: true, origin: top + left)[#card-content])
      }
    } else {
      align(left + card-v-align, card-content)
    }

  ]
  if card-anchor != none {
    context {
      let sz = measure(card-body)
      let has-right = card-anchor == "top-right" or card-anchor == "bottom-right"
      let has-bottom = card-anchor == "bottom-left" or card-anchor == "bottom-right"
      let cx = if has-right { cw - card-x - sz.width } else { card-x }
      let cy = if has-bottom { ch - card-y - sz.height } else { card-y }
      place(top + left, dx: cx, dy: cy, card-body)
    }
  } else {
    place(card-align, dx: card-offset.at(0) * 1mm, dy: card-offset.at(1) * 1mm, card-body)
  }
}

// 左下：动态图例
#let show-pois = display.at("pois", default: true)
#let show-amap = display.at("amap_pois", default: true)
#let show-transit = display.at("transit", default: true)
#let show-trip = display.at("trip", default: false)
#let show-boundary = display.at("boundary", default: false)
#let boundary-legend-show = lg.at("boundary", default: (:)).at("show", default: true)
#let legend-has-content = (
  legend-title-show
  or grid-show
  or (levels-show and level-items.len() > 0)
  or (poi-show and poi-items.len() > 0)
  or (transit-show and transit-items.len() > 0)
  or show-trip
  or boundary-legend-show
)

#if legend-show and legend-has-content [
#let legend-width-raw = legend-lay.at("width_mm", default: "auto")
#let legend-width = if type(legend-width-raw) == str { auto } else { legend-width-raw * 1mm }
#let legend-height-raw = legend-lay.at("height_mm", default: "auto")
#let legend-height = if type(legend-height-raw) == str { auto } else { legend-height-raw * 1mm }
#let legend-width-auto = type(legend-width-raw) == str
#let legend-height-auto = type(legend-height-raw) == str
#let legend-fit = legend-lay.at("fit", default: "reflow")
#let legend-inset = 8mm * gs
#let legend-columns = legend-lay.at("columns", default: (:))
#let legend-cat-cols = legend-columns.at("categories", default: "auto")
#let legend-transit-cols = legend-columns.at("transit", default: "auto")
#let legend-line-spacing = legend-lay.at("line_spacing", default: 1.0)
#let legend-title-gap = legend-lay.at("title_gap_mm", default: 2.5) * 1mm * gs
#let legend-group-gap = legend-lay.at("group_gap_mm", default: 3.0) * 1mm * gs
#let legend-v(x) = v(x * legend-line-spacing)
#let legend-content = [
  #if legend-title-show [
    #text(font: label-font, size: legend-title-size, weight: "bold", fill: green)[#legend-title]
    #legend-v(legend-title-gap)
  ]
  #if grid-show or (levels-show and level-items.len() > 0) [
    #let grid-cell = if grid-show {
      (rect(width: 28pt * ts, height: 15pt * ts, stroke: 2pt * ts + green), [#grid-label])
    } else { () }
    #let level-cell(it) = if it.at("style", default: "filled") == "filled" {
      (circle(radius: 6.5pt * ts, fill: green), [#it.at("label", default: "")])
    } else {
      (circle(radius: 4.5pt * ts, fill: paper, stroke: 1.5pt * ts + green), [#it.at("label", default: "")])
    }
    #grid(columns: (auto, auto, auto), row-gutter: 3mm * gs * legend-line-spacing, column-gutter: 9mm * 1.0,
      ..grid-cell,
      ..level-items.map(level-cell).flatten()
    )
  ]
  #if poi-show and poi-items.len() > 0 [
    #legend-v(legend-group-gap)
    #if poi-title-show [
      #text(font: label-font, size: legend-group-size, weight: "bold", fill: green)[#poi-title]
      #legend-v(1.2mm * gs)
    ]
    #let cat-cells = poi-items.map(it => box[
      #image("/" + it.icon, width: legend-icon-width) #h(1mm * gs) #text(font: label-font, size: legend-item-size)[#it.label]
    ])
    #legend-auto-grid(
      cat-cells,
      if legend-width-auto { auto } else { legend-width - legend-inset * 2 },
      8mm * gs, 2.5mm * gs * legend-line-spacing,
      manual: legend-cat-cols,
    )
  ]
  #if transit-show and transit-items.len() > 0 [
    #legend-v(legend-group-gap)
    #if transit-title-show [
      #text(font: label-font, size: legend-group-size, weight: "bold", fill: green)[#transit-title]
      #legend-v(1.2mm * gs)
    ]
    #let transit-cells = transit-items.map(it => box[
      #image("/" + it.icon, width: legend-line-width) #h(1mm * gs) #text(font: label-font, size: legend-item-size)[#it.label]
    ])
    #legend-auto-grid(
      transit-cells,
      if legend-width-auto { auto } else { legend-width - legend-inset * 2 },
      7mm * gs, 2mm * gs * legend-line-spacing,
      manual: legend-transit-cols,
    )
  ]
  #if show-trip [
    #legend-v(legend-group-gap)
    #text(font: label-font, size: legend-group-size, weight: "bold", fill: green)[路线]
    #legend-v(1.2mm * gs)
    #grid(columns: (auto, auto, auto), row-gutter: 2mm * gs * legend-line-spacing, column-gutter: 8mm * gs,
      box(fill: paper, inset: (x: 2mm * gs, y: 0.8mm * gs), radius: 2mm * gs, stroke: 0.5pt * ts + accent.transparentize(50%))[
        #text(size: 12pt * ts, fill: accent, weight: "bold")[D1 D2]], [所属天],
      line(length: 28pt * ts, stroke: 2.2pt * ts + accent), [Day 1],
      line(length: 28pt * ts, stroke: (paint: green, thickness: 2.2pt * ts, dash: (5pt * ts, 3pt * ts))), [Day 2],
    )
  ]
  #if boundary-legend-show [
    #legend-v(legend-group-gap)
    #grid(columns: (auto, auto), column-gutter: 8mm * gs,
      rect(width: 28pt * ts, height: 15pt * ts, stroke: (paint: green, thickness: 1.2pt * ts, dash: (4pt * ts, 2pt * ts))), [#boundary-label],
    )
  ]
]
#let legend-body = block(
  width: legend-width, height: legend-height, clip: legend-fit == "clip", fill: paper.transparentize((1 - legend-bg-opacity) * 100%), inset: 8mm * gs, radius: 3mm * gs,
  stroke: 0.6pt * ts + ink.transparentize((1 - legend-border-opacity) * 100%),
)[
  #if legend-height-auto {
    legend-content
  } else if legend-fit == "shrink" {
    context {
      let avail-w = if legend-width-auto { measure(legend-content).width } else { legend-width - legend-inset * 2 }
      let avail-h = legend-height - legend-inset * 2
      let natural = measure(block(width: avail-w)[#legend-content])
      let factor = if natural.height > avail-h and natural.height > 0pt * ts {
        calc.max(0.5, avail-h / natural.height)
      } else { 1.0 }
      scale(factor * 100%, reflow: true, origin: top + left)[#legend-content]
    }
  } else {
    legend-content
  }
]

#if legend-anchor != none [
  #context {
    let sz = measure(legend-body)
    let has-right = legend-anchor == "top-right" or legend-anchor == "bottom-right"
    let has-bottom = legend-anchor == "bottom-left" or legend-anchor == "bottom-right"
    let lx = if has-right { cw - legend-x - sz.width } else { legend-x }
    let ly = if has-bottom { ch - legend-y - sz.height } else { legend-y }
    place(top + left, dx: lx, dy: ly, legend-body)
  }
] else [
  #place(legend-align, dx: legend-offset.at(0) * 1mm, dy: legend-offset.at(1) * 1mm, legend-body)
]
]

// 底部说明（独立页脚，不进标题卡）
#if compact and footer-show {
  let lines = if footer-lines.len() > 0 { footer-lines } else {
    ("3×3 网格：列 A–C，行 1–3；D1/D2 为所属天。", "先在图上定顺序，再翻 A4 册子的概览与详图。")
  }
  place-anchored(footer-anchor, footer-x, footer-y, block(width: 640mm * gs, align(center)[
    #text(size: 11.5pt * ts, fill: muted)[
      #for (i, line) in lines.enumerate() {
        if i > 0 { linebreak() }
        text(line)
      }
    ]
  ]))
}

// 出处
#place-anchored(attribution-anchor, attribution-x, attribution-y,
  text(size: attribution-size, fill: muted)[#meta.at("attribution", default: "")　·　#meta.generated_at.slice(0, 10)])
