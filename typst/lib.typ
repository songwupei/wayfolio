// 途册 Wayfolio · A4 册子版式库
// 只读 IR；配色、字体、渐变参数来自 meta.style（缺省时回落到纸墨主题）。
// 文案一律取自 meta.i18n，本文件只管版式。

#let ir = json("/" + sys.inputs.ir_path)
#let meta = ir.meta
#let i18n = meta.at("i18n", default: (:))
#let cfg = meta.at("config", default: (:))
#let display = cfg.at("display", default: (:))
#let cfg-paper = cfg.at("paper", default: none)
#let content-pair = if cfg-paper == none { (174.0, 261.0) } else { cfg-paper.content }
#let content-w = content-pair.at(0) * 1mm
#let content-h = content-pair.at(1) * 1mm

#let pages = ir.pages
#let page-at(n) = pages.at(n - 1)
#let global-page = pages.find(p => p.type == "global_overview")
#let global-image = global-page.image.path

#let st = meta.at("style", default: (:))
#let cfg-style = cfg.at("style", default: (:))
#let pal = cfg-style.at("palette", default: (:))
#let fonts = cfg-style.at("fonts", default: (:))
#let paper = rgb(pal.at("paper", default: st.at("paper", default: "#F7F3EA")))
#let ink = rgb(pal.at("ink", default: st.at("ink", default: "#1E2A22")))
#let green = rgb(pal.at("green", default: st.at("green", default: "#3C6E52")))
#let accent = rgb(pal.at("accent", default: st.at("accent", default: "#B65C3A")))
#let muted = rgb(pal.at("muted", default: st.at("muted", default: "#6E7A6B")))
#let serif = fonts.at("text", default: (:)).at("family", default: (st.at("serif", default: "Noto Serif CJK SC"),))
#let sans = fonts.at("label", default: (:)).at("family", default: (st.at("sans", default: "Noto Sans CJK SC"),))
#let display-font = fonts.at("display", default: (:)).at("family", default: serif)
#let layer-defs = cfg.at("layers", default: (:)).at("layers", default: (:))
#let enabled(id) = layer-defs.at(id, default: (:)).at("enabled", default: true)
#let fade-top-mm = st.at("fade_top_mm", default: 26)
#let fade-bottom-mm = st.at("fade_bottom_mm", default: 34)
#let cover-top-mm = st.at("cover_top_mm", default: 46)
#let cover-bottom-mm = st.at("cover_bottom_mm", default: 96)

#let rule = 0.45pt + ink.transparentize(62%)
#let brand = i18n.brand
#let fade-top(h) = place(top + left, rect(
  width: content-w, height: h,
  fill: gradient.linear(paper.transparentize(99.5%), paper, angle: 90deg)))
#let fade-bottom(h) = place(bottom + left, rect(
  width: content-w, height: h,
  fill: gradient.linear(paper, paper.transparentize(99.5%), angle: 90deg)))

#let display-no(p) = p.display_no
#let page-label(n) = i18n.nav.page_prefix + str(n) + i18n.nav.page_suffix
#let subtitle(p) = {
  let base = if p.type == "detail" and p.same_area_days.len() > 0 {
    let days = p.same_area_days.map(str).join(i18n.nav.same_area_join)
    i18n.nav.same_area_prefix + days + i18n.nav.same_area_suffix
  } else if p.type == "day_overview" {
    p.at("subtitle", default: "")
  } else if p.type == "global_overview" {
    meta.at("trip", default: "")
  } else { "" }
  if meta.at("basemap", default: "") == "amap-static" { i18n.nav.reference + base } else { base }
}

#let header-for(p) = {
  if p.type in ("cover", "blank") { none } else {
    grid(
      columns: (1fr, auto),
      align: (left, right),
      text(font: sans, size: 10pt, weight: "bold", fill: ink)[#p.title],
      text(size: 7.2pt, fill: green, tracking: 0.02em)[#subtitle(p)],
    )
    v(-3.2pt)
    line(length: 100%, stroke: rule)
  }
}

#let nav-text(p) = {
  let n = p.nav
  let parts = ()
  if p.type == "detail" {
    let prev = n.prev_cell
    let next = n.next_cell
    if prev != none { parts.push(i18n.nav.prev + prev.at("cell") + " · " + page-label(prev.at("page"))) }
    parts.push(i18n.nav.global + " " + page-label(n.global_page))
    parts.push(i18n.nav.overview_link + " " + page-label(n.day_overview_page))
    if next != none { parts.push(next.at("cell") + " · " + page-label(next.at("page")) + i18n.nav.next) }
  } else if p.type == "day_overview" {
    let prev = n.prev_day
    let next = n.next_day
    if prev != none {
      parts.push(i18n.nav.prev + i18n.nav.day_prefix + str(prev.at("day")) + " · " + page-label(prev.at("page")))
    }
    parts.push(i18n.nav.global + " " + page-label(n.global_page))
    let bits = ()
    for (label, page) in n.cell_pages { bits.push(label + " " + str(page)) }
    if bits.len() > 0 { parts.push(i18n.nav.day_pages + " " + bits.join(" · ")) }
    if next != none {
      parts.push(
        i18n.nav.day_prefix + str(next.at("day")) + " " + i18n.nav.overview_word
          + " " + page-label(next.at("page")) + i18n.nav.next
      )
    }
  } else if p.type == "global_overview" {
    let next = n.next_day
    if next != none {
      parts.push(
        i18n.nav.day_prefix + str(next.at("day")) + " " + i18n.nav.overview_word
          + " " + page-label(next.at("page")) + i18n.nav.next
      )
    }
  } else if p.type == "manual" {
    parts.push(i18n.nav.global + " " + page-label(n.global_page))
    parts.push(i18n.nav.index + " " + page-label(n.index_page))
  } else if p.type == "index" {
    parts.push(i18n.nav.global + " " + page-label(n.global_page))
  } else { parts.push("") }
  parts.join(i18n.nav.sep)
}

#let footer-for(p, physical) = {
  if p.type in ("cover", "blank") { none } else {
    line(length: 100%, stroke: rule)
    v(2pt)
    let num = text(size: 7pt, fill: ink)[#page-label(display-no(p)) / #meta.body_page_count]
    if calc.odd(physical) {
      grid(columns: (1fr, auto), align: (left, right), text(size: 6.8pt)[#nav-text(p)], num)
    } else {
      grid(columns: (auto, 1fr), align: (left, right), num, text(size: 6.8pt)[#nav-text(p)])
    }
    grid(columns: (1fr, auto), align: (left, right),
      text(size: 6.8pt, fill: green, tracking: 0.04em)[#brand · #meta.park],
      text(size: 6.2pt, fill: muted)[#meta.at("attribution", default: "")])
  }
}

#let grid-style = display.at("grid_style", default: "solid")
#let grid-stroke(state) = {
  if grid-style == "dashed" {
    (paint: green.transparentize(55%), thickness: 0.35pt, dash: (3pt, 2pt))
  } else if grid-style == "dotted" {
    (paint: green.transparentize(55%), thickness: 0.35pt, dash: (1pt, 2pt))
  } else if state == "partial" {
    (paint: green.transparentize(55%), thickness: 0.35pt, dash: "dashed")
  } else {
    (paint: green.transparentize(45%), thickness: 0.35pt)
  }
}

#let halo(body) = box(
  fill: paper.transparentize(12%), inset: (x: 1.4pt, y: 0.4pt), radius: 1pt, body)

#let minimap(p) = context {
  let n = here().page()
  let outer = if calc.odd(n) { right } else { left }
  let mm-w = 38mm
  let mm-h = 57mm
  place(bottom + outer, dy: -3mm, block(
    width: mm-w + 2mm, height: mm-h + 2mm,
    fill: paper, stroke: 0.7pt + ink, inset: 1mm, radius: 1pt,
  )[
    #block(width: mm-w, height: mm-h, clip: true, {
      image("/" + global-image, width: mm-w, height: mm-h)
      for c in global-page.cells {
        place(top + left, dx: c.x * mm-w, dy: c.y * mm-h,
          rect(width: c.w * mm-w, height: c.h * mm-h, stroke: 0.25pt + green.transparentize(55%)))
      }
      let frame = p.minimap.frame
      place(top + left, dx: frame.x * mm-w, dy: frame.y * mm-h,
        rect(width: frame.w * mm-w, height: frame.h * mm-h, stroke: 0.45pt + ink))
      let cell = p.minimap.cell_frame
      place(top + left, dx: cell.x * mm-w, dy: cell.y * mm-h,
        rect(width: cell.w * mm-w, height: cell.h * mm-h, stroke: 1.2pt + accent))
    })
  ])
}

#let draw-grid(p) = {
  if not display.at("grid", default: true) { return }
  for c in p.cells {
    place(top + left, dx: c.x * content-w, dy: c.y * content-h,
      rect(width: c.w * content-w, height: c.h * content-h,
        stroke: grid-stroke(c.state),
        fill: if c.current { green.transparentize(92%) } else { none }))
  }
}

#let draw-boundary(p) = {
  for ring in p.at("boundary", default: ()) {
    for i in range(1, ring.len()) {
      place(top + left, line(
        start: (ring.at(i - 1).at(0) * content-w, ring.at(i - 1).at(1) * content-h),
        end: (ring.at(i).at(0) * content-w, ring.at(i).at(1) * content-h),
        stroke: (paint: green, thickness: 1.1pt, dash: (3pt, 2pt))))
    }
  }
}

#let draw-cell-labels(p) = {
  for c in p.cells {
    if c.w > 0.08 and c.h > 0.08 {
      place(top + left, dx: c.x * content-w + 2.5pt, dy: c.y * content-h + 2pt,
        halo(text(size: 6.4pt, weight: "bold", fill: green)[#c.label]))
    }
  }
}

#let draw-route(p) = {
  for seg in p.route {
    let pts = seg.at("points")
    for i in range(1, pts.len()) {
      place(top + left, line(
        start: (pts.at(i - 1).at(0) * content-w, pts.at(i - 1).at(1) * content-h),
        end: (pts.at(i).at(0) * content-w, pts.at(i).at(1) * content-h),
        stroke: 1.5pt + accent.transparentize(10%)))
    }
  }
}

#let halo-id(body, size, colour) = box(baseline: 0.3em)[
  #for (dx, dy) in ((-0.45pt, -0.35pt), (0pt, -0.5pt), (0.45pt, -0.35pt),
                     (-0.55pt, 0pt), (0.55pt, 0pt),
                     (-0.45pt, 0.35pt), (0pt, 0.5pt), (0.45pt, 0.35pt)) {
    place(dx: dx, dy: dy, text(size: size, weight: "bold", fill: paper)[#body])
  }
  #text(size: size, weight: "bold", fill: colour)[#body]
]

#let draw-pois(p, kind) = {
  for q in p.pois {
    if kind == none or q.at("kind", default: "") == kind {
      let lvl = q.at("level", default: 1)
      let show-icon = q.at("show_icon", default: true)
      let show-label = q.at("show_label", default: true)
      let dot = if show-icon {
        let kcfg = cfg.at("poi_layers", default: (:)).at(q.at("kind", default: ""), default: (:))
        let badge = kcfg.at("map_icon", default: false) and kcfg.at("icon", default: "") != ""
        if badge {
          let bs = if lvl == 1 { 8pt } else { 6.4pt }
          box(height: bs, baseline: bs / 2)[#image("/assets/amap-icons/" + kcfg.icon, width: bs, height: bs)]
        } else {
          circle(radius: if lvl == 1 { 2.2pt } else { 1.5pt },
            fill: if lvl == 1 { green } else { paper },
            stroke: if lvl == 1 { 0.9pt + paper } else { 0.8pt + green })
        }
      } else { none }
      let ldx = q.at("label_dx", default: 0) * 1pt
      let ldy = q.at("label_dy", default: 0) * 1pt
      let label = if show-label {
        halo-id(q.at("label", default: q.id), if lvl == 1 { 6.2pt } else { 5.4pt }, if lvl == 1 { green } else { ink })
      } else { none }
      if show-icon and show-label {
        if q.at("anchor", default: "left") == "right" {
          place(top + right, dx: -(1 - q.x) * content-w - 3pt + ldx, dy: q.y * content-h + ldy,
            box(baseline: 0.32em)[#label #h(1.4mm) #dot])
        } else {
          place(top + left, dx: q.x * content-w + ldx, dy: q.y * content-h + ldy,
            box(baseline: 0.32em)[#dot #h(1.4mm) #label])
        }
      } else if show-icon {
        place(top + left, dx: q.x * content-w + ldx, dy: q.y * content-h + ldy,
          box(baseline: 0.32em)[#dot])
      } else if show-label {
        if q.at("anchor", default: "left") == "right" {
          place(top + right, dx: -(1 - q.x) * content-w - 3pt + ldx, dy: q.y * content-h + ldy,
            box(baseline: 0.32em)[#label])
        } else {
          place(top + left, dx: q.x * content-w + ldx, dy: q.y * content-h + ldy,
            box(baseline: 0.32em)[#label])
        }
      }
    }
  }
}

#let map-page(p) = {
  place(top + left, image("/" + p.image.path, width: content-w, height: content-h))
  if display.at("boundary", default: false) { draw-boundary(p) }

  let order = cfg.at("layers", default: (:)).at("order", default: ("grid", "route", "fade", "poi", "minimap"))
  for id in order {
    if enabled(id) {
      let layer = layer-defs.at(id, default: (:))
      let t = layer.at("type", default: "")
      if t == "cell_rect" { draw-grid(p) }
      else if t == "polyline" { if display.at("trip", default: false) { draw-route(p) } }
      else if t == "fade" {
        fade-top(fade-top-mm * 1mm)
        fade-bottom(fade-bottom-mm * 1mm)
      }
      else if t == "minimap" {
        if p.type == "detail" { minimap(p) }
      }
      else if t == "point" {
        if display.at("pois", default: true) {
          let src = layer.at("source", default: (:))
          let kind = if src.at("kind", default: "") == "ir" { none } else { src.at("layer", default: "") }
          draw-pois(p, kind)
        }
      }
    }
  }

  // 格号与天标签始终压在最上层，不参与图层顺序
  draw-cell-labels(p)
  if p.type == "global_overview" and display.at("trip", default: false) {
    let labels = p.at("day_labels", default: (:))
    for c in p.cells {
      let days = labels.at(c.label, default: ())
      if days.len() > 0 {
        place(top + left, dx: (c.x + c.w) * content-w - 9mm, dy: c.y * content-h + 1.8mm,
          box(fill: paper.transparentize(6%), inset: (x: 2pt, y: 0.6pt), radius: 2pt,
            stroke: 0.35pt + accent.transparentize(55%),
            text(size: 5.8pt, fill: accent, weight: "bold")[#days.map(d => "D" + str(d)).join(" ")]))
      }
    }
  }
}

#let intro-box() = {
  place(top + left, dx: 6mm, dy: 6mm, block(
    width: 106mm, fill: paper.transparentize(6%), inset: 4.2mm, radius: 2pt,
    stroke: 0.35pt + ink.transparentize(72%),
  )[
    #text(size: 6.6pt, fill: green, weight: "bold", tracking: 0.06em)[#i18n.intro.title]
    #v(2.5pt)
    #for (i, item) in i18n.intro.bullets.enumerate() {
      grid(columns: (9pt, 1fr), column-gutter: 1.5pt,
        text(size: 7pt, fill: green, weight: "bold")[#(i + 1)],
        text(size: 8.2pt)[#item])
      v(1.4pt)
    }
  ])
}

#let legend() = {
  place(bottom + left, dy: -4mm, dx: 2mm, block(
    fill: paper.transparentize(6%), inset: 3mm, radius: 2pt,
    stroke: 0.35pt + ink.transparentize(72%),
  )[
    #set text(size: 6.4pt)
    #grid(columns: (auto, auto, auto, auto), row-gutter: 3pt, column-gutter: 7pt,
      rect(width: 10pt, height: 6pt, stroke: 0.75pt + green), [#i18n.legend.full],
      rect(width: 10pt, height: 6pt, stroke: (paint: green, thickness: 0.65pt, dash: "dashed")), [#i18n.legend.partial],
      circle(radius: 2pt, fill: green), [#i18n.legend.l1],
      circle(radius: 1.5pt, fill: paper, stroke: 0.8pt + green), [#i18n.legend.l2],
    )
  ])
}

#let cover-page(p) = {
  place(top + left, image("/" + p.image.path, width: content-w, height: content-h))
  // 上下压纸色：实心纸带保证文字干净，渐变负责过渡
  place(top + left, rect(width: content-w, height: 22mm, fill: paper))
  place(top + left, dy: 22mm, rect(width: content-w, height: 22mm,
    fill: gradient.linear(paper, paper.transparentize(99.5%), angle: 90deg)))
  place(bottom + left, rect(width: content-w, height: 66mm, fill: paper))
  place(bottom + left, dy: -66mm, rect(width: content-w, height: 34mm,
    fill: gradient.linear(paper.transparentize(99.5%), paper, angle: 90deg)))

  place(top + left, dx: 11mm, dy: 10mm, block[
    #text(size: 7pt, tracking: 0.26em, fill: green)[#i18n.cover.brand]
    #v(1.5mm)
    #text(size: 6pt, fill: muted, tracking: 0.12em)[#i18n.cover.tagline]
  ])

  place(bottom + left, dx: 12mm, dy: -15mm, block(width: 132mm)[
    #text(font: display-font, size: 38pt, fill: ink)[#p.title]
    #v(4mm)
    #line(length: 44mm, stroke: 1.1pt + accent)
    #v(3.5mm)
    #text(size: 9.5pt, fill: muted)[#i18n.cover.kicker]
    #v(1.6mm)
    #text(size: 7.2pt, fill: muted)[#meta.center_label · #i18n.cover.body_pages]
    #v(5mm)
    #text(size: 6.2pt, fill: muted)[#meta.at("attribution", default: "") · #meta.generated_at.slice(0, 10)]
  ])
}

#let index-page(p) = {
  set text(size: 8.2pt)
  text(size: 7.6pt, fill: muted)[#i18n.index.intro]
  v(4mm)
  let m = p.matrix
  table(
    columns: (auto,) + (1fr,) * m.columns.len(),
    inset: (x: 5pt, y: 4.5pt),
    stroke: 0.3pt + ink.transparentize(82%),
    fill: (_, y) => if y == 0 { green.transparentize(91%) } else { none },
    [#i18n.index.grid_head], ..m.columns.map(c => text(weight: "bold", fill: green)[#c]),
    ..m.rows.map(row => (
      [#text(weight: "bold", fill: ink)[#row.cell]],
      ..m.columns.enumerate().map(((i, _)) => {
        let v = row.pages.at(str(i + 1), default: none)
        if v == none { text(fill: ink.transparentize(55%))[—] } else { [#v] }
      })
    )).flatten(),
  )
  v(4mm)
  text(font: sans, size: 10pt, weight: "bold", fill: ink)[#i18n.index.poi_title]
  v(2mm)
  let kind-zh = (
    entrance: "出入口", sight: "景点", service: "游客中心", dock: "游船码头",
    playground: "游乐场", bridge: "桥", food: "餐饮", toilet: "公共厕所",
    shop: "商店", metro: "地铁站",
  )
  let kind-en = (
    entrance: "Entrances", sight: "Sights", service: "Visitor Centers", dock: "Boat Docks",
    playground: "Playgrounds", bridge: "Bridges", food: "Food", toilet: "Restrooms",
    shop: "Shops", metro: "Metro Stations",
  )
  let kind-label(kind) = if i18n.at("lang", default: "zh") == "zh" { kind-zh.at(kind, default: kind) } else { kind-en.at(kind, default: kind) }
  for (kind, items) in p.poi_groups {
    text(size: 6.8pt, fill: green, weight: "bold", tracking: 0.04em)[#kind-label(kind)]
    v(0.9mm)
    for item in items {
      let refs = item.entries.map(e => i18n.nav.day_prefix + str(e.day) + " · " + e.cell + " · " + i18n.index.ref_page_prefix + str(e.page)).join(i18n.index.ref_join)
      grid(columns: (auto, auto, 1fr), column-gutter: 6pt,
        text(size: 7.6pt, weight: "bold")[#item.id], text(size: 7.6pt)[#item.name],
        text(size: 6.8pt, fill: muted)[#refs])
      v(0.15mm)
    }
    v(1.8mm)
  }
}

#let manual-page(p) = {
  set text(size: 8.2pt)
  text(size: 7.6pt, fill: muted)[#i18n.manual.intro]
  v(5mm)
  text(font: sans, size: 9.5pt, weight: "bold")[#i18n.manual.legend_title]
  v(2mm)
  let li = i18n.manual.legend_items
  grid(columns: (auto, auto, auto, auto), row-gutter: 5pt, column-gutter: 9pt,
    rect(width: 12pt, height: 7pt, stroke: 0.75pt + green),
    [#(li.at(0).label + i18n.manual.legend_sep + li.at(0).desc)],
    rect(width: 12pt, height: 7pt, stroke: (paint: green, thickness: 0.65pt, dash: "dashed")),
    [#(li.at(1).label + i18n.manual.legend_sep + li.at(1).desc)],
    circle(radius: 2.1pt, fill: green),
    [#(li.at(2).label + i18n.manual.legend_sep + li.at(2).desc)],
    circle(radius: 1.5pt, fill: paper, stroke: 0.8pt + green),
    [#(li.at(3).label + i18n.manual.legend_sep + li.at(3).desc)],
  )
  v(7mm)
  text(font: sans, size: 9.5pt, weight: "bold")[#i18n.manual.tasks_title]
  v(1.2mm)
  text(size: 7.2pt, fill: muted)[#i18n.manual.tasks_hint]
  v(2.5mm)
  let tasks = i18n.manual.tasks
  table(
    columns: (auto, 1fr, 1fr),
    inset: (x: 4pt, y: 3pt),
    stroke: 0.25pt + ink.transparentize(85%),
    align: (center + horizon, left + horizon, left + horizon),
    ..range(tasks.len()).map(i => (
      text(size: 7pt, fill: muted)[#(i + 1)],
      text(size: 7.6pt)[#tasks.at(i).at(0)],
      text(size: 6.8pt, fill: muted)[#tasks.at(i).at(1)],
    )).flatten(),
  )
  v(6mm)
  text(font: sans, size: 9.5pt, weight: "bold")[#i18n.manual.credits_title]
  v(2mm)
  text(size: 7pt, fill: muted)[#i18n.manual.credits]
}

#let render(p) = {
  if p.type == "cover" { cover-page(p) }
  else if p.type == "blank" { none }
  else if p.type == "index" { index-page(p) }
  else if p.type == "manual" { manual-page(p) }
  else {
    map-page(p)
    if p.type == "global_overview" { intro-box(); legend() }
  }
}
