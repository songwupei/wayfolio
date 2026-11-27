# 版式编辑器（Layout Editor）设计稿

> 状态：**v0.4（M2 完成）**，2026-11-26。M0/M1/M2 均已落地，待合并与打磨。
> 关联：[配置规范](config-spec.md)、[交接](handover.md)、[项目方案](plan.md)、[TODO](../TODO.md)。

## 0. 决策记录（已确认，不再反复）

| # | 决定 | 日期 |
| --- | --- | --- |
| 1 | 范围包含：版式几何（位置/宽度/间距）+ 文案 + 字号 + 配色 | 2026-11-26 |
| 2 | 先 spike `typst.ts`；M0 结论：不采用，改用原生 `typst watch` 增量预览（实测约 0.3s） | 2026-11-26 |
| 3 | 首发只做 **A3 + 紫竹院**，A0/A4/多地点后续 | 2026-11-26 |
| 4 | 分支用短命 `feat/layout-editor`，M0/M1 尽早合回 `main` | 2026-11-26 |
| 5 | 最终 PDF 仍走 `./run.sh` / `wayfolio build`；编辑器只负责 YAML + 预览 | 2026-11-26 |
| 6 | 配色写回地点级 `data/<place>/theme_override.yaml`，不改共享主题 | 2026-11-26 |
| 7 | `footer` / `attribution` 的位置 token 与拖拽放进 M1 | 2026-11-26 |
| 8 | 字体下拉列出本机已安装字体，任选；校验 family 可用 | 2026-11-26 |
| 9 | 先收尾卡片间距改动，再开编辑器分支 | 2026-11-26 |
| 10 | M0 四项 spike 完成，预览/写回/盒模型均有数据，结论 GO | 2026-11-26 |

## 1. 目标与非目标

### 目标

- 在浏览器里拖拽标题卡、图例、页脚、出处，实时看到毫米读数和效果。
- 可视化编辑文案（标题/副标题/坐标/页脚/图例文字）、字号、字体、字距、配色。
- 所有修改写回现有 YAML/JSON 配置文件，**不是另一份布局数据**。
- 预览反馈够快：目标 < 2s；最差也能在 10s 内看到准确结果。
- 编辑器是可选依赖，不影响现有 CLI、CI 和出图链路。

### 非目标（本期不做）

- 不做通用设计工具（自由旋转、任意图层、画布缩放平移的完整实现）。
- 不在 HTML/CSS 里重新实现海报渲染；Typst 仍是唯一印刷渲染源。
- 不编辑地图几何、POI 坐标、路线（后续单独做注记编辑器）。
- 不做多人协作、云端存储。

## 2. 现状与约束

当前链路：

```text
place/*.yaml + layout.yaml + card.yaml + footer.yaml + theme.json
        │
        ▼
   planner → IR JSON ──► Typst ──► PDF ──► verify / manifest
        │                 ▲
        └── basemap.png ──┘
```

关键事实（写代码前必须先认）：

1. **卡片高度由 Typst 内容测量决定**，不是固定值。第一版拖拽只改位置、宽度、内外间距；高度只读。要自由调高，需要新增 `height_mm` + `valign` token。
2. **页脚/出处位置目前写死在模板里**（bottom-center / bottom-right），要拖它们，先给 `layout.yaml` 补 `footer` / `attribution` 的 `anchor + x_mm/y_mm`。
3. **`layout.yaml` 目前没有 pydantic 模型**，是裸 `dict`；编辑器需要一个强 schema 才能校验和自动生成面板。
4. **`wayfolio build` 没有 `--layout/--card/--footer` 覆盖参数**，但内部 `_build_once` 已经接受这些路径；编辑器应调用抽出来的 build service，而不是 shell。
5. **配色同时作用于底图与 Typst**。改色会改变矢量底图缓存 key，触发 MapLibre 重绘；预览会比改文字慢很多。
6. **版本差已消解**：本机 Typst 是 `0.15.1`；`typst.ts` v0.7.0 内置 `0.14.2`，M0 实测输出逐像素一致，但主链路决定改用原生 `typst watch`，不再引入 WASM。
7. **PyMuPDF 是 AGPL**。编辑器会重度用它做栅格化和盒子提取；长期分发要评估 `pypdfium2` 或商业授权。

## 3. 总体架构

```text
┌──────────────── 浏览器（web/editor） ────────────────┐
│  页面位图底图 + 可拖拽盒子（Moveable）                │
│  右侧面板：几何 / 文案 / 字号 / 配色 / 图层           │
└───────────────┬──────────────────────────────────────┘
                │ JSON API（localhost + token）
┌───────────────▼──────────────────────────────────────┐
│  FastAPI（src/wayfolio/editor）                       │
│  ├─ schema.py      pydantic 校验                      │
│  ├─ patch.py       ruamel.yaml 最小写回               │
│  ├─ preview.py     patch IR + rev → typst watch → PNG │
│  ├─ boxes.py       PDF / Typst metadata 取盒模型       │
│  └─ jobs.py        单 worker、按 rev 取消过期任务      │
└───────────────┬──────────────────────────────────────┘
                │ 进程内调用
┌───────────────▼──────────────────────────────────────┐
│  build service（从 cli.py 抽出）                       │
│  IR → Typst → PDF → 栅格化/取盒                        │
└──────────────────────────────────────────────────────┘
```

四条原则：

1. **YAML 是唯一真源**。UI 不保存第二份布局；服务端只接受 patch，校验后写回。
2. **Typst 是唯一渲染源**。预览和最终 PDF 用同一套模板；HTML 只画手柄和底图。
3. **锚点换算只在 Python 一处实现**。前端只做 mm ↔ px 和拖拽增量，避免又一套“盲猜”。
4. **保存显式化**。预览改 IR 副本；点“保存”才动仓库 YAML，保存前给 diff。

## 4. 编辑对象 → 文件映射

| 编辑动作 | 写回文件 | 具体路径 |
| --- | --- | --- |
| 卡片位置/宽度/内边距/间距 | `layout.yaml` | `papers.a3.card.*` |
| 卡片透明度 | `layout.yaml` | `papers.a3.card.opacity` |
| 卡片文案 | `card.yaml` | `card.title.text` 等 |
| 页脚文案 | `footer.yaml` | `footer.lines` |
| 图例文字/条目 | `legend.yaml` | `legend.*` |
| 字号/字体/字距 | `layout.yaml` | `papers.a3.*`、`fonts.*` |
| 图例位置/尺寸 | `layout.yaml` | `papers.a3.legend.*` |
| 页脚/出处位置 | `layout.yaml`（新增 token） | `papers.a3.footer/attribution.*` |
| 配色 | 新增 `data/<place>/theme_override.yaml` | `palette.*` |
| 图层开关 | `display.yaml`（M2） | `display.a3.*` |

### 配色写回方案（已确认：地点级）

新增地点级 `theme_override.yaml`，合并顺序：

```text
config/style_*.yaml palette
  → themes/vector/<theme>.json palette
  → data/<place>/theme_override.yaml palette
```

- 两份消费方都拿到合并后的 palette：Typst bundle 和 vector basemap。
- `Theme` 增加 `with_palette(overrides) -> Theme`；底图缓存 key 已包含颜色 hash，自动失效重绘。
- 不改共享主题文件，避免影响其他地点。

## 5. Schema 变更

### 5.1 新增 pydantic 模型

- `LayoutConfig`：`papers.{a0,a3,a4}`、`fonts`、`road_labels`。
- `CardLayout`：`anchor`、`x_mm`、`y_mm`、`width_mm`、`opacity`、`padding_mm`、`gap`，预留 `height_mm` / `valign`。
- `LegendLayout` / `FooterLayout` / `AttributionLayout`。
- `CardContent`、`FooterContent`、`LegendContent`。
- `ThemeOverride`：`version`、`palette`（14 个键，`#RRGGBB`）。

### 5.2 新增 token

```yaml
papers:
  a3:
    footer:
      anchor: bottom-center
      x_mm: 0
      y_mm: 5
      size_pt: 8.6
    attribution:
      anchor: bottom-right
      x_mm: 10
      y_mm: 18
      size_pt: 7.1
    card:
      height_mm: auto   # 先只支持 auto
      valign: top
```

### 5.3 版本与迁移

- `layout.yaml` 保持 `version: 1`；新增字段全部有默认值，旧文件不改也能跑。
- 真正删除/重命名 token 时才升 `version: 2`，配 `wayfolio config migrate`。

## 6. 写回规则

1. **保留注释**：用 `ruamel.yaml` round-trip 模式；先拿当前 `layout.yaml` 做 fixture 测注释、空行、缩进。
2. **最小 diff**：只改目标标量；保存前展示 `git diff --no-index` 风格的差异，确认后才写。
3. **原子写**：写临时文件 → `os.replace`；同时留一份 `.bak`（或依赖 git）。
4. **预览不落盘**：加载基础 IR，把 layout/card/footer/legend/字号 patch 进 `meta.config`，写到 `cache/editor/<session>/ir.json`；仓库 YAML 只有“保存”时才变。涉及 planner 的改动才走完整 build。
5. **校验前置**：pydantic + 业务校验（卡片在版心内、宽度 ≥ 内容宽、gap 不为负、颜色合法）；警告不阻止保存。
6. **撤销/重做**：客户端维护 patch 栈；服务端无状态，按 `base_rev` 拒绝过期请求。
7. **并发保护**：记录文件 hash；发现被外部编辑则提示“重新加载/覆盖”。

## 7. 预览与保真

### 7.1 分两级

- **拖拽中**：只移动卡片/图例的位图代理（从上一版 PDF 裁出的 PNG），零重编。
- **松手后**：走常驻 `typst watch`，只用 patch 后的 IR 重编，返回新 PDF/PNG 和盒模型；前端换底图。
  - 实测（2026-11-26，A3）：watch 重编 **108ms**，110dpi 栅格化约 **150ms**，端到端 **259–297ms**。
  - 冷启动一次性 Typst 编译约 **5.4s**；完整 build（含 planner/verify）约 **14s**，只用于最终出图。
- **调数值（字号/间距/文案）**：输入框失焦或回车触发，防抖 300ms。

### 7.2 预览引擎（M0 已定：原生 `typst watch`）

做法：

```text
cache/editor/preview.typ
  #let _rev = read("/cache/editor/rev.txt")
  #include "/typst/poster_a3.typ"

typst watch cache/editor/preview.typ /tmp/preview.pdf \
  --input ir_path=cache/editor/ir_preview.json --root .
```

- 编辑器加载一次基础 IR；layout/card/footer/legend/字号改动直接 patch `meta.config`，写临时 IR。
- 写 `rev.txt` 触发 watch；`typst watch` 不跟踪 `json()` 读的文件，必须靠 `read()` 这个依赖。
- 重编后用 PyMuPDF 栅格化 110dpi，连同盒模型一起回传。
- 会话结束/崩溃时回收 watch 进程；错误从 stderr 解析成诊断信息。

为什么不用 `typst.ts`：

- M0 实测 Node 端 `typst.ts@0.7.0`（Typst 0.14.2）编译 0.54s，输出与 native **逐像素一致**；能力没问题。
- 但浏览器还要加载约 7.6MB wasm + 4.4MB CJK 字体，且与 0.15.1 有版本差。
- 原生 watch 108ms 重编、端到端约 0.3s，版本完全一致，复杂度更低。
- `typst.ts` 保留为后备：如果 watch 进程在目标平台不稳定，再回到 WASM。

### 7.3 盒模型从哪来


- **MVP**：PyMuPDF 从 PDF 取矩形/文字块（卡片 fill rect、图例 rect、页脚文字 bbox）。今天已验证可以精确到 0.1mm。
- **目标**：Typst 里给每个覆盖层打 `metadata`，用 `typst query` 导出 `{id, x, y, w, h}`，不再靠图形启发式。

## 8. 交互规格（M1）

- **画布**：A3 页面等比铺满；半透明底图；盒子描边 + 四角/四边手柄。
- **拖动**：移动 `anchor` 对应的 `x_mm/y_mm`；实时显示“距版心左/右/上/下 xx.x mm”。
- **宽度**：拖左右边或面板输入；最小宽度 = 标题实测宽 + 左右 padding。
- **锚点**：面板可切换 `top-left/top-right/bottom-left/bottom-right`，切换时保持盒子不动、重算 offset。
- **吸附**：5mm 网格、版心边距、页面中线、其他盒子边；显示辅助线。
- **键盘**：方向键 0.5mm，Shift 5mm；Esc 取消当前拖动；Cmd/Ctrl+Z 撤销。
- **面板**：
  - 几何：anchor、x/y、width、padding、gap、opacity。
  - 文案：标题/副标题/坐标/品牌/说明、页脚两行。
  - 字号：各角色 size/weight/tracking；字体下拉用 `fc-list` 枚举本机字体，写入前校验 family 可用。
  - 配色：14 个色板 + hex；提示“配色会重绘底图，约 xx 秒”。
  - 图层：display 开关（M2）。
- **多纸型**：A3 先可用；A0 复用同一套；A4 禁用卡片。提供“从 A3 复制并缩放”按钮。
- **只读**：卡片高度、行内文字逐字位置、地图几何。
- **保存**：脏状态标记；保存弹 diff；可 revert；保存后自动重出正式 PDF（可选，默认不重出）。

## 9. API 草案

```text
GET  /api/state?place=...&paper=a3
     → {rev, files, schema, boxes, preview_png, build_status}

POST /api/preview
     {base_rev, patches:[{path:"/papers/a3/card/x_mm", value:25}]}
     → {rev, boxes, png_url, elapsed_ms, warnings}

POST /api/save
     {base_rev, patches:[...]}
     → {rev, diff, files_written}

GET  /api/page.png?rev=...
GET  /api/events            # SSE: queued/building/done/error
POST /api/reset
```

- `path` 用 JSON Pointer，避免 YAML 层级歧义。
- 422 返回 `{path, message}`，前端定位到具体输入框。
- 只监听 `127.0.0.1`，启动时生成一次性 token 放进 URL。

## 10. 代码改造清单

| 模块 | 动作 |
| --- | --- |
| `src/wayfolio/build.py`（新） | 从 `cli.py` 抽出 `BuildRequest` / `build_poster()`；CLI 和编辑器共用 |
| `src/wayfolio/config.py` | 增加 Layout/Card/Footer/Legend/ThemeOverride 模型 |
| `src/wayfolio/theme.py` | `with_palette()`；地点级 override 合并 |
| `src/wayfolio/editor/`（新） | server/api/schema/patch/preview/boxes/jobs |
| `web/editor/`（新） | 静态 HTML/CSS/ES modules + 本地 vendored Moveable |
| `typst/poster_a3.typ` | 抽出 `poster_parts.typ`（卡片/图例/页脚函数），供预览复用 |
| `typst/poster.typ` | 同上，A0 共用 |
| `pyproject.toml` | `[project.optional-dependencies] editor = [fastapi, uvicorn, ruamel.yaml, watchdog]` |
| `cli.py` | 新增 `wayfolio editor` 子命令；可选 `--layout/--card` 覆盖参数 |
| `tests/` | patch/注释保留、schema、锚点数学、API、golden 盒模型 |

## 11. 里程碑与验收

### M0：Spike（约 1 天）

- 开 `feat/layout-editor`。
- 三件事：`typst.ts` 编译同一模板；`ruamel.yaml` 保留注释；PyMuPDF 取 card/legend/footer 盒子。
- 产出 `docs/spikes/layout-editor-m0.md`（数据 + go/no-go）。
- 验收：能在静态页里拖动卡片位图代理，生成 patch，重编后卡片到新位置；`typst.ts` 有明确结论。

### M1：MVP（约 4–5 天）

- FastAPI + 单页 UI；A3 + 紫竹院。
- 卡片/图例：拖动、宽度、锚点、吸附、面板。
- `footer` / `attribution`：补 `anchor + x_mm/y_mm` token，并支持拖拽。
- 文案：card.yaml / footer.yaml 字段编辑。
- 字号：各角色 size/weight/tracking；本机字体下拉。
- 保存：diff、撤销、备份；预览不覆盖 `out/`。
- 验收：改完保存后 `./run.sh a3` 的结果与预览一致；YAML 只改目标行；单测全绿。

### M1.5：预览硬化（1–2 天）

- watch 进程生命周期：启动/回收/崩溃重启/stderr 诊断。
- 预览链路防抖、并发 rev、过期结果丢弃。
- 验收：连续拖动 20 次不泄漏进程；松手到新图 p95 < 1s。

### M2：配色与完整版式（约 3 天）

- 配色面板 + `theme_override.yaml` + 底图重绘提示。
- legend 文案/条目；display 开关。
- A0 适配。
- 验收：改色后底图与 Typst 一致；A0/A3 互不串 token。

### M3：打磨（约 1 周）

- 预设（按地点/纸型保存/套用）、多地点、视觉回归、文档、键盘可达性。
- 可选：POI/注记编辑器另立项目。

## 12. 测试计划

- **单测**：patch 只改目标标量、注释/空行保留；schema 边界；锚点换算（四种 anchor）；颜色校验。
- **golden**：固定 IR → 编译 A3 → 取盒子 → 断言 card 位置/宽度/高度误差 ≤ 0.1mm（标记 slow）。
- **API**：TestClient 覆盖 preview/save/422/过期 rev。
- **视觉回归**：同一 IR 出图，和基线 PDF 做 SSIM；改模板时手动更新基线。
- **E2E（可选）**：Playwright 拖卡片 → 保存 → 断言 YAML。

## 13. 风险与许可证

| 风险 | 应对 |
| --- | --- |
| 预览 watch 进程崩溃/卡死 | 自动重启 + 诊断回传；M0 已验证 108ms 重编 |
| typst.ts 落后一个 minor（0.14.2 vs 0.15.1） | 已实测像素一致；仅作后备，不接入主链路 |
| 浏览器加载 CJK 字体体积大 | 按需加载/子集化；先只加载标题与正文字体 |
| 改配色触发底图重绘，预览慢 | 提示进度；文字/字号改动不重绘底图 |
| ruamel 重排空行/引号 | 先做 fixture 测试；不行就只对标量做行级替换 |
| PyMuPDF AGPL | 长期换 `pypdfium2`（许可见其仓库）或商业授权；编辑器可先隔离 |
| Moveable 2024 后低维护 | 封装一层；必要时退回原生 pointer events |
| 范围蔓延成通用设计工具 | 锁定“版式 + 文案 + 字号 + 配色”；地图注记另立项 |

参考项目（2026-11-26 数据）：

| 项目 | 许可 | 用法 |
| --- | --- | --- |
| [Moveable](https://github.com/daybrush/moveable) | MIT | 直接引入拖拽/缩放/吸附 |
| [pdfme](https://github.com/pdfme/pdfme) | MIT | 抄设计器 UX / 面板 / 撤销，不 fork 渲染 |
| [Foliq](https://github.com/ROYIANS/foliq-print-template-designer) | MIT | 印刷模板设计器数据模型参考 |
| [Maputnik](https://github.com/maplibre/maputnik) | MIT | schema 面板 + 实时预览架构 |
| [typst.ts](https://github.com/Myriad-Dreamin/typst.ts) | Apache-2.0 | 浏览器编译 spike |
| [typst-web](https://github.com/ost-fh/typst-web) | MIT | typst.ts 最小集成示例 |
| [maptoposter](https://github.com/originalankur/maptoposter) | MIT | 主题/预设组织 |
| [eemeli/yaml](https://github.com/eemeli/yaml) | ISC | 若做前端 YAML 写回 |
| [Texpile](https://github.com/texpile/texpile) / [Oleafly](https://github.com/Oleafly/Oleafly) / [poster-design](https://github.com/palxiao/poster-design) / [prettymaps](https://github.com/marceloprates/prettymaps) | AGPL-3.0 | 只看，不拷代码 |

## 14. 分支与合并

```bash
git switch -c feat/layout-editor
# M0：spike + 文档，单独 PR
# M1：MVP + editor extra，单独 PR
```

- 编辑器默认不参与 build；`wayfolio editor` 才加载依赖。
- 每个里程碑合回 `main` 前跑：单测、`wayfolio config validate`、A3 出图 + verify。
- 如需长期 `dev`，每周从 `main` rebase，且里程碑必须回 main，避免模板/配置冲突。

## 15. 已确认的补充（2026-11-26）

1. **配色**：地点级 `theme_override.yaml`，合并顺序见 §4；底图与 Typst 共用。
2. **footer/attribution**：M1 补 token + 拖拽，不再推迟。
3. **字体**：本机已安装字体任选；写入前用 `fc-list` / Typst 校验，缺字体时回退并警告。

开发中新增的问题记到本节；不再改已确认的 #0 表。

## 16. 下一步

1. ~~收尾卡片间距改动~~（已提交 `c9e4c3c`）；
2. ~~开 `feat/layout-editor`~~（已开）；
3. ~~M0 spike~~（报告：[layout-editor-m0.md](spikes/layout-editor-m0.md)）；
4. ~~M1 垂直切片：抽 build service、补 schema、watch 预览、卡片/图例/页脚拖拽、文案/字号/保存~~（已提交 `45b116c`）；
5. ~~M2：地点级配色 + A0 适配~~（已提交）；
6. 下一步：M1+M2 合并回 `main`、视觉回归、watch 进程硬化。

## 17. M1 实现进度（2026-11-26）

已落地：

- `wayfolio editor --place … --paper a3` 启动本地服务；`.[editor]` 为可选依赖。
- `src/wayfolio/build.py`：`make_ir` 从 CLI 抽出，CLI 与编辑器共用。
- `src/wayfolio/editor/`：schema（pydantic）、patch（ruamel 保注释）、preview（typst watch）、boxes（PDF 取盒）、api（FastAPI）。
- `web/editor/`：单页拖拽 UI；卡片/图例/页脚/出处可拖，标题文案/字号/字体/透明度/内边距/间距可改。
- 保存前显示 diff；预览写 `cache/editor/`，不覆盖 `out/`。

实测（A3 / 紫竹院）：拖拽松手到新图 **1.0–2.8s**；主要成本是 110dpi 栅格化。后续可降到 90dpi 或缓存底图。

已知限制：

- A3/A0 + 紫竹院；A4 没有标题卡，不做。
- 副标题/品牌/说明字段只在 full 标题卡渲染；当前构建用 compact。
- 配色重建走完整 IR + 底图重绘，约 10–30s；文字/几何预览仍是 1–3s。
- 盒模型仍是 PDF 启发式；页脚/出处贴近时已改按行提取，但长期要换 Typst metadata。
- 一个地点/纸型同时只建议开一个编辑器会话（共用 `cache/editor/`）。

## 18. M2 配色与 A0（2026-11-26）

- 新增地点级 `theme_override.yaml`（只写覆盖色）；`make_ir` 自动检测并与主题调色板合并。
- `Theme.with_palette()` 校验 14 个主题色；`VectorProvider` 的缓存 key 含颜色 hash，改色自动重绘底图。
- 编辑器配色面板列出 14 色；“应用配色”会完整重建 IR（含底图），实测 **约 14s**；保存写 `theme_override.yaml`。
- A0 适配：`--paper a0`；修正 A0 25mm 版心与图例识别；预览栅格 A0 用 70dpi。
- 单测增至 **84 条**；A3/A0 出图 `verify` 通过。

## 19. 导出闭环（2026-11-26）

- 编辑器顶部新增“导出正式 PDF”；要求先保存（有 pending 时拒绝）。
- 服务端调 `scripts/build_one.sh`（自动 source 高德 key、跑 verify、更新 `out/manifest.yaml`），返回产物路径与耗时。
- 实测缓存热时 **1.6s**，冷启动约 15–30s；导出成功后可在同一个 diff 弹窗里看构建输出。

## 20. 图例编辑与预览提速（2026-11-26）

- 图例面板：总标题、网格/等级/边界开关、POI 分类逐项显隐、地铁线路逐项显隐。
- 盒模型提取改用 `get_text("words", clip=底部 50mm)` 按行分组，`boxes_ms` 从 1–4s 降到 **13–21ms**。
- `_wait_pdf_ready()` 等 PDF 写完再栅格化，避免读到半截文件。
- A3 预览端到端约 **1.0–1.5s**，主要成本变成 110dpi 栅格化（约 0.9s）。

## 21. 撤销/重做与吸附（2026-11-26）

- 每次预览前客户端保存 docs 快照；撤销/重做走 `POST /api/restore`，服务端按已保存基线重算 pending。
- 快捷键 Ctrl/Cmd+Z、Ctrl/Cmd+Shift+Z；输入框内不拦截。
- 画布支持点选元素；方向键 0.5mm、Shift+5mm 微调。
- 拖动/改宽时吸附 5mm 网格（1.5mm 阈值），显示金色参考线；可在顶部关闭。
- 实测撤销/重做约 0.3s；A3 普通预览约 0.3–1.5s。

## 22. card/图例四向缩放决策（待实现，排最后）

已确认：

1. 默认 **reflow**：字号不变，文字换行、图例增减列、高度按 auto 撑开。
2. 固定高度不足：**红色警告** + 可选 `fit: shrink`，不静默裁切。
3. card 支持 `valign: top | center | bottom`。
4. 图例宽度变化时**自动增减列数**（2–5 列），不硬塞固定列。
5. 优先级：**排在纸型/地点切换与 metadata 之后**，最后实现。

实现时仍需补：8 手柄与锚点数学、`height_mm: auto|number`、`fit: reflow|shrink|clip`、溢出检测、A0/A3 对照。

## 23. 四向缩放 Phase A（2026-11-26）

- card / 图例各 8 个手柄；四边改一个方向，四角同时改宽高。
- 新增 `height_mm: auto|数值`（card/图例）、`legend.width_mm`、`card.valign`、`legend.columns.{categories,transit}`。
- card 固定高度时支持 `valign: top|center|bottom`；实测标题 y 随对齐从 18.9 → 29.3 → 39.7mm。
- 图例宽度变化时按 `round((w-10)/12)`、`round((w-10)/10)` 自动算分类/地铁列数（2–6）。
- 高度拖到小于当前内容高度时，状态栏给红色警告；空 input 恢复 `auto`。
- Phase B 待做：`fit: shrink`（Typst 测量 + 二分缩放）与精确溢出检测。

## 24. 地点 / 纸型切换（2026-11-26）

- 单服务多会话：`EditorManager` 持有当前 `Context`（place/paper/session/docs/saved/pending）。
- `POST /api/switch` 切换地点/纸型：先构建新 IR + watch，成功后才关闭旧会话；有 pending 时需 `force`。
- 编辑器右侧新增“会话”面板：地点下拉（registry 自动列出）+ 纸型 A3/A0；切换后清空历史、重载全部面板。
- 实测：紫竹院 A3↔A0 约 1.3–1.6s（缓存热），切玲珑塔 A3 约 9.4s；导出/保存/撤销都跟随当前会话。

## 25. resize Phase B：fit shrink / clip（2026-11-26）

- card/图例新增 `fit: reflow | shrink | clip`；`clip` 用 Typst `block(clip: true)`。
- `shrink` 在固定高度下用 `measure` 算自然高度，再 `scale(factor * 100%, reflow: true)`；最小 factor 0.5，避免缩到不可读。
- card 的 shrink 与 `valign` 正交：先缩放内容，再按 top/center/bottom 对齐。
- 图例走同一机制，支持 width/height 固定 + shrink。
- A3/A0 编译与 `verify` 通过；A3 card 20mm + shrink、legend 30mm + shrink 实测可容纳。
- **精确溢出检测完成**：从 PDF 文本 bbox 匹配卡片/图例已知文字，与盒子比较；超出 0.3mm 即标红并提示。缩小图例的盒子检测阈值已放宽到 12mm。

### Phase B 收尾（2026-11-26）

- 精确溢出：`boxes.extract_boxes` 接收卡片/图例文字，按行匹配 PDF 文本，返回 `overflow` + `text_rect`；
- 卡片文字匹配用 20mm 裁剪，图例用 6mm，避免把底图道路名/POI 名误算；
- 编辑器红框标出溢出盒子，状态栏提示“内容溢出：card / legend”；
- 批量：标签模式支持按类型“隐藏本类 / 显示本类”；
- `tools/visual_check.py`：对比两份 PDF 的页面栅格平均差，可做视觉回归。

## 26. 主题选择 / 图层联动 / 图例自动列数（2026-11-27）

### 主题选择

- 编辑器“配色”顶部新增主题下拉，选项来自 `themes/vector/*.json`；
- 切换主题会重建 IR + 底图，并**恢复该主题上次调整的 palette/display profile**；不再清空；
- 主题名写入 `theme_override.yaml`：
  ```yaml
  version: 1
  theme: midnight_blue
  palette: {}
  ```
- `make_ir` 读取 `theme:` 并加载对应主题；CLI / `wayfolio build` 也沿用。
- 手动改色仍写 `palette`，主题切换时清空。

### 图层联动

- 编辑器新增 `display` 文档（读 `display.yaml`，按纸型写回）；
- “网格格线”同时写 `legend.grid.show` 与 `display.<paper>.grid`；
- “公园边界”同时写 `legend.boundary.show` 与 `display.<paper>.boundary`；
- “POI 等级”写 `display.<paper>.amap_poi_levels`，MapLibre 按 POI `level` 过滤真实 POI；子项一级/二三级可增删对应 level；
- 网格/边界是 Typst 覆盖层，预览约 0.3–0.5s；POI 等级要重绘底图，约 5–10s（缓存热）。

### 图例自动列数

- 宽度拖拽时自动列数上限从 5 改为 `min(8, 条目数)`；
- 6 个 POI 分类在约 82mm 宽时变成 6 列一行；
- 分类/地铁列数仍可在面板手动改，但拖宽度会按宽度重算。

### 兼容性

- 没有 `theme:` 的旧 `theme_override.yaml` 继续按 palette 覆盖；
- 没有 `amap_poi_levels` 的旧 `display.yaml` 默认 `[1,2,3]`；
- 正式出图默认值不变：`fit=reflow`、`amap_poi_levels=[1,2,3]`。

## 27. 图例通用自动排版（2026-11-27）

### 地铁站图标

- “地铁站”从地铁线路 grid 移到 **POI 分类图例**，使用 `badges/metro.png`；
- 地铁图例只保留 4/9/16 线路，避免“地铁站 + 3 条线 = 4 个 cell”占两行。

### Typst 测量自动列数

- `legend-auto-grid(cells, avail-w, gap, row-gap, manual)`：
  - 收集真实 cell（隐藏项已过滤）；
  - `measure` 每个 cell，取最大宽度；
  - 用可用宽度算列数，等宽 `(1fr,) * n`；
  - 图例宽度 auto 时使用自然列宽 `(auto,) * n`，避免 `1fr` 把图例撑满整页。
- 分类、地铁都走这套；levels/boundary 仍是固定 2–3 列。
- `columns.categories/transit` 支持 `auto` 或整数；默认 `auto`。
- 编辑器拖动宽度不再写列数；面板填空 = 自动，填数字 = 手动锁定。
- 修复：宽度 auto 时 `(1fr,)` 曾把图例撑成页面宽，框检测失败；已改为自然列宽。
- 验证：A3 图例宽 58.8 / 120mm，A0 默认，均能正常出框；地铁 3 条一行。
