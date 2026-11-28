// 途册 Wayfolio · A4 册子入口
// 编译：typst compile typst/main.typ out/book_a4_stub.pdf \
//         --input ir_path=cache/ir_a4_stub.json --root .

#import "lib.typ": *

#let pm = cfg.paper
#let mg = pm.margins_mm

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

#for (i, p) in pages.enumerate() {
  if i > 0 { pagebreak() }
  render(p)
}
