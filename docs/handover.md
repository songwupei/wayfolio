# 交接与补写（2026-11-23）

> 用途：把“已完成 / 未完成 / 已知坑 / 复现命令”集中写清楚，换人或隔一段时间回来能直接接上。
> 主方案见 `plan.md`，配置规范见 `config-spec.md`。

## 1. 当前状态

- A4 中/英文册子（20 页）与 A0 中/英文挂图（1 页）可出图，书签与 `verify` 通过；
- 文案中英双语（`src/wayfolio/i18n.py` → IR `meta.i18n` 快照），`--lang auto|zh|en`；
- 配置层（paper / style / layers / vector）已实现，paper/style/图层开关已进 Typst；
- 矢量底图 `vector` provider 全本 20 页跑通（SinoGDB + MapLibre + 本机文楷）；
- OSM 底图改用 `tile.openstreetmap.de`：瓦片内嵌 CJK，中文地名不再是方块；
- 另有 `osm-hot`：HOT 样式纯中文、无拼音转写，但地名标签明显更少，默认未启用；
- 新增 `osm-full`：OpenFreeMap 底图 + Protomaps z15 标注，全细节纯中文；已出 A4/A0；`--labels all` 出全 POI 标签测试版；
- 新增 `--basemap-only`：满版干净底图（无网格/POI/路线/图例），文件名 `_basemap.pdf`；
- A4 地图册（保留叠加、去图例）+ 两页详解图例：`typst/basemap_book.typ` + `tools/build_basemap_book.py`；
- A0 底图 1:1 切分为 16 页 A4 横版分幅（无导航）：`tools/split_a0_basemap.py`；
- POI 叠加统一为“圆点 + 编号”无底色样式；A0 暂无 POI 名称对照。
- A0 挂图已加 Day 1（实线）/ Day 2（虚线）园路，图例含路线、二级/三级 POI；`--labels all` 可上全部 POI。
- 高德瓦片按 `lang` 分缓存目录（`zh_cn/`、`en/`），中英不会串图；
- 单测 **76 条**全绿；
- tippecanoe MBTiles 已生成（814 块，z12–19）。

## 2. 已完成

| 模块 | 状态 |
| --- | --- |
| CLI：doctor / plan / build / verify / config | ✅ |
| 几何：Mercator 等分、三态、A4/A0 页面 bbox、GCJ-02 | ✅ |
| 规划：两遍回填、日×格页序、交叉索引、微缩框 | ✅ |
| 底图：stub / osm_tiles(.de, hot) / amap_tiles(zh,en) / osm_full / vector | ✅ |
| 路线：高德步行园路 + 直线兜底 | ✅ |
| 排版：封面、概览、日概览、详图、索引、说明、A0 挂图（文案走 i18n） | ✅ |
| 双语：`--lang`、IR i18n 快照、书签 / PDF 元数据同步 | ✅ |
| 后处理：PyMuPDF 书签 + verify | ✅ |
| 配置：pydantic 模型、validate/show、快照进 IR | ✅ |
| 字体：A/B 两套角色，B 缺失自动回退 | ✅ |

## 3. 未完成（按优先级）

### P0-1 公交站图层

> 2026-12-08 补记：新盘已有 `SinoGDB-Transport-latest.gpkg`（`transport_point`）；
> A3/A0 已决定**关闭公交站**，A4 已接 7 个关键站（`tools/import_bus_stops.py`），
> 独立公交图层暂不做，若 30 秒测试出现「怎么坐车来」再重开。

- 数据：`SinoGDB-Transport` 的 `transport_point`，`transport='bus_stop'`，有中文 `name`；
- 半径参数：`config/layers_booklet.yaml` 的 `bus_stop.radius_m`（默认 500）；
- 渲染：MapLibre point + 本地文楷标签，或走 Typst POI 叠加（推荐后者，便于编号/避让）；
- 索引：`pois_auto.yaml` 增加 `kind: bus`，交叉索引自动分组。

验收：紫竹院南门、白石桥西等站点出现且中文正常。

### P0-2 英文矢量底图

- 现在英文版底图只有 `amap-en` 是真英文注记；OSM 栅格的地名随样式（中文/拼音）；
- 若要做全英文矢量版：SinoGDB 的 `name:en` 覆盖不全，需补一份 OSM/Wikidata 英文名映射，或在 MapLibre 里回退本地名。

### P1-1 B2：MBTiles/PMTiles 渲染

- 现有 `cache/tiles/zizhuyuan.mbtiles` 可直接用 `tileserver-gl` 或自写 tile 服务；
- MapLibre style 的 `sources` 改成 `type: vector`，`tiles: ["http://.../{z}/{x}/{y}.pbf"]`；
- 与 B1 同 bbox 做像素对比，SSIM ≥ 0.995 才允许替换印刷底图。

### P1-2 SVG 导出

- `typst compile --format svg` 可出多页 SVG；
- 书签只对 PDF 生效，SVG 分支跳过 `postprocess`；
- SVG 底图仍是 300dpi 位图，文档里已注明。

### P1-3 M5 打印 + 30 秒测试

- A4 双面长边翻转、左侧平订；
- A0 普通纸 + 胶带；
- 10 条任务 ≥ 8 条通过。

## 4. 已知坑

1. **坐标系**：`vector` 用 WGS84；`amap` 用 GCJ-02。混用会整体偏 300–500m。
2. **字体**：`CangEr JinKai` / `JingHwa OldSong` 未安装，Typst 会 warning 并回退到文楷/Noto；装上即生效。
3. **字体子集**：LXGW 是 CID TrueType，个别阅读器对子集不友好；遇到方块优先换 Noto Serif 验证。
4. **OSM 瓦片字形与转写**：`osmfr` 样式不含 CJK，中文会变方块；`tile.openstreetmap.de` 内嵌 CJK 但用 osml10n 自动加拼音/英文，栅格无法开关。要纯中文用 `amap`、`vector` 或 `osm-hot`（HOT 标签稀）。
5. **高德授权**：`amap_tiles` 是个人使用；商用/分发需按高德条款授权。
6. **Node 依赖**：`tools/vector/node_modules` 不入库，换机器要重装。
7. **venv 体积**：约 500MB（含 geopandas/GDAL wheel），不要提交。
8. **gpkg 只读**：pyogrio 会 warning “WAL-enabled / read-only”，功能正常。
9. **高德缓存语言**：`cache/basemap/amaptiles/<lang>/z/x/y.png`；旧版把中英文瓦片放在同一扁平目录，升级后需把旧 `z/` 搬到 `zh_cn/`，否则英文版会复用中文瓦片。
10. **英文底图选择**：`amap-en` 才是真正的英文注记；OSM 栅格地名随样式，`--lang en` 只改文档文案，不改瓦片语言。
11. **HOT 缓存**：`osm-hot` 与 `osmfr` 同主机不同路径，缓存目录显式用 `cache/basemap/osm/hot/`；不要只按主机名建缓存。
12. **全细节瓦片**：`osm-full` 先跑 `python tools/osm_full/fetch_tiles.py --bbox …` 抽 Protomaps z11–15 到 `cache/osm_full/tiles`；底图几何来自 OpenFreeMap（z14 过缩放），标注来自 Protomaps z15。

## 5. 复现命令

```bash
# 环境
bash scripts/bootstrap.sh
uv pip install --python .venv/bin/python geopandas pyogrio shapely

# 中文册子 / 挂图
wayfolio build --paper a4 --basemap amap --route amap
wayfolio build --paper a4 --basemap osm --route amap          # OSM .de，无方块
wayfolio build --paper a0 --basemap osm --route amap

# 英文册子 / 挂图（amap-en = 英文瓦片；osm + --lang en = 英文文案 + OSM 地名）
wayfolio build --paper a4 --basemap amap-en --route amap
wayfolio build --paper a0 --basemap amap-en --route amap
wayfolio build --paper a0 --basemap osm --lang en --route amap
wayfolio build --paper a0 --basemap osm-hot --route amap      # 纯中文 OSM
python tools/osm_full/fetch_tiles.py --bbox 116.305,39.934,116.331,39.950
wayfolio build --paper a0 --basemap osm-full --route amap     # 全细节矢量中文
wayfolio build --paper a0 --basemap osm-full --labels all -o out/Beijing/Haidian/Zizhuyuan/a0/osm-full-all.pdf
wayfolio build --paper a0 --basemap osm --route amap --basemap-only   # 干净底图
python tools/build_basemap_book.py   # A4 15 页地图（去图例）+ 2 页详解图例
python tools/split_a0_basemap.py     # A0 底图 1:1 切 16 页 A4 分幅

# 矢量底图（WGS84）
wayfolio build --paper a4 --basemap vector --route amap

# 只出 IR / 校验
wayfolio plan --paper a4 --basemap amap --route amap --out cache/ir.json
wayfolio verify out/Beijing/Haidian/Zizhuyuan/a4/amap.pdf --ir cache/ir_a4_amap.json
wayfolio config validate
python -m unittest discover -s tests -t .
```

## 6. 文件地图

```
data/          places.yaml；Beijing/Haidian/Zizhuyuan/{place,trip}.yaml、boundary.geojson、pois_amap.yaml
config/        paper_a4/a0、style_paper(_b)、layers_booklet/poster、poi_layers、vector.yaml
themes/vector/ paper_ink、mediterranean_summer_plus、midnight_blue
assets/amap-icons/ 白圆底 FA6 徽章（manifest.yaml + README）
src/wayfolio/  cli、grid、crs、planner、i18n、ir、models、routing、
               basemap/{osm_tiles,osm_full,amap_tiles,vector,stub}
typst/         main.typ（册子）、poster.typ（挂图）、lib.typ
tools/vector/  export.py、render-one.cjs、render.html、gen-glyphs.mjs、osm_full/
tools/osm_full/ fetch_tiles.py（Protomaps bbox 抽取）
docs/          plan.md、config-spec.md、handover.md、archive/
out/           zizhuyuan_{a4,a0}_{amap,amap-en,osm,vector}.pdf；
               OSM 英文文案版为 zizhuyuan_a0_osm_en.pdf
```

## 7. 建议的下一步

1. 加 `bus_stop`；
2. 英文矢量底图（`name:en` 映射）；
3. B2 + SSIM；
4. SVG；
5. 打印 + 30 秒测试。
