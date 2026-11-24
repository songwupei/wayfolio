// 途册 Wayfolio · 干净底图 + 全部 POI + 两日路线（无网格/标题/图例）
#let ir = json("/" + sys.inputs.ir_path)
#let meta = ir.meta
#let p = ir.pages.at(0)
#let pm = meta.at("config").at("paper")
#let w = pm.width_mm * 1mm
#let ph = pm.height_mm * 1mm
#let paper = rgb("#F7F3EA")
#let ink = rgb("#1E2A22")
#let green = rgb("#3C6E52")
#let accent = rgb("#B65C3A")
#let muted = rgb("#6E7A6B")

#set page(width: w, height: ph, margin: 0mm, fill: paper)
#set text(font: ("Noto Sans CJK SC", "IBM Plex Sans"), size: 5.4pt, fill: ink)

#place(top + left, image("/" + p.image.path, width: w, height: ph, fit: "cover"))

// 路线：Day 1 实线 / Day 2 虚线
#for seg in p.route {
  let pts = seg.at("points")
  let day = seg.at("day", default: 1)
  for i in range(1, pts.len()) {
    let a = (pts.at(i - 1).at(0) * w, pts.at(i - 1).at(1) * ph)
    let b = (pts.at(i).at(0) * w, pts.at(i).at(1) * ph)
    place(top + left, line(start: a, end: b, stroke: 5.4pt + paper.transparentize(8%)))
    place(top + left, line(start: a, end: b, stroke: if day == 1 {
      2.4pt + accent
    } else {
      (paint: green, thickness: 2.4pt, dash: (5pt, 3pt))
    }))
  }
}

// POI：点 + 编号
#let halo-id(body, size, colour) = box(baseline: 0.3em)[
  #for (dx, dy) in ((-1.2pt, -1pt), (0pt, -1.3pt), (1.2pt, -1pt),
                     (-1.4pt, 0pt), (1.4pt, 0pt),
                     (-1.2pt, 1pt), (0pt, 1.3pt), (1.2pt, 1pt)) {
    place(dx: dx, dy: dy, text(size: size, weight: "bold", fill: paper)[#body])
  }
  #text(size: size, weight: "bold", fill: colour)[#body]
]

#for q in p.pois {
  let lvl = q.at("level", default: 1)
  let dot = circle(radius: if lvl == 1 { 7pt } else { 5pt },
    fill: if lvl == 1 { green } else { paper },
    stroke: if lvl == 1 { 1.8pt + paper } else { 1.8pt + green })
  let label = halo-id(q.id, if lvl == 1 { 15pt } else { 12pt }, if lvl == 1 { green } else { ink })
  if q.at("anchor", default: "left") == "right" {
    place(top + right, dx: -(1 - q.x) * w - 5pt, dy: q.y * ph,
      box(baseline: 0.3em)[#label #h(4pt) #dot])
  } else {
    place(top + left, dx: q.x * w, dy: q.y * ph,
      box(baseline: 0.3em)[#dot #h(4pt) #label])
  }
}

#place(bottom + right, dx: -5mm, dy: -5mm, box(
  fill: paper.transparentize(8%), inset: (x: 2mm, y: 1.2mm), radius: 0.8mm,
  stroke: 0.25pt + ink.transparentize(78%),
)[
  #meta.at("attribution", default: "")　·　#meta.generated_at.slice(0, 10)
])
