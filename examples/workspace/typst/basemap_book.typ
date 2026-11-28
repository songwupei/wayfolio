// 途册 Wayfolio · A4 底图册（保留叠加，去图例）+ 两页详解图例
// 编译：typst compile typst/basemap_book.typ out/x.pdf \
//         --input ir_path=cache/ir_a4_osm_book.json --root .

#import "lib.typ": *

#let pm = cfg.paper
#let mg = pm.margins_mm
#let map-pages = pages

#set page(
  width: pm.width_mm * 1mm,
  height: pm.height_mm * 1mm,
  margin: (inside: mg.inside * 1mm, outside: mg.outside * 1mm,
           top: mg.top * 1mm, bottom: mg.bottom * 1mm),
  header: context header-for(page-at(here().page())),
  footer: context footer-for(page-at(here().page()), here().page()),
  fill: paper,
)
#set text(font: serif, lang: i18n.lang, size: 9pt, fill: ink)
#set par(leading: 0.7em)

// 15 个地图页：网格 / POI / 路线 / 微缩图 / 页眉页脚，但不画图例
#for (i, p) in map-pages.enumerate() {
  if i > 0 { pagebreak() }
  map-page(p)
  if p.type == "global_overview" { intro-box() }
}

// ========== 图例 A：符号 ==========
#let legend-page(body) = page(
  margin: (x: 14mm, y: 12mm), header: none, footer: none, fill: paper, body,
)

#pagebreak()
#legend-page[
  #set text(size: 7pt)
  #grid(columns: (1fr, auto), align: (left + horizon, right + horizon), [
    #text(size: 6.5pt, tracking: 0.22em, fill: green)[途册 WAYFOLIO · 图例 / LEGEND]
    #v(1mm)
    #text(size: 21pt, weight: "bold")[图例 A · 符号 / Symbols]
  ], [
    #text(size: 6pt, fill: muted)[#meta.generated_at.slice(0, 10)]
  ])
  #v(1.4mm)
  #text(size: 6.4pt, fill: muted)[每条配一张实际底图小样；尺寸为打印线宽。 / Each item shows a real basemap crop; specs are printed stroke widths.]
  #v(3mm)
  #line(length: 100%, stroke: 0.4pt + ink.transparentize(65%))
  #v(3.5mm)

  #let overlay(kind) = {
    if kind == "full" {
      rect(width: 27mm, height: 17mm, stroke: 1pt + green)
    } else if kind == "partial" {
      rect(width: 27mm, height: 17mm, stroke: (paint: green, thickness: 0.9pt, dash: "dashed"))
    } else if kind == "l1" {
      box(baseline: 0.3em)[#circle(radius: 1.3mm, fill: green) #h(1.4mm) #text(size: 7.2pt, weight: "bold")[P04]]
    } else if kind == "l2" {
      box(baseline: 0.3em)[#circle(radius: 1mm, fill: paper, stroke: 0.8pt + green) #h(1.4mm) #text(size: 7.2pt)[P09]]
    } else if kind == "route" {
      rect(width: 32mm, height: 0.8mm, fill: accent)
    } else {
      block(width: 32mm, height: 19mm)[
        #place(top + left, rect(width: 32mm, height: 19mm, stroke: 0.5pt + ink))
        #place(center + horizon, rect(width: 21mm, height: 12mm, stroke: 1.4pt + accent))
      ]
    }
  }

  #let card(img, kind, zh, en, dzh, den, spec) = block(
    width: 100%, breakable: false,
    stroke: 0.35pt + ink.transparentize(75%), radius: 1.5pt, clip: true,
  )[
    #block(width: 100%, height: 36mm, clip: true)[
      #image("/cache/legend/" + img, width: 100%, height: 36mm, fit: "cover")
      #place(center + horizon, overlay(kind))
    ]
    #block(inset: (x: 3mm, y: 2mm))[
      #text(size: 8.2pt, weight: "bold")[#zh]
      #text(size: 6.1pt, fill: muted)[· #en]
      #linebreak()
      #text(size: 5.9pt, fill: muted)[#dzh]
      #linebreak()
      #text(size: 5.4pt, fill: muted)[#den]
      #linebreak()
      #text(size: 5.6pt, fill: green, font: ("IBM Plex Mono", "Noto Sans Mono CJK SC"))[#spec]
    ]
  ]

  #grid(columns: (1fr, 1fr), column-gutter: 5mm, row-gutter: 3.2mm,
    card("card1.png", "full", "完整格", "Full cell", "整格都在当天范围", "the whole cell is inside the day", "0.75pt solid"),
    card("card2.png", "partial", "部分格", "Partial cell", "只覆盖当天范围的一部分", "only partly inside the day", "0.65pt dashed"),
    card("card3.png", "l1", "一级 POI", "Level-1 POI", "图上只标编号，名字见交叉索引", "ID only on the map; names in the index", "dot 2.2pt filled"),
    card("card4.png", "l2", "二级 POI", "Level-2 POI", "只在详图出现，同样只标编号", "detail maps only; ID only", "dot 1.5pt hollow"),
    card("card5.png", "route", "路线", "Route", "POI 之间的示意连线，不是导航", "schematic link, not navigation", "1.5pt accent"),
    card("card6.png", "frame", "微缩图框", "Minimap frames", "细框为当天范围，粗框为当前格", "thin = the day, thick = this cell", "0.45pt / 1.2pt"),
  )

  #v(4mm)
  #text(size: 6.4pt, fill: green, weight: "bold")[纸墨与叠加色 / Paper & overlay]
  #v(1.4mm)
  #grid(columns: (auto, auto, auto, auto, auto), column-gutter: 5mm,
    [#rect(width: 5mm, height: 5mm, fill: paper, stroke: 0.3pt + ink) #h(1.2mm) 纸色 / Paper],
    [#rect(width: 5mm, height: 5mm, fill: ink) #h(1.2mm) 墨色 / Ink],
    [#rect(width: 5mm, height: 5mm, fill: green) #h(1.2mm) 网格 / Grid],
    [#rect(width: 5mm, height: 5mm, fill: accent) #h(1.2mm) 路线 / Route],
    [#rect(width: 5mm, height: 5mm, fill: muted) #h(1.2mm) 次要 / Muted],
  )
  #v(3mm)
  #line(length: 100%, stroke: 0.3pt + ink.transparentize(78%))
  #v(1.2mm)
  #text(size: 5.6pt, fill: muted)[底图 #meta.at("attribution", default: "") · 生成于 #meta.generated_at]
]

// ========== 图例 B：定位与读图 ==========
#pagebreak()
#legend-page[
  #set text(size: 7pt)
  #text(size: 6.5pt, tracking: 0.22em, fill: green)[途册 WAYFOLIO · 图例 / LEGEND]
  #v(1mm)
  #text(size: 21pt, weight: "bold")[图例 B · 定位 / Orientation]
  #v(1.4mm)
  #text(size: 6.4pt, fill: muted)[天标签、当前格、微缩图与页脚导航；最后一格是 15 个地图页的索引。 / Day tags, current cell, minimap and footer navigation; the last block indexes all 15 map pages.]
  #v(3mm)
  #line(length: 100%, stroke: 0.4pt + ink.transparentize(65%))
  #v(3mm)

  #let oc(kind) = {
    if kind == "days" {
      box(fill: paper.transparentize(6%), inset: (x: 2.5pt, y: 1mm), radius: 1.5pt,
        stroke: 0.5pt + accent.transparentize(50%),
        text(size: 10pt, fill: accent, weight: "bold")[D1 D2])
    } else if kind == "current" {
      rect(width: 30mm, height: 19mm, fill: green.transparentize(88%), stroke: 1pt + green)
    } else if kind == "mini" {
      block(width: 32mm, height: 22mm)[
        #place(top + left, rect(width: 32mm, height: 22mm, stroke: 0.3pt + green.transparentize(50%)))
        #place(top + left, dx: 7mm, dy: 5mm, rect(width: 18mm, height: 12mm, stroke: 0.5pt + ink))
        #place(top + left, dx: 11mm, dy: 8mm, rect(width: 10mm, height: 6mm, stroke: 1.4pt + accent))
      ]
    } else {
      box(width: 34mm, fill: paper, inset: 1.4mm, stroke: 0.3pt + ink.transparentize(70%))[
        #text(size: 4.6pt, fill: ink)[◀ A2 · 第 3 页　全局 第 1 页]
        #linebreak()
        #text(size: 4.6pt, fill: ink)[日概览 第 4 页　B3 · 第 6 页 ▶]
      ]
    }
  }

  #let card2(img, kind, zh, en, dzh, den) = block(
    width: 100%, breakable: false,
    stroke: 0.35pt + ink.transparentize(75%), radius: 1.5pt, clip: true,
  )[
    #block(width: 100%, height: 34mm, clip: true)[
      #image("/cache/legend/" + img, width: 100%, height: 34mm, fit: "cover")
      #place(center + horizon, oc(kind))
    ]
    #block(inset: (x: 3mm, y: 2mm))[
      #text(size: 8pt, weight: "bold")[#zh]
      #text(size: 6pt, fill: muted)[· #en]
      #linebreak()
      #text(size: 5.8pt, fill: muted)[#dzh]
      #linebreak()
      #text(size: 5.3pt, fill: muted)[#den]
    ]
  ]

  #grid(columns: (1fr, 1fr), column-gutter: 5mm, row-gutter: 3mm,
    card2("card3.png", "days", "D1 / D2 天标签", "Day tags", "标在格子的右上角，表示该区域属于哪一天", "top-right of a cell: which day owns it"),
    card2("card4.png", "current", "当前格高亮", "Current cell", "淡绿底 + 实线框，表示本页详图所在格", "tinted fill + solid frame for the page's cell"),
    card2("card5.png", "mini", "微缩图上下文", "Minimap context", "细框是当天范围，粗框是当前格", "thin frame = the day, thick = current cell"),
    card2("card6.png", "nav", "页脚导航", "Footer navigation", "相邻格、全局页、日概览页、下一格", "neighbouring cell, global, day overview, next cell"),
  )

  #v(4mm)
  #text(size: 6.4pt, fill: green, weight: "bold")[15 页地图索引 / Page index]
  #v(1.4mm)
  #let idx = ("A1", "A2", "A3", "B1", "B2", "B3", "C1", "C2", "C3")
  #table(
    columns: (auto, 1fr, 1fr),
    inset: (x: 3pt, y: 2pt),
    stroke: 0.25pt + ink.transparentize(82%),
    align: (center + horizon, center + horizon, center + horizon),
    text(size: 6pt, weight: "bold", fill: green)[格 / Cell],
    text(size: 6pt, weight: "bold", fill: green)[Day 1],
    text(size: 6pt, weight: "bold", fill: green)[Day 2],
    ..idx.map(cell => (
      text(size: 6pt, weight: "bold")[#cell],
      ..(1, 2).map(day => {
        let pg = map-pages.find(p => p.type == "detail" and p.day == day and p.cell == cell)
        if pg == none { text(size: 5.8pt, fill: muted)[—] } else { text(size: 5.8pt)[p. #pg.display_no] }
      })
    )).flatten()
  )
  #v(2mm)
  #text(size: 5.6pt, fill: muted)[地图页共 15 页：全局 1 页 + 日概览 2 页 + 详图 12 页；页脚数字沿用册子显示页号。 / 15 map pages; footer keeps the booklet's display page numbers.]
]
