// 途册 Wayfolio · OSM 底图样式图例 / OSM Basemap Style Sheet
// 编译：typst compile typst/style_sheet.typ out/style_sheet.pdf --root .

#let d = json("/cache/style_sheet.json")
#let paper = rgb("#F7F3EA")
#let ink = rgb("#1E2A22")
#let green = rgb("#3C6E52")
#let accent = rgb("#B65C3A")
#let muted = rgb("#6E7A6B")
#let mono = ("IBM Plex Mono", "Noto Sans Mono CJK SC", "Noto Sans CJK SC")
#let sans = ("IBM Plex Sans", "Noto Sans CJK SC", "Noto Sans SC")

#set page(paper: "a3", flipped: true, margin: (x: 12mm, y: 11mm), fill: paper)
#set text(font: sans, lang: "zh", size: 8pt, fill: ink, hyphenate: false)
#set par(leading: 0.5em, spacing: 0.7em)

#let swatch(it) = grid(
  columns: (5mm, 1fr), column-gutter: 1.4mm, align: (left + horizon, left + horizon),
  rect(width: 5mm, height: 5mm, fill: rgb(it.hex), radius: 0.6pt,
    stroke: 0.2pt + ink.transparentize(82%)),
  [
    #text(size: 5.2pt, weight: "bold")[#it.zh]
    #text(size: 4.9pt, fill: muted)[· #it.en]
    #linebreak()
    #text(size: 4.7pt, fill: muted, font: mono)[#it.hex]
  ],
)

#let card(s) = block(
  width: 100%, height: 116mm,
  stroke: 0.45pt + ink.transparentize(75%), radius: 2.5pt, clip: true, fill: paper,
)[
  #image("/cache/style_samples/" + s.sample, width: 100%, height: 52mm, fit: "cover")
  #block(inset: (x: 3mm, y: 2.6mm))[
    #grid(columns: (1fr, auto), align: (left + horizon, right + horizon), column-gutter: 1.5mm,
      text(size: 10.5pt, weight: "bold")[#s.name],
      box(
        fill: (if s.ok { green } else { accent }).transparentize(90%),
        inset: (x: 2.6pt, y: 1.2pt), radius: 1.5pt,
        text(size: 4.6pt, weight: "bold", fill: (if s.ok { green } else { accent }))[
          #s.status / #s.status_en],
      ),
    )
    #v(1mm)
    #text(size: 5.4pt, fill: green, font: mono)[#s.cli]
    #v(1.4mm)
    #grid(columns: (9mm, 1fr), row-gutter: 0.8mm, column-gutter: 1.5mm,
      text(size: 5.1pt, fill: muted)[注记], text(size: 5.5pt)[#s.labels_zh / #s.labels_en],
      text(size: 5.1pt, fill: muted)[密度], text(size: 5.5pt)[#s.density_zh / #s.density_en · #s.zoom],
    )
    #v(1.3mm)
    #text(size: 5.4pt, fill: muted)[#s.note_zh]
    #linebreak()
    #text(size: 4.9pt, fill: muted)[#s.note_en]
    #v(1.3mm)
    #grid(columns: (1fr, 1fr), row-gutter: 1.4mm, column-gutter: 2mm,
      ..s.swatches.map(it => swatch(it)).flatten())
    #v(0.6mm)
    #text(size: 4.5pt, fill: muted, font: mono)[#s.cache]
  ]
]

// 页头
#grid(columns: (1fr, auto), align: (left + horizon, right + horizon), [
  #text(size: 6.6pt, tracking: 0.24em, fill: green)[途册 WAYFOLIO · 底图规范 / BASEMAP SPEC]
  #v(1.6mm)
  #text(size: 25pt, weight: "bold", fill: ink)[#d.title_zh]
  #h(3mm)
  #text(size: 12pt, fill: muted)[#d.title_en]
], [
  #text(size: 6.6pt, fill: muted, font: mono)[#d.date]
])
#v(1.6mm)
#text(size: 8pt, fill: muted)[#d.subtitle_zh]
#linebreak()
#text(size: 6.6pt, fill: muted)[#d.subtitle_en]
#v(2mm)
#line(length: 100%, stroke: 0.5pt + ink.transparentize(62%))
#v(4mm)

// 样式卡片
#grid(columns: (1fr, 1fr, 1fr, 1fr), column-gutter: 4.5mm,
  ..d.styles.map(s => card(s)).flatten())

#v(5mm)

// 图例 + 叠加配色
#let glyph(kind) = if kind == "full" {
  rect(width: 12pt, height: 7pt, stroke: 0.8pt + green)
} else if kind == "partial" {
  rect(width: 12pt, height: 7pt, stroke: (paint: green, thickness: 0.8pt, dash: "dashed"))
} else if kind == "l1" {
  circle(radius: 2.3pt, fill: green)
} else if kind == "l2" {
  circle(radius: 1.7pt, fill: paper, stroke: 0.8pt + green)
} else if kind == "route" {
  rect(width: 16pt, height: 1.6pt, fill: accent)
} else if kind == "frame_thin" {
  rect(width: 14pt, height: 9pt, stroke: 0.45pt + ink)
} else {
  rect(width: 14pt, height: 9pt, stroke: 1.2pt + accent)
}

#grid(columns: (1.12fr, 0.88fr), column-gutter: 9mm, [
  #text(size: 9.5pt, weight: "bold")[图例 / Legend]
  #v(1.6mm)
  #table(
    columns: (auto, 62mm, 1fr), inset: (x: 2pt, y: 2.5pt), stroke: none,
    align: (center + horizon, left + horizon, left + horizon),
    ..d.legend.map(it => (
      glyph(it.kind),
      text(size: 6.4pt)[#it.zh],
      text(size: 5.8pt, fill: muted)[#it.en],
    )).flatten()
  )
], [
  #text(size: 9.5pt, weight: "bold")[纸墨与叠加色 / Paper & overlay]
  #v(1.6mm)
  #grid(columns: (1fr, 1fr), row-gutter: 1.9mm, column-gutter: 3mm,
    ..d.overlay.map(it => swatch(it)).flatten())
  #v(2mm)
  #text(size: 6pt, fill: muted)[#d.sample_note_zh]
  #linebreak()
  #text(size: 5.5pt, fill: muted)[#d.sample_note_en]
])

#v(5mm)

// 开关
#text(size: 9.5pt, weight: "bold")[样式开关 / Style switch]
#v(1mm)
#text(size: 6.3pt, fill: muted)[栅格的“开关”是换瓦片样式，同一样式内无法单独关掉某种语言的注记。 / A raster switch swaps the tile style; a style cannot hide one label language.]
#v(1.8mm)
#table(
  columns: (1.05fr, 1fr, 1.35fr), inset: (x: 4pt, y: 2.6pt),
  stroke: (x, y) => if y == 0 { none } else { 0.25pt + ink.transparentize(84%) },
  fill: (_, y) => if y == 0 { green.transparentize(90%) } else { none },
  align: (left + horizon, left + horizon, left + horizon),
  text(size: 6.4pt, weight: "bold", fill: green)[需求 / Need],
  text(size: 6.4pt, weight: "bold", fill: green)[命令 / Command],
  text(size: 6.4pt, weight: "bold", fill: green)[结果 / Result],
  ..d.switch.map(row => (
    [#row.need_zh #linebreak() #text(size: 5.4pt, fill: muted)[#row.need_en]],
    text(size: 6pt, font: mono)[#row.cmd],
    [#row.result_zh #linebreak() #text(size: 5.4pt, fill: muted)[#row.result_en]],
  )).flatten()
)

#v(2.5mm)
#block(width: 100%, fill: accent.transparentize(93%), inset: (x: 3mm, y: 2mm), radius: 1.5pt,
  stroke: (left: 2pt + accent))[
  #text(size: 6.3pt)[
    #text(weight: "bold")[建议 / Recommendation：]默认保留 `osm`；纯中文优先 `amap`；
    要 OSM 风格纯中文用 `osm-full`（全细节）或 `osm-hot`（轻量但标签少）。 /
    Keep `osm` by default; prefer `amap` for Chinese-only; use `osm-full` for full detail or `osm-hot` for a lighter OSM look.
  ]
]

#v(3.5mm)
#line(length: 100%, stroke: 0.4pt + ink.transparentize(78%))
#v(1.4mm)
#grid(columns: (1fr, auto), align: (left + horizon, right + horizon),
  text(size: 5.6pt, fill: muted)[配色从瓦片实际采样；纸墨与叠加色来自 `config/style_paper_b.yaml`。 / Tile colours sampled from actual tiles; overlay palette from config/style_paper_b.yaml.],
  text(size: 5.6pt, fill: muted, font: mono)[途册 Wayfolio · #d.date],
)
