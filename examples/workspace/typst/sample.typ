// 途册 Wayfolio · M0 中文样张
// 验证：中文渲染、A4 版心、双面内侧/外侧、页眉页脚
// 编译：typst compile typst/sample.typ out/sample.pdf

#set page(
  paper: "a4",
  margin: (inside: 22mm, outside: 14mm, top: 16mm, bottom: 20mm),
  header: context {
    set text(size: 7.5pt, fill: rgb("#2f6f4e"))
    grid(
      columns: (1fr, auto),
      align: (left, right),
      [途册 Wayfolio · 中文样张],
      [#if calc.odd(here().page()) [外侧在右] else [外侧在左]],
    )
    v(-2pt)
    line(length: 100%, stroke: 0.5pt + rgb("#1d3b2a"))
  },
  footer: context {
    set text(size: 7.5pt)
    line(length: 100%, stroke: 0.5pt + rgb("#1d3b2a"))
    v(3pt)
    grid(
      columns: (1fr, auto),
      align: (left, right),
      [版心 174×261mm · 内侧 22mm · 外侧 14mm],
      [第 #here().page() 页],
    )
  },
)

#set text(font: ("Noto Serif CJK SC",), lang: "zh", size: 10.5pt)
#set par(justify: true, leading: 0.8em, first-line-indent: (amount: 2em, all: true))
#set heading(numbering: none)

#show heading.where(level: 1): it => block(above: 0pt, below: 1.4em)[
  #set text(font: "Noto Sans CJK SC", size: 22pt, weight: "bold", fill: rgb("#1d3b2a"))
  #it.body
]

#show heading.where(level: 2): it => block(above: 1.2em, below: 0.6em)[
  #set text(font: "Noto Sans CJK SC", size: 13pt, weight: "bold", fill: rgb("#2f6f4e"))
  #it.body
]

#align(center + horizon)[
  #text(font: "Noto Sans CJK SC", size: 9pt, fill: rgb("#2f6f4e"))[M0 · 排版地基]
  #v(0.4em)
  #text(font: "Noto Sans CJK SC", size: 30pt, weight: "bold")[途册 Wayfolio]
  #v(0.6em)
  #text(size: 11pt, fill: rgb("#555"))[把公园与行程编译成一本能带路的册子]
]

#pagebreak()

= 把空间编译成纸

纸质手册相对手机地图的唯一优势，是空间关系始终可见、无需缩放滑动。所有版式与导航设计都服从这一点：网格常驻、页码常驻、微缩图常驻，读者不需要记住自己在哪一页。

这本册子按「天」组织，按「网格」分页。每一天有自己的概览和若干张详图，同一片区域在不同天各出一页，页眉注明“与 Day X 同区域”。翻页时，页脚给出相邻页、全局概览和当天概览的入口。

== 网格与三态

公园被等分为三列三行，列用 A—C，行用 1—3，编号全局唯一。网格有三种状态：实线表示完整落在当天范围内，虚线表示被当天边界切开，不画表示不在当天范围。缺失的方向不画箭头——缺失本身就是信息。

== 这一页在验证什么

- 中文正文与标题是否正常断行、标点是否挤压；
- 双面打印时，内侧 22mm、外侧 14mm 是否正确镜像；
- 页眉页脚是否落在版心之外，不被正文覆盖；
- 页码是否随物理页递增。

#if true [
  #v(1em)
  #table(
    columns: (1fr, 1fr, 1fr),
    inset: 6pt,
    stroke: 0.5pt + rgb("#bbb"),
    [检查项], [预期], [结果],
    [中文渲染], [无豆腐块], [待填],
    [版心], [174×261mm], [待填],
    [双面外侧], [奇右偶左], [待填],
    [页码], [连续], [待填],
  )
]
