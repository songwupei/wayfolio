# 途册 Wayfolio

把公园与行程**编译**成一本 A4 全彩双面册子，外加一张 A3/A0 全局挂图。

> Maps, compiled into a book.

- **中文名**：途册　**英文/代号**：Wayfolio　**CLI / 包名**：`wayfolio`
- 定位：不是地图平台，不是导航 App。纸质手册的优势是空间关系始终可见，所有设计围绕这一点。

## 安装（公开 alpha）

已发布到 PyPI（预发布，需要 `--pre`）。当前版本：**`0.2.0a1`**（2026-12-08）：

```bash
pip install --pre wayfolio
# 编辑器
pip install --pre "wayfolio[editor]"
# 编辑器 + vector 底图
pip install --pre "wayfolio[editor,vector]"
wayfolio --version
```

源码安装：`git clone https://codeberg.org/songwupei/wayfolio.git`，再跑
`bash scripts/bootstrap.sh`。公开仓只带合成 demo；真实地点数据在私有
`wayfolio-data` 工作区，不随公开仓分发。

> 0.2.0a1 新增：挂图默认 A3、`build-set` 批量构建、英文作品集、survey 分层、
> 多地点 manifest v2。详见 [CHANGELOG](https://codeberg.org/songwupei/wayfolio/src/branch/main/CHANGELOG.md)。

创建示例工作区并直接出一张 A3：

```bash
wayfolio init my-map
wayfolio --root my-map demo --basemap osm
# 或离线 stub
wayfolio --root my-map demo --basemap stub
```

![紫竹院公园 A3 示例](https://codeberg.org/songwupei/wayfolio/raw/branch/main/docs/images/zizhuyuan-demo.jpg)

> 公开示例使用紫竹院公园位置 + 示意边界/手工 POI；真实 Amap/SinoGDB 数据不随包发布。

编辑器是可选依赖：

```bash
wayfolio --root my-map editor --place demo/park --paper a3 --basemap osm
```

公开包只带**合成示例数据**；紫竹院/莲花池等真实数据、SinoGDB GPKG、高德 POI
放在独立的 `wayfolio-data` 工作区，不随包分发。细节见
[docs/public-release.md](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/public-release.md)。

## 当前状态

**0.2.0a1（2026-12-08）**：挂图默认 A3，新增 `build-set` 批量构建、英文作品集、
survey 分层与多地点 manifest v2。`wayfolio build` 默认出 **16 页** A4 册子
（单日行程）；挂图用 `--paper a3`（脚本默认）或 `--paper a0`，自动写书签并跑 verify。

- 文案全部随 IR 的 `meta.i18n` 快照走，Typst 只管版式，换语言不改模板；
- 中文底图三种都不再有方块：高德中文瓦片、OSM `tile.openstreetmap.de`（内嵌 CJK）、自绘矢量；
- 英文版：`--lang en` 配 `amap-en`（真正英文注记）或 OSM（地名随 OSM 样式）；
- OSM 另有 `osm-hot` 纯中文样式（无拼音，但标签更稀）；
- 新增 `osm-full` 全细节矢量中文底图：OpenFreeMap 底图 + Protomaps z15 标注，无拼音，已出 A4/A0；`--labels all` 可把 1–3 级 POI 全上图（测试版）；
- `--basemap-only` 出满版干净底图：无网格 / POI / 路线 / 图例，文件名加 `_basemap`；
- POI 叠加改为“圆点 + 编号”，无纸色标签框；名字查交叉索引（A0 暂未放索引）；
- A0 挂图加入 Day 1 / Day 2 园路（实线 / 虚线），`--labels all` 时 12 个 POI 全上；
- 实地调查按 `surveys/` 分层：一次调查一个文件，`place.yaml` 为金标准，构建时自动合并候选；
- 英文作品集：`portfolio-en-a3` / `portfolio-en-a4` 两个 edition，英文标题/图例/地铁/POI/索引，底图保留中文路名作视觉层；
- `wayfolio build-set` 按 `config/editions.yaml` 一次出多底图/多 DPI，并写 `build-report.yaml`；`out/manifest.yaml` 升级为多地点 v2 索引，单地点明细在 `out/<Place>/manifest.yaml`；
- A4 册子接入 500m 内关键公交站（`tools/import_bus_stops.py`）；A3/A0 按显示决策关闭公交；
- SinoGDB 数据切到 2026.11.02 版（新盘路径与图层名），五园 A3/A0/A4 已重出；
- 单测 **173 条**；配置层（paper/style/layers）与图层开关已接入 Typst。

依赖目录（`.venv` 约 500MB）不进仓库也不建议同步，首次用 `bash scripts/bootstrap.sh` 重建。

下一步：打印与 30 秒测试（M5）、英文打印分发、SVG 导出、第二次实地调查。

## 产物

> 下表是作者本地紫竹院全量工作区的示例；公开 demo 的产物在 `out/Demo/Park/...`，
> 文件名与目录规则相同。

| 文件 | 内容 | 用途 |
| --- | --- | --- |
| `out/Beijing/Haidian/Zizhuyuan/a3/vector_en_paper_ink_300dpi.pdf` | A3 英文作品集，paper_ink + 完整标题卡 | 屏幕/作品集 |
| `out/Beijing/Haidian/Zizhuyuan/a4/vector_en_paper_ink.pdf` | A4 英文作品集，paper_ink | 屏幕/作品集 |
| `out/Beijing/Haidian/Zizhuyuan/a4/amap.pdf` | A4 册子，高德中文瓦片 | 中文地名打印版 |
| `out/Beijing/Haidian/Zizhuyuan/a4/amap-en.pdf` | A4 册子，高德英文瓦片 + 英文文案 | 英文版 |
| `out/Beijing/Haidian/Zizhuyuan/a4/osm.pdf` | A4 册子，OSM `.de` 底图 | 中文文案，OSM 底图 |
| `out/Beijing/Haidian/Zizhuyuan/a4/vector.pdf` | A4 册子，自绘矢量 | 中文版，不依赖第三方瓦片 |
| `out/Beijing/Haidian/Zizhuyuan/a4/vector_mediterranean_summer_plus.pdf` | A4 册子，vector + Mediterranean 主题 | 主题样张 |
| `out/Beijing/Haidian/Zizhuyuan/a4/vector_midnight_blue.pdf` | A4 册子，vector + Midnight 主题 | 深色样张 |
| `out/Beijing/Haidian/Zizhuyuan/a4/vector_mediterranean_summer_plus_300dpi.pdf` | A4 vector，300dpi | 印刷清晰度样张 |
| `out/Beijing/Haidian/Zizhuyuan/a0/amap.pdf` | A0 挂图，高德中文 | 中文挂图 |
| `out/Beijing/Haidian/Zizhuyuan/a0/amap-en.pdf` | A0 挂图，高德英文 + 英文文案 | 英文挂图 |
| `out/Beijing/Haidian/Zizhuyuan/a0/osm.pdf` | A0 挂图，OSM `.de` | 中文挂图 |
| `out/Beijing/Haidian/Zizhuyuan/a0/osm_en.pdf` | A0 挂图，OSM `.de` + 英文文案 | 英文文案挂图（地名随 OSM） |
| `out/Beijing/Haidian/Zizhuyuan/a4/osm-full.pdf` | A4 册子，全细节矢量中文底图 | 中文无拼音，z15 标注 |
| `out/Beijing/Haidian/Zizhuyuan/a0/osm-full.pdf` | A0 挂图，全细节矢量中文底图 | 中文无拼音，z15 标注 |
| `out/Beijing/Haidian/Zizhuyuan/a0/osm-full-all.pdf` | A0 全标签测试版 | `--labels all`，12 个 POI 全上 |
| `out/Beijing/Haidian/Zizhuyuan/a0/vector.pdf` | A0 挂图，vector + 白圆底 POI 徽章 | 全部 POI + 两日路线 |
| `out/Beijing/Haidian/Zizhuyuan/a0/vector_paper_ink.pdf` | A0 vector，纸墨主题 | 主题样张 |
| `out/Beijing/Haidian/Zizhuyuan/a0/vector_mediterranean_summer_plus.pdf` | A0 vector，Mediterranean 主题 | 主题样张 |
| `out/Beijing/Haidian/Zizhuyuan/a0/vector_midnight_blue.pdf` | A0 vector，Midnight 主题 | 深色样张 |
| `out/Beijing/Haidian/Zizhuyuan/a0/vector_300dpi.pdf` | A0 vector，分块 300dpi | 印刷清晰度样张 |

### 英文作品集

屏幕/PDF 用的英文版，走 `paper_ink` 主题；底图路名保留中文作为视觉层，英文只覆盖
导航要素（标题、图例、地铁、POI、索引）。**不是**印刷分发版——那需要逐条译路名并解决
`amap-en` 的授权/DPI 问题。

```bash
./run.sh portfolio-en-a3     # A3 单页，300dpi，完整标题卡
./run.sh portfolio-en-a4     # A4 册子，150dpi，16 页
```

| 产物 | 内容 |
| --- | --- |
| `out/.../a3/vector_en_paper_ink_300dpi.pdf` | `WAYFOLIO · PARK ATLAS` / `Zizhuyuan` / `Park · Beijing`，英文图例、门名、地铁 `Line N` |
| `out/.../a4/vector_en_paper_ink.pdf` | 英文封面、Global Overview、POI Index（Entrances / Sights / Boat Docks…） |

对应 `config/editions.yaml`：

```yaml
portfolio-en-a3:
  paper: a3
  items:
    - {basemap: vector, dpi: 300, theme: paper_ink, lang: en, poster_title: full, required: true}
portfolio-en-a4:
  paper: a4
  items:
    - {basemap: vector, dpi: 150, theme: paper_ink, lang: en, required: true}
```

英文文案由 `wayfolio.localize` 生成；数据侧可用 `name_en` / `label_en` / `text_en` 逐条覆盖。
`verify` 与普通产物相同。

### 满版底图 / 数据底图

| 文件 | 底图 |
| --- | --- |
| `out/Beijing/Haidian/Zizhuyuan/a0/basemap/osm_basemap.pdf` | OSM `.de`，中文 + 拼音 |
| `out/Beijing/Haidian/Zizhuyuan/a0/basemap/osm-full_basemap.pdf` | 全细节矢量中文 |
| `out/Beijing/Haidian/Zizhuyuan/a0/basemap/amap_basemap.pdf` | 高德中文 |
| `out/Beijing/Haidian/Zizhuyuan/a0/basemap/amap-en_basemap.pdf` | 高德英文 |
| `out/Beijing/Haidian/Zizhuyuan/a0/basemap/vector_basemap.pdf` | 数据版：SinoGDB 自绘 + 全部 POI + 两日路线（无标题/网格/图例） |

> 完整索引见 `out/README.md`；`out/manifest.yaml` 是多地点索引，单地点明细在 `out/<Place>/manifest.yaml`（edition 报告优先，历史产物按文件名推断）。

## 流程

```
park.yaml + trip.yaml
  → 按底图坐标系转换几何（WGS84 / GCJ-02）
  → 网格归属、页序与园路路线（Python）
  → 文案与语言（zh / en，随 IR 落成 i18n 快照）
  → 底图获取与缓存（OSM `.de` 瓦片 / 高德瓦片 / 自绘矢量）
  → IR (JSON)
  → Typst 编译（A4 册子 / A3、A0 挂图）
  → PyMuPDF 注入书签
  → 打印 → 30 秒任务测试
```

- 场景：紫竹院公园 · 两天 · 3×3 网格 · 手写 YAML
- 页面：封面 / 全局概览 / 日概览 / 分页详图 / 交叉索引表 / 使用说明章
- 验收：`wayfolio verify` 全绿；A4 打印装订后 30 秒任务测试 ≥ 8/10；A0 一米外读清网格号

## 打印规格

| 输出 | 纸 | 打印 | 装订 / 后处理 |
| --- | --- | --- | --- |
| A4 册子 | 普通 A4 | 双面、长边翻转、实际大小（100%） | 左侧平订（订书/打孔），内侧 22mm |
| A3 挂图（默认） | 普通 A3 | 单面、实际大小 | 四边留 15mm，可直接装框/上墙 |
| A0 挂图 | 普通打印纸，外印 | 单面、实际大小 | 四边留 25mm，贴透明胶带防水；高德参考版只屏幕看 |

## 快速开始

> 以下命令面向全量开发工作区（含私有 `data/Beijing`）；只装了 PyPI 包的用户
> 用上面的 `init` / `demo` 即可。

```bash
bash scripts/bootstrap.sh          # 建 .venv、装依赖、跑 doctor
source .venv/bin/activate
wayfolio --help

# 默认：A3 四件套（vector/osm/amap 150 + vector 300）
./run.sh
# A0 / A4 三版、A3 印刷版
./run.sh a0
./run.sh a4
./run.sh print
# 英文作品集（paper_ink + 英文标题/图例/POI）
./run.sh portfolio-en-a3
./run.sh portfolio-en-a4

# 单版构建（底层入口）
bash scripts/build_one.sh
bash scripts/build_one.sh a4 mediterranean_summer_plus 300
bash scripts/build_one.sh a0 midnight_blue 150
wayfolio doctor --network          # 需要先 source 高德 key
python -m unittest discover -s tests -t .   # 173 条单测
PLACE=beijing/haidian/zizhuyuan
wayfolio build --paper a4 --basemap amap --route amap --place $PLACE       # 中文版
wayfolio build --paper a4 --basemap amap-en --route amap --place $PLACE     # 英文版（英文底图 + 英文文案）
wayfolio build --paper a4 --basemap osm --lang en --route amap --place $PLACE  # OSM 底图 + 英文文案
wayfolio build --paper a0 --basemap osm --lang en --route amap --place $PLACE  # 英文文案挂图
wayfolio build --paper a0 --basemap osm-hot --route amap --place $PLACE        # 纯中文 OSM（无拼音）
wayfolio build --paper a0 --basemap osm-full --route amap --place $PLACE       # 全细节矢量中文
wayfolio build --paper a0 --basemap osm-full --labels all --place $PLACE        # 全部 POI 标签
wayfolio build --paper a0 --basemap osm --route amap --basemap-only --place $PLACE  # 满版干净底图
wayfolio build --paper a0 --basemap vector --route amap --place $PLACE --theme midnight_blue  # vector 主题
wayfolio build --paper a0 --basemap vector --route amap --place $PLACE --poster-title compact  # 挂图紧凑标题卡（默认）
wayfolio build --paper a0 --basemap vector --route amap --place $PLACE --poster-title full     # 完整标题卡
wayfolio build --paper a4 --basemap vector --route amap --place $PLACE --draft                  # 草稿：DRAFT 水印
wayfolio build --paper a3 --basemap vector --route amap --place $PLACE --theme midnight_blue --icon-style ring  # 深色 ring 图标
wayfolio source pack --region beijing-west    # 接一次硬盘，切项目内矢量源包
wayfolio source status                        # 看源包代/体积/源状态
wayfolio cache status                         # 看底图渲染缓存
wayfolio cache prune --max-gb 1.5             # dry-run；确认后加 --yes
python tools/build_basemap_book.py                                  # A4 地图册（去图例）+ 详解图例
python tools/split_a0_basemap.py                                    # A0 底图 1:1 切成 A4 分幅
typst compile typst/sample.typ out/sample.pdf
```

更多命令：

```bash
wayfolio plan --paper a4 --basemap osm --place beijing/haidian/zizhuyuan \
  --out cache/ir_a4_osm.json
wayfolio verify out/Beijing/Haidian/Zizhuyuan/a4/osm.pdf --ir cache/ir_a4_osm.json
wayfolio build --paper a0 --basemap amap --route straight   # 没有高德 key 时直线兜底
```

## 矢量源数据缓存

`--basemap vector` 的 roads / landuse / water / building 来自外部 SinoGDB GPKG。接一次硬盘后运行：

```bash
wayfolio source pack --region beijing-west
wayfolio source check
```

它会把北京西 60km² 切成约 4MB 的 FlatGeobuf 区域包，放到 `cache/sources/`；之后同一区域的地点、A3/A0、所有主题都读这份包，不再碰 `/mnt`。没有包时 `auto` 模式回退读 GPKG 并警告；`source.mode: pack` 可强制离线。细节见 [docs/source-cache.md](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/source-cache.md)。

## 版式编辑器（实验）

A3 挂图的拖拽编辑器：调位置、宽度、文案、字号、页脚/出处，写回 `layout.yaml` / `card.yaml` / `footer.yaml`。只在本地跑，不影响正式出图。

```bash
uv pip install --python .venv/bin/python -e ".[editor]"
.venv/bin/python -m wayfolio editor --place beijing/haidian/zizhuyuan --paper a3
# 浏览器打开 http://127.0.0.1:8765/
```

- 预览用常驻 `typst watch`，松手后约 1–3s 出新图；点“保存到 YAML”才动仓库文件。
- 支持 A3 / A0，地点/纸型可在编辑器里直接切换（单服务多会话）；配色面板会重建矢量底图（约 10–30s），保存到地点级 `theme_override.yaml`；顶部“导出正式 PDF”直接跑 `build_one.sh` 并 verify；图例可切换分类/线路显隐和标题；支持撤销/重做、5mm 吸附、方向键 0.5/5mm 微调；card/图例可四边/四角缩放，宽高支持 auto，溢出可选 reflow/shrink/clip，图例按实际 cell 宽度自动等宽列数；编辑器四页签（版式/标签/图层/主题），每个主题独立 palette/display/图例隐藏 profile；图层面板控制 POI 分类/等级、地铁线路/站点、网格/边界；编辑器 UI 已按高密度工具重做（纸色/墨绿/金色、响应式侧栏抽屉）；标签模式支持水系/区域标签拖动、POI 名称偏移、道路名/地铁线手动沿线、单标签恢复自动、按类型批量显隐（重新应用底图）；`tools/visual_check.py` 做 PDF 视觉回归。
- 设计稿与里程碑：[docs/layout-editor.md](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/layout-editor.md)

## 环境

| 依赖 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.12.15（bootstrap 默认） | 3.14 也可用；3.15 偏新，未测 |
| Typst | 0.15.1 | 排版后端，要求 ≥ 0.13 |
| 字体 | Noto Serif / Sans CJK SC | OFL；`doctor` 会检查 |
| 高德 key | `AMAP_API_KEY_S` | 本机在 `~/.config/bashrc/custom/.secrets.env`，不入库 |
| OSM 瓦片 | `tile.openstreetmap.de` / HOT | `.de` 带拼音与英文（osml10n 转写）；`osm-hot` 纯中文、标签较稀；两者都内嵌 CJK |
| 全细节矢量 | Protomaps z15 + OpenFreeMap | 中文 `name` 标注、无拼音；瓦片需先抽到 `cache/osm_full/tiles` |
| 高德瓦片 | `webrd0x.is.autonavi.com` | `lang=zh_cn` / `lang=en` 两套注记；缓存按语言分目录 |
| 视觉风格 | `config/style_default.yaml` | 纸墨配色、LXGW Neo ZhiSong 标题、底图降饱和 |

> 本机 PyPI 直连超时，装依赖走清华镜像；`uv` 用 `UV_CACHE_DIR` 指到仓库内，避免只读缓存目录。

## 目录

```
docs/plan.md        主方案（决策、架构、里程碑、风险）
docs/config-spec.md 配置规范（图层、纸张、字体、矢量底图）
docs/source-cache.md 矢量源数据区域包（FlatGeobuf、刷新、断盘回退）
docs/cache-prune.md  渲染缓存 manifest 与安全清理
docs/visual-regression.md 视觉回归基线与对比命令
docs/public-release.md 公开包边界、安装与发布状态
docs/icon-themes.md  POI 图标主题化（badge / ring / 金色 glyph）
docs/legend-controls.md 图例逐项显隐与空组收起
docs/surveys.md     实地调查档案（surveys/、候选合并、编号冻结）
docs/archive/       立项前的两份原始输入（原样归档）
scripts/bootstrap.sh 重建本地环境
data/places.yaml    地点注册表（国家/省/市/公园 → 数据目录）
data/Beijing/Haidian/Zizhuyuan/
                    place.yaml / trip.yaml / boundary.geojson
                    surveys/*.yaml（实地调查候选）/ reference/（牌面证据）
                    pois_amap.yaml / display.yaml / card.yaml / footer.yaml
config/             样式 / 纸张 / 图层 / 主题等全局配置
themes/vector/      vector 主题 JSON
assets/amap-icons/  AMap 风白圆底徽章 + manifest + README
src/wayfolio/       cli.py build_set.py manifest.py survey.py localize.py + grid/crs/models/planner/i18n/style + basemap/
typst/              main.typ + lib.typ（A4 册子）；poster.typ / poster_a3.typ（挂图）
tests/              单测（M1 起）
```

## 文档

- [项目方案 v0.3](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/plan.md) —— 先看这个
- [原始需求：MVP / TODO / 大方案](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/archive/2026-11-22-mvp-spec.txt)
- [原始命名评估](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/archive/2026-11-22-naming.txt)
- [配置规范（图层/纸张/字体/矢量底图）](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/config-spec.md)
- [交接与补写（未完成项、已知坑、复现命令）](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/handover.md)
- [Edition 批量构建](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/build-editions.md)
- [实地调查档案（surveys/）](https://codeberg.org/songwupei/wayfolio/src/branch/main/docs/surveys.md)
- [变更日志](https://codeberg.org/songwupei/wayfolio/src/branch/main/CHANGELOG.md)

## 命名

「途册」= 途（行程、路线）+ 册（册页、索引）。PyPI 包名 `wayfolio` 已发布；
GitHub/Codeberg 组织名为 `songwupei`；`wayfolio.*` 域名与商标尚未处理。

## 许可证

代码 MIT，文档 CC BY 4.0。底图数据版权归各 provider（OpenStreetMap contributors / 高德），打印件须保留 attribution。

## 设计 skill

`.agents/skills/design-ux/` 是可复用的设计与 UX skill；复制到 `~/.dsh/skills/` 可跨项目使用。
