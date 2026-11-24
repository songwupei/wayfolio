// 途册 Wayfolio · 满版干净底图（无网格 / POI / 路线 / 图例）
// 编译：typst compile typst/basemap.typ out/x.pdf \
//         --input ir_path=cache/ir_a0_osm_basemap.json --root .

#let ir = json("/" + sys.inputs.ir_path)
#let meta = ir.meta
#let pg = ir.pages.at(0)
#let pm = meta.at("config").at("paper")
#let w = pm.width_mm * 1mm
#let h = pm.height_mm * 1mm

#set page(width: w, height: h, margin: 0mm, fill: rgb("#F7F3EA"))
#set text(font: ("Noto Sans CJK SC", "IBM Plex Sans"), size: 5.4pt, fill: rgb("#1E2A22"))

#place(top + left, image("/" + pg.image.path, width: w, height: h, fit: "cover"))

#place(bottom + right, dx: -5mm, dy: -5mm, box(
  fill: rgb("#F7F3EA").transparentize(8%),
  inset: (x: 2mm, y: 1.2mm), radius: 0.8mm,
  stroke: 0.25pt + rgb("#1E2A22").transparentize(78%),
)[
  #meta.at("attribution", default: "")　·　#meta.generated_at.slice(0, 10)
])
