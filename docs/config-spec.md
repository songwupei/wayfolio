# 途册 Wayfolio · 配置规范（草案 v0.1）

> 状态：**v0.2，配置层已实现**（pydantic 模型 + `wayfolio config validate/show`）；矢量 provider 待接。本文定义“所有细节可微调”的目标结构；当前代码只实现了其中一部分，差距见 §11。
> 原则：几何归几何，表现归表现；能写进 YAML 的，不写进模板；每个配置项都能被 `wayfolio config show` 打印出来。

---

## 0. 设计原则

1. **数据、几何、表现三层分离**
   - Source：GPKG / AMap 瓦片 / OSM 瓦片 / stub；
   - Geometry IR：cells、pois、route、minimap 的归一化坐标；
   - Presentation：纸张、字体、颜色、图层顺序、渲染器。
2. **声明式图层**：图层的顺序、开关、数据源、样式全部写在 `layers_*.yaml`，Typst/MapLibre 只按配置循环。
3. **单位显式**：长度用 `mm` / `pt`，颜色用 `#RRGGBB` 或 palette 角色名；不写裸数字。
4. **快照可复现**：IR 里保存“已解析的配置快照 + 各文件 hash”，换主题、换纸只影响重编译，不影响几何。
5. **覆盖有层级**：默认值 < 主题 < 纸张 < 图层 < CLI，后面的覆盖前面的。
6. **未知键报错**：配置用 pydantic `extra="forbid"`，拼错键立即失败，不静默忽略。

---

## 1. 文件布局

```
data/
  places.yaml            # 地点注册表
  Beijing/Haidian/Zizhuyuan/
    place.yaml           # 公园（原 config/park_zizhuyuan.yaml）
    trip.yaml            # 行程（原 config/trip_day1_2.yaml）
    boundary.geojson     # 公园边界
    pois_amap.yaml       # 高德分类点

config/
  outputs.yaml           # 产物矩阵（out/manifest.yaml 的源头）
  paper_a4.yaml          # 纸张档案：册子
  paper_a0.yaml          # 纸张档案：挂图
  style_paper.yaml       # 颜色、字体角色、描边、透明度
  style_paper_b.yaml     # 字体方案 B（个人授权字体）
  layers_booklet.yaml    # A4 图层顺序与样式
  layers_poster.yaml     # A0 图层顺序与样式
  pois_auto.yaml         # AMap 抓取的设施点（停车/入口/餐厅/厕所）
  vector.yaml            # GPKG 路径、MapLibre 渲染参数
```

命令行覆盖：

```bash
wayfolio build --paper a4 --basemap vector \
  --style config/style_paper_b.yaml \
  --layers config/layers_booklet.yaml
```

---

## 1.1 双语与 `--lang`

- 输入 YAML 里的 `name_en` 可选：`park.name_en`、`trip.name_en`、`pois[].name_en`；缺省时英文版回落到中文名。
- 命令行为 `--lang auto|zh|en`。`auto`（默认）按底图判断：`*-en` 底图出英文，其余出中文。
- 语言只决定**文档文案**；底图注记由 provider 决定：
  - `amap-en`：高德英文瓦片（真英文注记）；
  - `osm`：栅格地名随 OSM 样式（`.de` 为中文/拼音），`--lang en` 只改文档文案；
  - `osm-hot`：HOT 样式，纯中文无转写，但标签较少；
  - `osm-full`：OpenFreeMap 底图 + Protomaps z15 标注，全细节纯中文；
  - `vector`：自绘矢量，目前中文。
- 文案在 `src/wayfolio/i18n.py` 生成，作为 `meta.i18n` 快照写进 IR；Typst 模板不再存中文。
- 输出命名：`zizhuyuan_{paper}_{basemap}.pdf`；当语言为 `en` 且底图名不带 `-en` 时追加 `_en`，例如 `zizhuyuan_a0_osm_en.pdf`。

---

## 2. 纸张档案 `paper_*.yaml`

```yaml
version: 1
id: a4-booklet
mode: booklet            # booklet | poster
width: 210mm
height: 297mm
margins:
  inside: 22mm
  outside: 14mm
  top: 16mm
  bottom: 20mm
content: auto            # auto = 由 margins 计算，不允许手写
duplex: true
binding: left            # left | right | none
type_scale: 1.0          # 所有字号、线宽的全局缩放
baseline: 4.2mm          # 可选：基线网格
bleed: 0mm               # MVP 不出血
crop_marks: false
```

```yaml
version: 1
id: a0-poster
mode: poster
width: 1189mm
height: 841mm
margins: 25mm            # 四边等距，给胶带留位
content: auto
duplex: false
binding: none
type_scale: 2.2
bleed: 0mm
crop_marks: false
```

规则：

- `content` 由 `width - inside - outside`、`height - top - bottom` 计算；
- 模板里禁止出现 `174mm`、`261mm` 等字面量；
- `type_scale` 只缩字号/线宽，不缩版心；
- A4 与 A0 共用同一套组件，差异由本文件驱动。

---

## 3. 样式 `style_*.yaml`

### 3.1 颜色角色

```yaml
version: 1
id: paper-ink
palette:
  paper:    "#F7F3EA"
  ink:      "#1E2A22"
  green:    "#3C6E52"
  accent:   "#B65C3A"
  muted:    "#6E7A6B"
  water:    "#CFE0DC"
  land:     "#E2EFD6"
  forest:   "#DCEBCB"
  grass:    "#E8F1DC"
  flower:   "#F1E4C9"
  building: "#D9D4CA"
  road_trunk:       "#BE917C"
  road_tertiary:    "#D0AE99"
  road_residential: "#DED0C2"
  road_path:        "#C9BAAB"
  halo:     "#FBF9F4"
```

引用方式：图层里写 `paper` / `accent`，解析时替换成 hex；也可以直接写 hex。

### 3.2 字体角色与两套方案

```yaml
fonts:
  latin_sans:
    family: [IBM Plex Sans]
    weight: 500
  latin_text:
    family: [IBM Plex Sans]
    weight: 400
  cjk_kai:
    family: [LXGW WenKai]
    weight: 500
  text:
    family: [IBM Plex Sans, LXGW WenKai]
    size: 9pt
    leading: 1.7
  label:
    family: [IBM Plex Sans, LXGW WenKai]
    size: 6.8pt
    weight: 500
  label_tiny:
    family: [IBM Plex Sans, Noto Sans SC]
    size: 6.0pt
  display:
    family: [IBM Plex Sans, LXGW WenKai]
    size: 38pt
    weight: 600
cjk:
  punctuation: compress     # compress | none
  line_break: strict        # strict | loose
  fallback: [Noto Sans CJK SC]
```

**方案 A（OFL，可随仓库分发）**

```yaml
id: paper-ink-a
fonts:
  cjk_kai: {family: [LXGW WenKai]}
  # 标题备选：Zhuque Fangsong（朱雀仿宋，OFL）
```

**默认使用方案 B（个人授权，不随仓库分发）；若 B 的字体缺失，自动回退方案 A。**

**方案 B（个人授权，不随仓库分发）**

```yaml
id: paper-ink-b
fonts:
  cjk_kai: {family: [CangEr JinKai]}      # 仓耳今楷，个人免费/商用需授权
  display: {family: [IBM Plex Sans, JingHwa OldSong]}  # 京華老宋，标题
```

字体规则：

- `family` 是**回退列表**，按顺序找字形：拉丁先命中 Plex，汉字再落到文楷；
- 极小字号（≤6.5pt）允许 `label_tiny` 用黑体，保证可读；
- 字体文件必须放 `assets/fonts/` 或系统已安装，`doctor` 校验存在性与授权声明。

### 3.3 描边、透明度、间距

```yaml
strokes:
  hairline: 0.35pt
  grid: 0.75pt
  grid_partial: 0.65pt
  route: 1.5pt
  minimap_border: 0.7pt
opacity:
  building: 0.62
  grid: 0.9
  fade: 0.995
spacing:
  page_gutter: 4mm
  label_padding: 1.5pt
```

---

## 4. 图层 `layers_*.yaml`

### 4.1 总结构

```yaml
version: 1
id: booklet-default
order:
  - land
  - water
  - building
  - road_casing
  - road_fill
  - road_label
  - parking
  - entrance
  - food
  - toilet
  - grid
  - route
  - poi
  - minimap

layers:
  land: { ... }
  water: { ... }
  # ...
```

规则：

- `order` 必填，未知图层名报错；
- 图层可 `enabled: false` 临时关闭；
- 同一种 `type` 有固定渲染器，参数不同；
- `source.kind` 目前支持：`gpkg`、`pois`、`ir`、`raster`。

### 4.2 面图层：land / water / building

```yaml
land:
  enabled: true
  type: fill
  source:
    kind: gpkg
    dataset: landuse
    layer: landuse_polygon
    bbox: page
  filter:
    landuse: [park, forest, grass, flowerbed, residential, parking]
  style:
    fill:
      by: landuse
      map:
        park: land
        forest: forest
        grass: grass
        flowerbed: flower
        residential: paper
        parking: building
      default: paper
    opacity: 0.95
    stroke: null

water:
  type: fill
  source: {kind: gpkg, dataset: water, layer: water_polygon}
  style: {fill: water, opacity: 1}

building:
  type: fill
  source: {kind: gpkg, dataset: building, layer: buildings}
  style: {fill: building, opacity: 0.62, stroke: null}
```

### 4.3 线图层：道路

```yaml
road_casing:
  type: line
  source: {kind: gpkg, dataset: roads, layer: roads}
  style:
    color: halo
    width:
      by: highway
      map:
        trunk: 7pt
        primary: 6pt
        tertiary: 5pt
        residential: 3.5pt
        service: 3pt
        footway: 2pt
      default: 2pt
    cap: round
    join: round

road_fill:
  type: line
  source: {kind: gpkg, dataset: roads, layer: roads}
  style:
    color:
      by: highway
      map:
        trunk: road_trunk
        primary: road_trunk
        tertiary: road_tertiary
        residential: road_residential
        service: road_residential
        footway: road_path
        cycleway: road_path
        steps: road_path
      default: road_path
    width:
      by: highway
      map: {trunk: 4.4pt, primary: 4pt, tertiary: 3pt, residential: 2pt, service: 1.8pt, footway: 1.1pt}
      default: 1.2pt
    dash:
      by: highway
      map: {footway: [1.2, 1.4], path: [1.2, 1.4], steps: [1, 1]}
      default: null
```

道路等级表（默认值，可改）：

| highway | 颜色 | 线宽 | 线型 |
| --- | --- | --- | --- |
| motorway/trunk | road_trunk | 4.4pt | 实线 |
| primary | road_trunk | 4.0pt | 实线 |
| tertiary/secondary | road_tertiary | 3.0pt | 实线 |
| residential/unclassified | road_residential | 2.0pt | 实线 |
| service | road_residential | 1.8pt | 实线 |
| footway/cycleway/path | road_path | 1.1pt | 虚线 |
| steps | road_path | 1.0pt | 密虚线 |

### 4.4 文字图层：路名

```yaml
road_label:
  type: label
  source: {kind: gpkg, dataset: roads, layer: roads, field: name}
  filter: {has_name: true}
  style:
    font: label
    size:
      by: highway
      map: {trunk: 7.2pt, primary: 7pt, tertiary: 6.6pt, residential: 6.2pt}
      default: 6pt
    color: muted
    halo: {color: halo, width: 1.4pt}
    placement: line        # line | point
    min_length: 40         # 小于该像素长度不标
    allow_overlap: false
    padding: 2pt
```

实现上：这些标签由 MapLibre 渲染（能自动避让）；我们的 POI 标签仍由 Typst 画，两者字体角色一致。

### 4.5 设施点：停车 / 入口 / 餐厅 / 厕所

```yaml
parking:
  type: point
  source: {kind: pois, layer: parking}
  style:
    shape: square
    size: 4pt
    fill: paper
    stroke: {color: ink, width: 0.8pt}
    glyph: "P"
    label: {enabled: true, font: label_tiny, position: right}

entrance:
  type: point
  source: {kind: pois, layer: entrance}
  style:
    shape: gate
    size: 5pt
    fill: green
    label: {enabled: true, font: label, position: right}

food:
  type: point
  source: {kind: pois, layer: food}
  style:
    shape: circle
    size: 4pt
    fill: accent
    label: {enabled: true, font: label}

toilet:
  type: point
  source: {kind: pois, layer: toilet}
  style:
    shape: square
    size: 3.6pt
    fill: paper
    stroke: {color: green, width: 0.7pt}
    glyph: "WC"
```

设施点也可以走 `kind: ir`，由 IR 的 `pois[]` 提供；两种来源按 `id` 去重，`pois_auto.yaml` 里 `locked: true` 的手工点优先。

### 4.6 Typst 叠加图层：网格 / 路线 / POI / 缩略图

```yaml
grid:
  type: cell_rect
  source: {kind: ir, field: cells}
  style:
    stroke: {color: green, width: 0.75pt}
    partial: {dash: dashed, width: 0.65pt}
    fill_current: {color: green, opacity: 0.08}
    label: {enabled: true, font: label_tiny, halo: true}

route:
  type: polyline
  source: {kind: ir, field: route}
  style:
    color: accent
    width: 1.5pt
    cap: round
    join: round

poi:
  type: point
  source: {kind: ir, field: pois}
  style:
    level1: {shape: circle, size: 2.1pt, fill: green, label: {font: label, weight: 600}}
    level2: {shape: circle, size: 1.6pt, fill: paper, stroke: green, label: {font: label, weight: 400}}
    anchor: auto          # 靠近右边界时标签自动右对齐
```

---

## 5. 缩略图 `minimap`

```yaml
minimap:
  enabled: true
  size: {w: 38mm, h: 57mm}
  position: outside-bottom   # outside-bottom | inside-bottom | custom
  inset: 3mm
  base:
    enabled: true
    mode: reuse-global      # reuse-global | own-provider | none
    opacity: 1
  border: {enabled: true, color: ink, width: 0.7pt}
  cell_frame:
    enabled: true
    color: accent
    width: 1.2pt
  day_frame:
    enabled: false
    color: muted
    width: 0.45pt
  grid:
    enabled: false
    color: green
    width: 0.25pt
  poi_dots:
    enabled: false
    size: 1pt
  label:
    enabled: true
    field: cell
    font: label_tiny
    position: top-left
```

默认值就是“底图 + 红框 + 格号”，其余开关默认关；需要时可以逐项打开。

---

## 6. 设施点数据 `pois_auto.yaml`

```yaml
version: 1
generated_at: "2026-11-23T09:00:00+08:00"
source:
  provider: amap
  query_radius_m: 1200
  crs: gcj02
categories:
  entrance: {level: 1, kind: entrance, icon: gate}
  parking:  {level: 2, kind: parking, icon: P}
  food:     {level: 2, kind: food, icon: food}
  toilet:   {level: 2, kind: toilet, icon: wc}
  bus_stop: {level: 2, kind: bus, icon: bus, radius_m: 500}   # 只取公园周边该半径内的站
pois:
  - id: P01
    raw_name: 东门          # 数据源原始名，不显示
    name: 东门
    kind: entrance
    level: 1
    show_icon: true         # 只控制圆点/图标
    show_label: true        # 只控制 P 编号文字
    lonlat: [116.3192, 39.9391]
    source: manual
  - id: P03
    raw_name: 紫竹院公园-紫竹禅院
    name: 紫竹禅院
    kind: sight
    level: 1
    show_icon: true
    show_label: true
    aliases: [伽蓝殿, 祖师殿, 福荫紫竹院, 致养斋, 静逸斋]
    source: amap
    source_id: B0FFFZCNGW
    gcj: [116.315919, 39.943882]   # 高德原始坐标，溯源用
    lonlat: [116.3098, 39.9426]     # 规范坐标，WGS84
```

规则：

- 自动抓取先写入 `pois_auto.generated.yaml`，再与 `pois_auto.yaml` 按 `id`/`name` 合并；
- `locked: true` 的条目优先；
- `lonlat` 统一存 WGS84，是渲染/几何计算的规范坐标；
- `gcj` 存高德原始坐标，仅用于溯源和回查高德底图；
- `kind` 决定索引分组和图标；
- YAML 只有 `show_icon` / `show_label` 两个字段；两者都为 false 时该 POI 不画到地图；
- `parent` 非空的子景点不进入索引；`aliases` 只参与搜索/对照，不显示；
- 抓取结果带 `source`、`fetched_at`，便于审计。

---

## 7. 矢量底图 `vector.yaml`

```yaml
version: 1
datasets:
  roads:      {path: "/mnt/xinjiajuan/SinoGDB-PackSet_gpkg_20260208/SinoGDB-Roads-latest_2026.2.8/SinoGDB-Roads-latest.gpkg", layer: "SinoGDB-Roads-latest-260118"}
  landuse:    {path: ".../SinoGDB-LandSeries-latest_2026.2.8/SinoGDB-LandSeries-latest.gpkg", layer: "landuse_polygon"}
  water:      {path: ".../SinoGDB-WaterDam-latest_2026.2.8/SinoGDB-WaterDam-latest.gpkg", layer: "water_polygon"}
  building:   {path: ".../SinoGDB-Building-latest_2026.2.8/SinoGDB-Building-latest.gpkg", layer: "SinoGDB-Building-latest"}

renderer:
  engine: maplibre
  mode: geojson          # geojson（B1） | pmtiles（B2）
  dpi: 150
  simplify_m: 1.2        # 简化容差，米
  clip: page             # page | park
  chromium: /usr/bin/chromium
  glyphs: local          # local | none
  local_ideograph_font: "LXGW WenKai"
  timeout_s: 90

cache:
  dir: cache/vector
  key: [bbox, px, style_hash, data_version]

source:                    # 外部 GPKG 的区域源包，见 docs/source-cache.md
  regions: config/source_regions.yaml
  cache_dir: cache/sources
  mode: auto               # auto | pack | gpkg
```

B2 时只需把 `mode` 改成 `pmtiles`，增加：

```yaml
tiles:
  path: cache/tiles/zizhuyuan.pmtiles
  minzoom: 13
  maxzoom: 18
  extent: 4096
```

---

## 8. 解析与覆盖顺序

```
内置默认值
  < style_*.yaml
  < paper_*.yaml
  < layers_*.yaml
  < vector.yaml
  < 环境变量（AMAP_API_KEY_S 等）
  < CLI 参数
```

- 解析结果写入 IR `meta.config`：`{paper_id, style_id, layers_id, version, hashes}`；
- 换主题只重编译 Typst/重渲染底图，不重算页序；
- `--style`、`--layers`、`--paper` 可组合覆盖。

---

## 9. 校验

`wayfolio config validate` 必查：

1. `version` 存在且受支持；
2. 未知键报错（pydantic `extra="forbid"`）；
3. `order` 里的图层都存在，且无重复；
4. `source.dataset` 指向的 gpkg/layer 存在且可读；
5. 颜色能解析（hex 或 palette 角色）；
6. 字体文件存在，授权字段非空；
7. POI id 唯一，`kind`/`level` 在允许集合内；
8. bbox 有交集，paper 的 `content` 计算结果为正；
9. 图层引用的 `style` 字段类型正确（宽度是长度、透明度 0–1）。

`wayfolio config show --paper a4 --style b` 打印解析后的完整快照，便于对比。

---

## 10. 最小可运行示例（A4，方案 A）

```bash
wayfolio build --paper a4 --basemap vector \
  --style config/style_paper.yaml \
  --layers config/layers_booklet.yaml \
  -o out/zizhuyuan_a4_vector.pdf
```

命令行里不出现任何字号、颜色、图层顺序——全部来自配置。

---

## 11. 当前实现与目标的差距

| 能力 | 现状 | 目标 |
| --- | --- | --- |
| 纸张 | Python `grid.py` 与 Typst 各写一份 | 只读 `paper_*.yaml`，模板零字面量 |
| 字体 | 只有 serif/sans/display 三角色 | 角色化 + 两套方案 + 按图层覆盖 |
| 图层顺序 | `typst/lib.typ` 写死 | `layers_*.yaml` 的 `order` |
| 底图 | `osm_tiles` / `amap_tiles` 栅格 | 增加 `vector` provider（GPKG→MapLibre） |
| 缩略图 | 固定 38×57，只有红框+天数框 | 全项开关，默认底图+红框+格号 |
| 设施点 | 手工 YAML | AMap 自动抓取 + 手工锁定 |
| 输出格式 | PDF | PDF/SVG/PNG 可切换 |
| 配置校验 | 无 | pydantic + `config validate/show` |

---

## 12. 质量策略（印刷优先）

### 12.1 底图渲染

| 纸型 | 目标 DPI | MapLibre 设备像素比 | 瓦片最低 zoom | 说明 |
| --- | --- | --- | --- | --- |
| A4 | 300 | 2–3 | 19 | 文字与线划清晰，底图不放大糊 |
| A0 | 180–200 | 1–2 | 19 | 1 米观看距离足够 |

- 底图 PNG 不二次放大：目标像素 = 版心 mm / 25.4 × DPI；
- 打印主链路使用 **B1（GeoJSON，无瓦片简化）**，保证几何 100% 精度；
- B2（PMTiles）用 **tippecanoe v2.82**（已安装）切瓦片，只用于可缩放预览/交互；印刷主链路仍用 B1，除非 SSIM 验证通过。

### 12.2 SVG 与 PDF

- **PDF 是印刷母版**：底图 300dpi 位图 + Typst 矢量文字/网格/路线；PDF + SVG 同时导出（SVG 底图仍为位图）。
- **SVG 是编辑/预览导出**：文字与线划是矢量，底图仍是位图；放大时底图会糊、文字不会，二者不同步；
- 真正的全矢量输出需要“GeoJSON → 自绘 SVG / Mapnik / QGIS”另一条渲染器，属于 P3，不在 B1/B2 范围内。

### 12.3 质量门禁

1. B1 与 B2 在同一 bbox、同一尺寸下做像素对比，SSIM ≥ 0.995 才允许用 B2 出图；
2. 每页检查底图有效 DPI、文字是否溢出、标签是否遮挡关键地物；
3. 字体缺失时构建失败，不静默回退到系统默认字体；
4. 中文注记必须来自 GPKG 的 `name` 或 `pois_auto.yaml`，不允许瓦片烘焙的方块字。

---

## 13. 待定

1. 方案 B 的字体授权范围（仓耳今楷/京華老宋是否只限个人打印）。
2. 建筑图层默认开还是关（当前开，0.62 透明度）。
3. B2 已确定用 tippecanoe v2.82；下一步只验证 z19 切片的 SSIM。
4. SVG 已确定保留（编辑/预览），底图仍为 300dpi 位图；全矢量输出不在本期。

---

## 14. 地点展示配置 `display.yaml`

```yaml
version: 1
display:
  a4:
    card: false         # A4 没有标题卡，此项无效
    pois: true
    amap_pois: true
    trip: true
    boundary: false
  a0:
    card: true
    pois: true
    amap_pois: true
    trip: true
    boundary: true
```

- `pois` / `trip` 对 A4/A0 模板都生效；
- `amap_pois` 只对 `--basemap vector` 生效；amap/osm 瓦片上的字是烘死的，关不掉；
- `boundary` 读取同目录 `boundary.geojson`，画在底图之上、网格/路线之下；
- 缺省值：`card/pois/amap_pois/amap_labels/trip = true`，`boundary = false`；
- 旧配置的 `display.poster` 仍作为兼容 alias。

## 15. 标题卡 `card.yaml` + 页脚 `footer.yaml`

```yaml
# card.yaml
version: 1
card:
  title:
    show: true
    text: 紫竹院公园
  subtitle:
    show: true
    text: 紫竹院两日 · 两日行程
  coordinates:
    show: true
    text: 39.9413°N / 116.3137°E
  brand:
    show: false
    text: 途册 WAYFOLIO · A0 挂图
  notes:
    show: false
    text: 空间按 3×3 网格分页……
```

图例已拆到 `legend.yaml`，不再放 `card.yaml`。

```yaml
# footer.yaml
version: 1
footer:
  show: true
  lines:
    - 3×3 网格：列 A–C，行 1–3；D1/D2 为所属天。
    - 先在图上定顺序，再翻 A4 册子的概览与详图。
```

- 每个 section 支持 `show: false`；
- `legend.items` 每项也支持 `show: false`；
- 各 section 缺省回落到 IR/`i18n`；
- `footer` 只在 `--poster-title compact` 且 `footer.show: true` 下显示；
- `full` 模式会使用 `brand/subtitle/notes`，`none` 不画标题卡。

### card 尺寸 token

```yaml
papers:
  a3:
    card:
      anchor: top-right
      x_mm: 4
      y_mm: 3
      width_mm: 116.3
      padding_mm:
        top: 3.4
        right: 3.4
        bottom: 3.4
        left: 3.4
      gap:
        title_rule_pt: -10
        rule_coords_pt: 4
        coords_bottom_pt: 6
```

- 外定位：`anchor + x_mm/y_mm`；
- 卡片宽度：`width_mm`；
- 四边内边距：`padding_mm`；
- 内部间距：`gap`。

---

## 16. 高德注记 `pois_amap.yaml`

同一个文件里用 `feature_type` 区分：

```yaml
- id: L-WATER-001
  feature_type: label
  raw_name: 北小湖
  name: 北小湖
  category: label
  kind: water
  gcj: [116.320781, 39.941964]
  lonlat: [116.3147, 39.9410]
  label_size: 11
  angle: 0
  source: amap-raster
  verified: true
```

- `feature_type: poi`：图标 + 名称；
- `feature_type: label`：只有文字，`show_icon: false`；
- `display.amap_labels` 控制 label 层；
- 工具：

```bash
python tools/amap_labels.py inventory   --bbox 116.3076,39.9376,116.3199,39.9451 --zoom 17
python tools/amap_labels.py merge --csv cache/amap_labels/inventory_z17.csv
python tools/amap_labels.py add --name 北小湖 --lon 116.3147 --lat 39.9410 --kind water
```
