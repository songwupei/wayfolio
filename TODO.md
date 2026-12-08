# TODO

紫竹院公园 A0/A4 出图待办。更新：2026-12-08。

## 0.2.0a1 发布（2026-12-08）

- [x] 版本号升到 `0.2.0a1`（`pyproject.toml` + `src/wayfolio/__init__.py`）
- [x] `CHANGELOG.md` / README / `docs/public-release.md` / `docs/release-notes/0.2.0a1.md`
- [x] 173 条单测
- [x] `python -m build` + `twine check`
- [x] 干净 venv 装 wheel，跑 `init` / `stub` / `osm` 冒烟
- [x] 推 GitHub `main` + tag `v0.2.0a1`，Codeberg 同步
- [x] GitHub Release / Codeberg Release `v0.2.0a1`（prerelease）
- [x] PyPI 上传 `0.2.0a1`（本次 twine token；`publish.yml` 因 publisher 未配失败）
- [x] 从 PyPI 重装 `0.2.0a1` 冒烟，回写发布文档
- [x] `publish.yml` 加 `skip-existing: true`（2026-12-08 复测仍 invalid-publisher）
- [ ] 补配 PyPI Trusted Publisher，下次发布恢复 `publish.yml` 自动上传

## 版式编辑器（`feat/layout-editor`，待验收）

已完成：M0 预览 spike、M1 拖拽/文案/保存、M2 配色 + A0。

待办：

- [x] **Web 验收**：A3/A0 加载、拖拽、文案、配色、UI 保存均已验收（2026-11-26）。
  - A3：<http://127.0.0.1:8765/>
  - A0：<http://127.0.0.1:8766/>
  - 试：拖卡片/图例/页脚/出处；改标题文案/字号；改配色后点“应用配色”；点“保存到 YAML”后看 `git diff`。
- [x] **保存链路端到端测试**：卡片文案写入 `card.yaml`、配色写入 `theme_override.yaml`，均通过 API 验证；`make_ir` 能读回配色。
- [x] **合并前检查**：84 条单测、`config validate`、A3/A0 `verify` 通过；`git diff` 待合并前再审一次。
- [x] 合并 `feat/layout-editor` → `main`（2026-11-26，merge `1de5d93`）。
- [x] 配色重建（2026-11-27 结论）：源包把 GPKG 读取从构建里拿掉后，换主题主要剩 MapLibre 渲染约 5–12s；A3 预览 110dpi 的栅格化只占 ~0.2s，降到 90dpi 收益很小，暂不降。
- [x] 盒模型（2026-11-27 结论）：当前 PDF 文本启发式在 A0/A3 拖拽/缩放中已稳定；换 Typst metadata 需要改两套模板并引入 `typst query`，本轮不做，保留启发式。
- [x] watch 自动重启：进程死亡时 `ensure_alive()` 用当前 IR 重拉；多会话/错误诊断仍待。
- [x] 视觉回归基线（2026-11-27）：`tools/visual_check.py` + `out/regression/baseline/` 工作流；已建紫竹院 A3/A0、莲花池 A3 基线并自比对 `mean_diff=0.000`。见 `docs/visual-regression.md`。

服务命令：

```bash
# A3
.venv/bin/python -m wayfolio editor --no-browser --port 8765 --paper a3
# A0
.venv/bin/python -m wayfolio editor --no-browser --port 8766 --paper a0
```

## 下一批功能（进行中）

- [x] 编辑器内“导出正式 PDF”（保存 → 构建 → verify → 显示产物路径；2026-11-26）。
- [x] 撤销/重做 + 方向键微调 + 5mm 吸附（2026-11-26）。
- [x] 图例内容编辑（标题、分类/线路/网格/边界显隐；2026-11-26）。
- [x] 纸型 / 地点切换（单服务多会话；2026-11-26）。
- [x] card / 图例四向缩放 Phase A：8 手柄、宽高 auto/固定、valign、图例自动列数、溢出警告（2026-11-26）。
- [x] 四向缩放 Phase B：`fit: shrink`（整体缩放）与 `clip`（2026-11-26）。
- [x] 四向缩放收尾：精确溢出检测（PDF 文本 bbox，2026-11-26）。
- [x] 盒模型保持 PDF 启发式；视觉回归基线见 `docs/visual-regression.md`（2026-11-27）。
- [x] 标签编辑器 L0：覆盖数据 + MapLibre 应用（2026-11-26）。
- [x] 标签编辑器 L1：水系/区域标签拖动 + 应用/保存（2026-11-26）。
- [x] 标签编辑器 L2：POI 名称偏移（2026-11-26）。
- [x] 标签编辑器 L3：道路名 manual 沿线（2026-11-26）。
- [x] 标签编辑器 L4 主体：地铁手动沿线、恢复自动、类型筛选（2026-11-26）。
- [x] 标签编辑器 L4 收尾：按类型批量显隐、`tools/visual_check.py` 视觉回归（2026-11-26）。

## 2026-11-26 已完成

- [x] 标题卡/页脚拆为 `card.yaml` + `footer.yaml`；`display.<paper>.card` 取代 `poster`
- [x] card 增加 `width_mm` / `padding_mm` / `gap`，A3 标题卡移到左上
- [x] A0/A3 重出，`verify` 全部通过

## 2026-11-25 已完成

- [x] 图例从 `poster.yaml` 拆到 `legend.yaml`
- [x] `layout.yaml`：标题/图例/页脚字号与字体 token
- [x] 标题卡 `anchor`/位置、图例 `anchor`/透明度
- [x] 地铁 auto 沿线标签；`transit_label.yaml` 独立配置
- [x] 南长河移到北侧主河道

## P0：出最终版前必须处理

- [x] **确认最终显示开关**（2026-11-27）
  - A0：`card: true`、`boundary: true`、`amap_pois/amap_labels: true`；`pois: false`（手绘 POI 在 poster 里只画 P 编号，A0 用高德文字更可读）；`trip: false`（等线路重做）；`grid/transit/legend: true`。
  - A3：`card: true`、`pois/boundary: false`、`grid: false`，保持干净总览。
  - A4：沿用 `amap_pois/amap_labels: true`、`pois/trip/boundary: false`；`a4.card` 对 A4 模板无效。
  - A0 已按上述开关重出并 `verify` 通过。

- [x] **最终确认公园边界**（2026-11-27 复核）
  - 结论：保留当前手描边界，不采用 archive 的 SinoGDB landuse 面；在 vector A0 上叠加复核，东侧未压到国家图书馆（边界东 116.318，图书馆在更东），南侧红线在紫竹院路北侧，未见明显越界。仍是近似边界，不是测绘边界。
  - 当前使用：`data/.../boundary.geojson`，手描近似边界，不是测绘边界。
  - 调参方式（以后仍可微调）：
    ```bash
    python tools/boundary_overlay.py
    # 改 boundary.geojson
    python tools/amap_labels.py inventory \
      --place beijing/haidian/zizhuyuan --zoom 18
    ```
  - 旧文件在 `archive/boundary_sinogdb_landuse.geojson`，**不要再用**。

- [x] **复核水系 label 落点**（2026-11-27）
  - [x] 南小湖 → tile `215774/99298`，px `100`，py `150`，已在水面。
  - [x] 北小湖 → 落点 `116.3147, 39.9410` 已在 SinoGDB water polygon 内（point-in-polygon 复核，2026-11-27）。
  - [x] 南长河 → 已移到北侧主河道 `116.3100, 39.9436`。
  - 文件：
    - 数据：`data/.../pois_amap.yaml` 的 `L-WATER-*`
    - 盘点：`cache/amap_labels/inventory_z18.csv`
    - 状态表：`data/.../review/water_labels.csv`

- [x] **万寿寺站已从 transit.yaml 移除**
  - 当前只保留 `国家图书馆` 站；generator 只取 place bbox 内站点。
  - `station-edge` 代码暂留，当前无图外站。

- [x] **重出正式 PDF**
  ```bash
  ./run.sh a0
  # 等价于：
  bash scripts/build_one.sh a0 mediterranean_summer_plus 150
  ```
  产物：
  ```text
  out/Beijing/Haidian/Zizhuyuan/a0/vector_mediterranean_summer_plus.pdf
  ```
  每次出图后确认：
  - `verify：全部通过`
  - `out/manifest.yaml` 已更新

## P0.5：A3 原生排版

- [x] `config/paper_a3.yaml`：420×297 横版，15mm 边距；
- [x] `grid.py` 增加 `A3` profile 和 `mode=poster`；
- [x] `_make_ir` / `_build_once` 按 `paper.mode` 选 poster 版式，不再写死 A0；
- [x] `typst/poster_a3.typ` 由 `tools/build_poster_a3.py` 从 `poster.typ` 生成；
- [x] `verify` 增加 A3 DPI 下限；
- [x] `display.yaml` 增加 `a3` 段；
- [x] A3 正式输出：
  ```text
  out/Beijing/Haidian/Zizhuyuan/a3/vector_mediterranean_summer_plus.pdf
  ```
- [x] **A3 图标/线宽放大**（`PaperProfile.visual_scale=1.35`）

- [x] **A3 视觉精调**（2026-11-27）
  - 标题卡 102.1mm / 54pt 保持；图例从 `y_mm: -15`（底板压到页边、底 297mm）改为 `x_mm: 15, y_mm: 0`，底边对齐版心底 282mm，不出血、不与页脚碰撞；
  - `extract_boxes` 复核：card `(45.3,19.0,102.1,34.2)`，legend `(30.0,232.6,71.9,49.4)`，无 overflow；
  - 300dpi 同时重出。
  - 改 `poster.typ` 后要重新运行：
    ```bash
    python tools/build_poster_a3.py
    bash scripts/build_one.sh a3 mediterranean_summer_plus 150
    ```
- [x] **A3 300dpi 样张**（2026-11-27）
  - `out/.../a3/vector_mediterranean_summer_plus_300dpi.pdf`，4606×3154 底图，`verify` 通过；
  - 修了产物命名：非 150dpi 自动加 `_300dpi`，不再覆盖 150dpi 正式版。

## P1：内容补全

- [x] **旅途线路重做（暂缓决策，2026-11-27）**
  - Zizhuyuan A0/A3 保持 `trip: false`，D1/D2 与路线默认关闭；A4 也保持关闭，等路线方案重做后再启用。
  - 莲花池 A4 已开轻量一日环湖路线做版式验证；不代表紫竹院路线已重做。

- [x] **第二轮注记：道路名**（2026-11-27 结论）
  - SinoGDB `roads.name` 自动沿线标注已覆盖候选：紫竹院路、中关村南大街、西三环北路、万寿寺路、紫竹院南路；SinoGDB 在该 bbox 没有“长河路”。
  - 再手动加 `feature_type: label` 会与自动标注重复；不添加，保留 `road_labels` 自动排版。

- [x] **第三轮：建筑/区域名**（2026-11-27 结论）
  - `紫竹院行宫` 已在高德 POI/注记里，A3/A0 已显示；国家图书馆、国图影院、万寿寺在公园页面 bbox 外，加进来会挤压图面，不添加。
  - `merge` 跳过 `current_id`/existing/done/skip 的行为已补单测。

- [x] **人工/视觉盘点剩余 tile**（2026-11-27 结论）
  - 已查看 `contact_01…06.png`：剩余文字主要是公园外的中国地质科学院、李四光纪念馆、北京舞蹈学院、国图小院餐厅、中海紫金苑等；加进 A0/A3 会挤压图面，不添加。
  - 公园内水系/区域 label（北小湖/南小湖/南长河/澄鲜湖）已落地并复核。

- [x] **清理过期文件**（2026-11-27）
  - `cache/amap_labels` 只保留当前 z18 inventory + contacts；无 z17/z19 残留。
  - `boundary.geojson` 是当前生效边界，**不移动**；`archive/boundary_sinogdb_landuse.geojson` 仅作对照保留。
  - 已清理本轮临时调参图/测试 PDF。

## P2：工程与文档

- [x] **补测试**（2026-11-27）
  - 新增 4 条：`feature_type: label` 字段/ID 唯一、`mergeable_rows` 跳过 `current_id`/existing/done/skip、boundary 有效闭合、`display.amap_labels` 覆盖。
  - 全量单测见本轮收尾。

- [x] **更新文档**（2026-11-27）
  - `data/.../README.md` 补 `run.sh` / 300dpi 用法、`review/water_labels.csv` 字段表、边界“当前生效、不要移动”说明。

- [x] **修正 `place.yaml` 顶部注释**（2026-11-27）
  - 顶部改为“44 个 POI 的 show_icon/show_label 当前均为 true；改成 false 可保留数据但不绘制”。

- [x] **可选：OCR/视觉预填**（2026-11-27 评估）
  - 系统 `tesseract` 只有 `eng/osd`，没有 `chi_sim`；装中文模型 + 人工校对不比直接看 contact sheet 快，本轮不做。
  - `inventory_z18.csv` + `contact_01…06.png` 保留，后续需要时再上 OCR。

## 已知限制

- 高德公开 Place API 不返回“北小湖/南小湖/南长河”这类地图注记；`keywords=北小湖` count 0。
- `amap_pois: false` 只对 `--basemap vector` 生效；`amap`/`osm` 瓦片上的字是烘死的。
- `boundary.geojson` 是近似边界，印刷前需在 A0 上目视确认。
- `out/` 目录目前产物较少（之前被清理过）；需要时用 `./run.sh` 或 `build_one.sh` 重出。

## 快速命令

```bash
# 默认 A3
./run.sh

# A0 / A4
./run.sh a0
./run.sh a4 mediterranean_summer_plus 150

# 调边界
python tools/boundary_overlay.py

# 盘点注记
python tools/amap_labels.py inventory \
  --place beijing/haidian/zizhuyuan --zoom 18

# 合并新 label
python tools/amap_labels.py merge \
  --csv cache/amap_labels/inventory_z18.csv \
  --place beijing/haidian/zizhuyuan
```

## 主题 / 图层 / 图例列数（2026-11-27）

- [x] 编辑器主题选择 + `theme_override.yaml` 持久化 + 切换清空手动色。
- [x] “网格格线 / 公园边界”联动地图（display 文档，即时）。
- [x] “POI 等级”联动真实 POI（`amap_poi_levels`，重建底图）。
- [x] 图例宽度自动列数上限改为条目数（6 类 POI 可一行）。

## 编辑器 UI 重做（2026-11-27）

- [x] 按 UI Design Brain / UI Skills / Frontend Design 原则重做 web/editor 视觉与响应式。
- [x] 侧栏卡片化、输入 focus ring、焦点可见、移动端抽屉、状态区 aria-live。

## 图例逐项显隐（2026-11-27）

- [x] `legend.title_show` + 分类/地铁 `title_show`，总标题/分组标题可单独隐藏。
- [x] 编辑器暴露 `levels.items` 逐项、分类/地铁标题文字、网格/边界文字。
- [x] 全部显示/全部隐藏；空组自动收起，全空时图例底板隐藏。
- [x] 图例与地图图层解耦：图例只看自身开关。

## 图例通用排版（2026-11-27）

- [x] 图例标题后 / 分组前独立间距：`legend.title_gap_mm`、`legend.group_gap_mm`，编辑器图例面板可调；`line_spacing` 仍为总倍率。

- [x] 地铁站图标移入 POI 图例；地铁图例只保留线路。
- [x] Typst 测量自动列数 + 等宽列；宽度 auto 用自然列宽。
- [x] 列数支持 auto / 手动整数；拖动宽度不再覆盖手动列数。

## 设计 skill（2026-11-27）

- [x] 新增 `.agents/skills/design-ux`：SKILL.md + 审计清单 + patterns + tokens + Wayfolio 案例。
- [x] 已复制到 `~/.dsh/skills/design-ux`，可跨项目复用（源版本在项目内）。

## 主题 profiles A1（2026-11-27）

- [x] `theme_override.yaml` v3：active + profiles（palette/display/legend_hidden）。
- [x] v1 兼容迁移；a3/a0 display 快照。
- [x] 切主题恢复该主题调整版本，不再清空。
- [x] 切主题后立即原子写 YAML。
- [x] A2：legend_hidden 自动隐藏/冲突检查（2026-11-27）。
- [x] A3：四页签 + 图层面板 + POI分类/等级/地铁线路/站点过滤（铁路待做，2026-11-27）。
- [x] A4：草稿导出与切换回滚加固（2026-11-27）：`--draft` 输出 `*_draft.pdf` 并加 DRAFT 水印；强制切换写 `pending_backup.yaml`。

## POI 图标主题化（2026-11-27）

- [x] 主题 JSON `icons`：badge/ring、fill/stroke/glyph、深色金色 + 餐饮 accent。
- [x] `tools/build_amap_icons.py --all-themes` 生成 3 主题 × badge/ring。
- [x] `VectorProvider` 按主题/风格选图标目录，`render-one.cjs` 回退全局。
- [x] `legend.yaml` 图标路径跟随主题；缓存 key 包含图标风格。
- [x] 编辑器主题面板“图标风格：跟随主题 / 圆形 / Ring”。
- [x] 单测覆盖 preset、目录、图例路径、profile 往返。
- [x] 站徽 `station-*` / `line-label-pill` 深色重着色，编辑器预览图例也走主题路径。

## 矢量源缓存（2026-11-27）

- [x] 源包方案定为 FlatGeobuf 区域包（放弃 0.02° GeoJSON 瓦片）。
- [x] `config/source_regions.yaml`：北京西 60km²，覆盖紫竹院/玲珑塔/莲花池。
- [x] `wayfolio source pack / status / check`；manifest 记录源 last_change 与 FGB sha256。
- [x] `VectorProvider` 优先读源包，`auto` 回退 GPKG，缓存 key 带 source_tag。
- [x] 保留 GPKG 要素顺序，源包与直接读 GPKG 的出图逐像素一致。
- [x] 合成 GPKG 单测 10 条；全量 120 条单测通过。
- [x] `cache/vector` 渲染缓存 manifest + `cache status/prune`（2026-11-27）。
- [x] 三个地点源包覆盖：紫竹院/玲珑塔/莲花池要素数与 GPKG 一致；紫竹院 A3/A0、玲珑塔 A3 整版通过。
- [x] 莲花池 `place.yaml` 首次接盘 + 源包整版离线验证（2026-11-27）：边界取自 SinoGDB 公园面，8 个手工 POI + 10 个高德 POI + 一日 trip；A3/A0/A4 `verify` 通过，A3 断盘构建通过。

## 新地点：玉渊潭 / 青年湖（2026-11-28）

- [x] 边界：SinoGDB `landuse_polygon` 中 `landuse=park` 面；玉渊潭 55 点、青年湖 26 点。
- [x] `place.yaml`：玉渊潭 3×2 网格 + 11 个 P POI；青年湖 2×2 网格 + 7 个 P POI。
- [x] 高德 POI：玉渊潭 76 个原始点，保留 32 个注记 + 5 个门名 label；青年湖 7 个点 + 4 个门名 label。
- [x] `trip.yaml`：玉渊潭一日环湖、青年湖半日环湖。
- [x] `transit.yaml`：玉渊潭 9/10/16 号线 + 玉渊潭东门站；青年湖 2/8 号线 + 安定门/安德里北街图外站。
- [x] 源包：新增 `beijing-central`（0.31 MB），青年湖不再回退外部 GPKG。
- [x] A3/A0/A4 出图并 `verify` 通过：玉渊潭 12 页 A4、青年湖 10 页 A4。
- [ ] 印刷前目视复核边界与门位（初版，非测绘数据）。

## 三底图 edition（2026-11-29）

- [x] `config/editions.yaml`：a3 四件套（vector/osm/amap 150 + vector 300）、a0/a4 三版、print-a3。
- [x] `wayfolio build-set`：按 edition 跑多底图，支持 `--only` / `--dry-run` / `--strict` / `--report`。
- [x] `run.sh` 改为 edition 入口；`single` 与旧 `a3 <theme> <dpi>` 写法保留。
- [x] `out/<Place>/<paper>/build-report-<edition>.yaml`：逐项耗时/页数/大小/verify/错误。
- [x] required（vector）失败返回非零；osm/amap 失败继续并汇总。
- [x] 单测 `tests/test_build_set.py`。
- [x] 五园 A3 四件套跑通：紫竹院 / 玲珑塔 / 玉渊潭 / 青年湖 / 莲花池，`build-report-a3.yaml` 均 4/4。
- [x] 实跑 A0/A4 三版并核对报告（2026-12-08）：A0 3/3、156.4s；A4 3/3、132.0s；6 个 PDF 页数/大小正常，`verify` 全过。
- [x] `out/manifest.yaml` 扩展为多地点/多 edition：全局索引 v2 + 每地点 `manifest.yaml`；报告优先、文件名兜底（2026-12-08，5 地点 37 个产物）。

## 调查档案分层 surveys/（2026-12-08）

- [x] `src/wayfolio/survey.py`：survey 读取、候选合并、25m 同名去重、level 降级、公开裁剪。
- [x] `load_park()` 自动合并同目录 `surveys/*.yaml`，构建期不再分配编号。
- [x] 数据迁移：`reference/2026-12-06_xiaodongmen.survey.yaml` → `surveys/`；
      `place.yaml` 的 26 条牌面补录（P50–P75）移出，构建期合并回 75 个 POI。
- [x] `tools/board_import.py` 改读 survey：`--apply` 冻结编号并回填 `labels[].poi`，`--check` 复核坐标/等级。
- [x] `tools/legend_map.py` 改读 survey 的 `legend` / `labels`，映射表写 `reference/<survey-id>/`。
- [x] 删除 `reference/2026-12-06_xiaodongmen_board/` 下被 survey 取代的 4 个旧文件与 `meta.yaml`。
- [x] `docs/surveys.md`：目录、字段、合并规则、编号生命周期、新增调查流程。
- [x] 单测 `tests/test_survey.py`（12 条）；全量 173 条单测通过。
- [x] stub 构建验证：A4 16 页，level 2 的 P50 上图，level 3 的 P75 默认不出现。
- [ ] 第二次实地调查时按 `docs/surveys.md` §6 走一遍，确认 `--apply` 回填注释不丢。

## 数据盘换代 SinoGDB 2026.11.02（2026-12-08）

- [x] 新盘布局 `/mnt/xinjiajuan/Data/SinoGDB/current`；旧 `SinoGDB-PackSet_gpkg_20260208` 路径全部替换。
- [x] `config/vector.yaml` 图层名同步新包：`roads` / `landuse_polygon` / `water_polygon` / `building`。
- [x] `source pack --refresh`：beijing-west 3.82 MB、beijing-central 0.30 MB；`source check` ok。
- [x] 紫竹院 A3/A0/A4 三套 edition 重出，10 个产物 verify 全过。
- [x] A4 B1 页 P28「祖师殿」标签改 `label_side: right`，与 P27 分离；A3/A0/A4 重出后目视确认。
- [x] A3/A0 关闭公交站（theme_override 的 `amap_poi_categories` 去掉 `bus`，与 display.yaml 对齐；A4 保留）。
- [x] 五园全部重出：紫竹院 A3/A0/A4；玲珑塔、玉渊潭、莲花池、青年湖 A3/A0/A4；16 份 edition 报告 ok/verify 全过。
- [x] A4 公交站：`tools/import_bus_stops.py` 从 `SinoGDB-Transport` 取 500m 内 18 个站名，
      去重后补 7 条关键站（万寿寺/中央民族大学/国家图书馆/白石桥东/白石桥西/紫竹桥/紫竹院北门）；
      紫竹院南门沿用高德条目。门口同名站 `label_hide: true`，只留图标；A3/A0 仍关闭公交。
- [ ] A3/A0 独立公交层（原 P0-1）：已明确关闭，暂不做；若 30 秒测试出现「怎么坐车来」再重开。


## 遗留项路线图（2026-12-08 讨论定稿）

### 已定

- **A4 公交站**：做，且只做 A4；A3/A0 关闭公交。实现见 `tools/import_bus_stops.py`，
  数据在私有 `pois_amap.yaml`（`BSTOP-01..07` + 原 `BV10000059`）。
- **A3/A0 公交独立层**：不做。公交解决「到园」，不解决「园内找路」；挂图不铺公交站。
- **B2（MBTiles/PMTiles）**：暂缓。B1 已能出 150/300dpi，当前无预览/并发痛点；
  `cache/tiles/zizhuyuan.mbtiles` 是旧数据，视为历史试验品，不要用于正式出图。
- **打印 + 30 秒测试**：暂缓（本机/人员条件不具备），放到能打印时再排。
- **第二次实地调查**：暂缓（需要下一次到园）；流程已就绪，见 `docs/surveys.md` §6。

### 待定

- **英文作品集**：已完成（2026-12-08）。A3 paper_ink 完整标题卡 + A4 paper_ink 册子，
  `portfolio-en-a3` / `portfolio-en-a4` 两个 edition；英文标题、图例、地铁线名、
  POI 名、索引分组全部走 `wayfolio.localize`，底图保留中文路名作为视觉层。
  产物：`vector_en_paper_ink_300dpi.pdf`、`vector_en_paper_ink.pdf`。
- **英文打印分发**：尚未做。需要逐条译路名/门名、解决 `amap-en` 授权与 DPI，
  属于「混合英文矢量」，2–3 天；等有外国游客印刷需求再开。
- **SVG 导出**：建议只做最小版（`--format svg`，跳过书签/verify DPI，注明底图仍是位图），
  定位为「Inkscape 改字/网页预览」，不做绘图仪级真矢量。等有明确使用场景再开工。
- **30 秒任务脚本**：当前 A4 是 16 页单日行程，原 10 条任务里有 4 条写 Day 2，已不适用；
  等打印条件具备时一起改成单日版。

### 英文作品集（2026-12-08 已完成）

- [x] `src/wayfolio/localize.py`：标题/副标题/品牌、图例分类、地铁线名/站名、索引分组的英文文案。
- [x] `VectorProvider(label_lang=...)`：底图 POI 用 `name_en`，地铁站用 `name_en`，线路名自动转 `Line N`。
- [x] `config/editions.yaml`：`portfolio-en-a3`（paper_ink 300dpi + full 标题卡）、
      `portfolio-en-a4`（paper_ink 150dpi）。
- [x] `run.sh portfolio-en-a3|portfolio-en-a4`；产物 `vector_en_paper_ink*.pdf`。
- [x] 英文 A3：WAYFOLIO · PARK ATLAS / Zizhuyuan / Park · Beijing / 英文图例与门名。
- [x] 英文 A4：16 页，封面/概览/索引分组均为英文，`verify` 通过。
- [x] 门名相同的公交站隐藏标签；餐饮长名在英文版隐藏标签，避免压线路。

### 优先级（能开工时）

| 顺序 | 事项 | 价值 | 成本 | 前置 |
|---|---|---|---|---|
| 1 | 打印 + 30 秒测试（含单日脚本） | 最高 | 1 天 + 打印 | 打印机/人员 |
| 2 | 第二次调查试点（一个门/8–12 点） | 高 | 1 天 | 下次到园 |
| 3 | 英文打印分发（作品集已做） | 中 | 2–3 天 | 印刷用途确认 |
| 4 | SVG 最小版 | 中 | 0.5–1 天 | 使用场景 |
| 5 | A4 公交站扩到全部站名 | 低 | 0.2 天 | 需要时 |
| 6 | PMTiles/B2 | 低 | 3–4 天 | 预览变慢时 |
