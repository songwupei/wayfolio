# 途册 Wayfolio · 项目方案

| 项 | 内容 |
| --- | --- |
| 版本 | v2.2（中英双语） |
| 日期 | 2026-11-23 |
| 状态 | A4/A0 全部重出；矢量底图全本跑通；300dpi 与中英双语已通；公交站/B2/SVG/英文矢量待补 |
| 输入 | `docs/archive/2026-11-22-mvp-spec.txt`（MVP / TODO / 大方案）<br>`docs/archive/2026-11-22-naming.txt`（命名） |
| 已定决策 | 封面：加 · 装订：A4 平订（左侧订书） · A0：单张挂图，普通纸 + 胶带防水 · 底图：OSM 主 + 高德参考（仅屏幕） · 许可证：MIT + CC BY 4.0 |
| 进度 | M0–M4 完成，外配置层、矢量底图、300dpi、中英双语（`--lang`）；20 页 A4 / 1 页 A0 出图，书签与 verify 通过；76 条单测全绿 |
| 一句话 | 把「公园 + 行程」编译成一本 A4 双面册子 + 一张 A0 挂图，都能在 30 秒内按纸面索引找到目标。 |

---

## 0. 一页纸摘要

**做什么**：输入两份手写 YAML（公园 POI、每日范围与路线），一条 `wayfolio build --all` 输出三份可打印文件：

1. **A4 册子 · OSM 版**（主打印版，双面、左侧平订、带封面）；
2. **A4 册子 · 高德参考版**（同一版式，中文地名，底图分辨率受限，仅供核对）；
3. **A0 挂图 · OSM 版**（单张横版，出行前铺在桌上规划）。

**MVP 边界**：紫竹院公园 · 两天 · 单城市 · 3×3 网格 · 手写 YAML · 五类页面 + 封面 · 书签 · 打印测试。不做自动 POI 拉取、不做鸿蒙端、不做真实路径规划。

**验收**：A4 双面装订后 10 条 30 秒任务 ≥ 8 条通过；A0 挂在墙上 1 米外能读清网格号与一级 POI；`wayfolio verify` 对页数、书签、导航页码、底图 DPI 全部通过。

**当前无硬阻塞**：高德 key 已定位（`AMAP_API_KEY_S`），OSM 瓦片源已验证可达；M0 已落地并通过 `doctor --network` 自检，下一步 M1。

### 本方案相对原始文档的 8 个判断

1. **版式优先，且已经预验证**。先用真实版心把「详图 + 网格 + POI + 微缩图 + 页脚导航」排通，再写 planner；本次已用 Typst 0.15.1 跑通一页 A4 详图，见 §8。
2. **微缩图坐标换算放 Python**。原文一处说「Typst 内实现」，一处说「Typst 不做空间计算」，两者冲突；裁决为 Python 出归一化矩形，Typst 只贴图画框。
3. **坐标系按底图分版本**。高德是 GCJ-02、OSM 是 WGS84，同一份 YAML 必须为两个版本各算一套几何，不能混用（见 §4.3）。
4. **底图分辨率按实测定策略**。高德官方静态图最高约 0.92 m/px，A4 一页只有约 83 dpi，只配做中文参考版；OSM 瓦片到 z19（0.23 m/px），才是打印主力（实测见 §4.5、§8）。
5. **`stub` provider 保底**。无网、无 key、限流时仍能跑全流程和单测，M0–M3 不被外部服务阻塞。
6. **A0 是版式配置，不是另起一条管线**。同一份 IR、同一套组件，只换纸张档案（版心、字号、线宽、缩放系数），A0 不生成微缩图与页脚导航。
7. **不引入 shapely / pyproj**。MVP 全是轴对齐矩形与点，手写公式足够。
8. **A4 平订，页数补到偶数**，双面打印不落单页；不需要骑马钉的 4 的倍数与拼版。

---

## 1. 产品定义

### 1.1 定位

把空间信息**编译**成一张纸（一张 A0 挂图，或一本 A4 册子）：输入是配置，输出是纸。不是地图平台，不是导航 App，不是手绘导览定制。

核心价值只有一句：**纸质手册相对手机地图的唯一优势，是空间关系始终可见、无需缩放滑动。** 所有版式与导航设计都服从这一点。

### 1.2 用户与场景

| 场景 | 描述 | 对手册的要求 |
| --- | --- | --- |
| 主场景 | 家庭出游前，按公园/行程生成一张 A0 挂图 + 一本 A4 手册，打印装订带走 | 按天翻阅顺手；任意时刻能回到全局；孩子也能看懂图例 |
| 次场景 | 小团队、研学、亲子活动 | 多人各拿一本；页码与网格编号必须口头可念（"B2 那页"） |
| 使用模式 | 按天翻是主路径，空间定位是辅助但必须随时可达 | 页脚导航 + 页内微缩图双层兜底 |

### 1.3 设计原则与落地手段

| 原则 | 落地手段 |
| --- | --- |
| 空间常驻可见 | 每页都有微缩定位图；页脚永远显示当前网格 |
| 时间顺序不被空间打散 | 页面按天分块；日概览是当天唯一入口 |
| 索引可口头传达 | 网格 A–C / 1–3；POI 编号 P01…；页码出现在所有导航位上 |
| 缺失即信息 | 相邻页不存在就不画箭头，不做"翻到不存在页"的假链接 |
| 黑白可读 | 网格三态用线型区分，填充只作辅助；路线用「颜色 + 线型 + 节点编号」三重编码 |
| 印刷可控 | 无满幅出血；底图铺满版心；DPI 下限可校验 |

---

## 2. 决策记录

状态说明：**冻结** = 原始文档已定；**本方案新增** = 本次补齐；**待定** = 需要拍板（见 §9）。

| ID | 决策 | 理由 | 状态 |
| --- | --- | --- | --- |
| D01 | 名称「途册 / Wayfolio」；CLI 与包名 `wayfolio` | way + folio，正好是"带路线的册子"；命令自然 | 冻结 |
| D02 | MVP 单公园、单城市、固定 3×3 | 先把链路跑通，网格参数化留到 P3 | 冻结 |
| D03 | 输入手写 YAML，不接 Overpass | 版式与导航的正确性不依赖数据自动化 | 冻结 |
| D04 | 五类页面：全局概览 / 日概览 / 分页详图 / 交叉索引 / 使用说明 | 覆盖"找得到、走得通、查得回" | 冻结 |
| D05 | 网格：Web Mercator 投影后等分，再反投影 | 打印图上视觉等分；经纬度等分会在高纬压扁 | 冻结 |
| D06 | 页面 bbox = 网格 bbox 按版心宽高比扩展（letterbox），不拉伸 | 图片不变形；版心比恰好是 2:3（174×261mm） | 冻结 |
| D07 | 网格三态：实线完整 / 虚线部分 / 不画（不在范围）；辅以极浅填充 | 复印成黑白仍可读 | 冻结 |
| D08 | 底图双 provider：OSM 瓦片（主打印）+ 高德静态图（中文参考）；开发期用 `stub` | 打印清晰度靠 OSM，中文地名靠高德；接口可换 | 本方案更新 |
| D09 | 微缩图：Python 出归一化框，Typst 贴图画框 | 消解原文两处冲突；PyMuPDF 只管书签 | 本方案新增 |
| D10 | 双面外侧：用 Typst `inside/outside` 页边距 | 0.15.1 实测支持，无需奇偶兜底 | 本方案确认 |
| D11 | 页码两遍回填：先定页序，再填 nav | 避免前向引用未定义 | 冻结 |
| D12 | 不做出血，底图铺满版心，白边即页边距 | 家用/办公打印机无法满幅，避免裁切 | 本方案新增 |
| D13 | 路线为示意折线 + 节点编号，使用说明中显式免责 | MVP 不接路径规划，不能假装是导航 | 冻结 |
| D14 | 字体：正文 Noto Serif CJK SC，标题/标签 Noto Sans CJK SC（OFL） | 已装、可复现、可再分发；宋体/方正系不随包分发 | 本方案新增 |
| D15 | IR 是唯一契约，带 `schema_version`；Typst 只读 IR | 模板零空间计算，便于换后端（LaTeX/HTML） | 冻结 |
| D16 | 渲染坐标系 = 底图坐标系；两个底图版本各算一套几何 | 否则叠加层与底图错位数百米 | 本方案新增 |
| D17 | MVP 依赖不引入 shapely / pyproj | 全部是轴对齐矩形与点，手写公式足够 | 本方案新增 |
| D18 | A0 出单张横版全局挂图，只出 OSM 版 | 高德静态图在 A0 上约 40 dpi，不可用 | 已定 |
| D19 | 加封面：P1 封面（不编号）+ P2 封二留白，正文 P3 起编号 1 | 正文首页落在右页；物理页 = 显示页 + 2 | 已定 |
| D20 | 许可证：代码 MIT，文档 CC BY 4.0 | 开源可复用；数据版权另计 | 已定 |
| D21 | A4 平订（左侧订书），页数补到偶数 | 双面打印不落单页；平订无拼版需求 | 已定 |

---

## 3. MVP 范围与验收

### 3.1 范围内

- 单公园、单城市、固定 3×3 网格。
- 输入 YAML：POI、每日 bbox、当日 POI 顺序、路线节点；**不接**自动拉取。
- 三个产物，同一套 IR：
  - A4 册子 × OSM（主打印版）；
  - A4 册子 × 高德（中文参考版，页脚标注「参考版」）；
  - A0 单张横版挂图 × OSM。
- 底图 provider：`osm_tiles`（瓦片拼接 + 本地缓存）、`amap_static`（官方静态图）、`stub`（无网开发/测试）。
- 页面：封面、封二留白、全局概览（3 行导读）、日概览、分页详图、交叉索引表、使用说明章。
- 页脚统一导航条；相邻页只指向存在的页面。
- A4、全彩、双面（长边翻转）、左侧平订（订书），导航条放外侧；A0 单面、横版、外印，普通纸 + 胶带防水。
- 使用说明章含任务索引表，兼作验收脚本。

### 3.2 范围内不做（进 TODO，不偷偷做）

Overpass 自动 POI、鸿蒙端、跨公园全局概览、真实步行路径、省墨线划版、CMYK/PDF-A、灰度面积质检、bbox 吸附交互。原文档 P1–P3 清单保持不变，归档在案。

### 3.3 页面序列

```
P1   封面（不编号）
P2   封二留白（不编号）
P3   全局概览 · 显示页 1
P4   Day 1 概览 · 显示页 2
P5…  Day 1 分页详图 · 显示页 3…（行优先 A1,B1,C1,A2,…）
…    Day 2 概览、详图
…    交叉索引表
…    使用说明章（任务索引表、图例、免责与版权）
…    补白页（补到偶数页）
```

- **物理页 = 显示页 + 2**；页脚印显示页，PDF 书签与 `verify` 用物理页，两者的换算只在 `postprocess` 做一次。
- A0 挂图不分页、无页码、无微缩图，只有一张全局版式。
- 空间主索引 A—C / 1—3 全局定义，逐页继承，不随天变化。
- 时间层 Day 1—5 以标签叠加在网格上，不改变网格。
- 分页粒度「日 × 网格」：同一网格不同天各出一页，底图复用，POI/路线层不同，页眉注明"与 Day X 同区域"。
- 日概览的「下一页」指向当日第一张详图，不跳过当天。
- 左装订：奇数页为右页（recto），偶数页为左页（verso）；页边距随奇偶自动镜像，planner 不特判。

### 3.4 完成定义（DoD）

1. `wayfolio build --all` 一条命令出三份 PDF（A4-OSM、A4-高德参考、A0-OSM），无手工干预。
2. PDF 页序与 IR 完全一致，书签层级正确（天 → 网格，封面不强制入书签），显示页与物理页换算正确。
3. 每页页脚导航指向的页码经 `wayfolio verify` 校验正确。
4. 双面打印后导航条位于外侧，装订边无内容被裁；A0 单张无裁切、无变形。
5. 30 秒任务测试 ≥ 8/10 通过，记录失败项与原因。
6. 无字体缺失、无图片溢出、无空白页（补白页除外）；A4-OSM 底图有效 DPI ≥ 120，A0-OSM ≥ 100，A4-高德参考版 ≥ 60 且页脚有「参考版」标识。
7. 两个 A4 版本中，同一 POI 的网格编号一致（A1…C3 不因坐标系而变）。

### 3.5 30 秒任务测试（验收脚本）

打印装订后逐条计时，30 秒内找到即通过：

| # | 任务 | 考察 |
| --- | --- | --- |
| 1 | 从东门到荷花池，Day 1 怎么走？ | 日概览 + 路线可读性 |
| 2 | Day 2 最近的洗手间在哪一页？ | POI 索引 |
| 3 | 当前在 Day 1 的 B2，怎么翻到 C2？ | 页脚相邻页导航 |
| 4 | 怎么回到全局概览？ | 全局锚点 |
| 5 | 怎么从 Day 1 概览跳到 Day 2？ | 日间导航 |
| 6 | B2 这个区域 Day 1 和 Day 2 有什么不同？ | 同区域交叉提示 |
| 7 | 交叉索引表里，C2 对应哪些天？ | 索引表 |
| 8 | 手册里网格虚线框是什么意思？ | 图例 |
| 9 | 找"游客中心"在第几页？ | POI 索引 |
| 10 | 某页微缩图里，粗框和细框分别代表什么？ | 微缩图图例 |

使用说明章的「任务索引表」就是这 10 条的答案页，同时是手册的自检脚本。

### 3.6 索引与说明章（原文未细化，此处定死）

**交叉索引表**（1 页，横向表格）：

1. **网格 × 天矩阵**：行 = A1…C3，列 = Day 1…N，值为页码或「—」。一眼看出"B2 在哪几天出现、各在第几页"。
2. **POI 分组索引**：按 `kind` 分组（出入口 / 景点 / 服务设施 / 餐饮 …），每条列出 `P01 东门 → Day 1 · p.3`；同一 POI 多天出现则并列。
3. 表尾一行：`网格三态：实线=完整 / 虚线=部分`，让索引页自己可读。

**使用说明章**（1 页）：

- 图例：网格三态、POI 三级符号、路线编码、微缩图细框/粗框。
- 任务索引表：10 条任务 → 答案页，作为验收脚本。
- 免责与版权：路线为示意顺序、非步行导航；底图 attribution；生成时间与版本号。

**全局概览的 3 行导读**：这是什么手册 / 怎么用（先看当天概览、再按网格翻）/ 今天从哪开始。

---

## 4. 技术方案

### 4.1 管线

```
park.yaml + trip.yaml + style.yaml
        │  pydantic 校验（bbox、引用、CRS）
        ▼
   models ──► 坐标转换（WGS84 → 渲染 CRS）──► grid ──► planner
                                                     │
        basemap ◄── 每页 bbox + 像素尺寸 ────────────┘
        （请求 ⊇ 页面 bbox，裁剪到精确 bbox，落盘缓存）
        ▼
      ir.json  ← schema_version / pages[] / nav / minimap / attribution
        ▼
   Typst（main.typ + 组件）──► out/*.pdf
        ▼
   PyMuPDF（TOC 书签、元数据、页数校验）
        ▼
   wayfolio verify（页数 / 书签 / 导航 / DPI / 空白页）
```

**契约原则**：Typst 模板只读 IR，不做空间计算；所有网格、页码、相邻关系、归一化坐标在 Python 侧算完。

### 4.2 模块职责

| 模块 | 输入 | 输出 | 要点 |
| --- | --- | --- | --- |
| `models.py` | 三份 YAML | 校验后的模型 | pydantic v2；bbox 顺序、POI 引用、路线节点合法性；`crs` 字段 |
| `grid.py` | 公园 bbox、cols/rows、当日 bbox | 每格 bbox、三态、页面 bbox | Mercator 等分 + 反投影；`expand_to_aspect` |
| `basemap/` | bbox、像素尺寸、样式 | PNG + 实际 bbox + dpi + attribution | `provider.py` 接口；`osm_tiles` / `amap_static` / `stub` |
| `planner.py` | trip + grid | 页序表、`cell→page` 映射 | 日 × 网格；两遍页码回填；相邻页只连存在的页 |
| `ir.py` | 以上全部 | `ir.json` | pydantic 序列化；`schema_version: 1` |
| `render_typst.py` | ir.json | PDF | 调 `typst compile --input ir_path=…`；编译日志回显 |
| `postprocess.py` | PDF + IR | 带书签 PDF | `set_toc`；页数一致性检查 |
| `verify.py` | PDF + IR | 校验报告 | 五类检查，失败退出码非 0 |

### 4.3 坐标系（两个底图版本，务必先做）

- 输入 YAML 一律 **WGS84**（`crs: wgs84`）。
- 底图各自的坐标系：
  - `osm_tiles`：WGS84 / Web Mercator（标准 OSM 瓦片，EPSG:3857）；
  - `amap_static`：**GCJ-02**（火星坐标，与 WGS84 差数百米）；
  - `stub`：跟随配置，仅测试用。
- **一个 build 版本只用一个渲染 CRS**：`wayfolio build --basemap osm` 与 `--basemap amap` 各自算一套网格、页面 bbox、POI 坐标，互不复用几何缓存。
- 同一份 YAML 的两个版本，绝对坐标不同、相对几何一致；`verify` 断言同一 POI 的网格编号一致（A1…C3 不因坐标系而变）。
- 转换用标准 `wgs84_to_gcj02` 公开公式（无需联网），单测：北京已知点往返误差 < 1e-5°。
- 绝对坐标对读者无意义，相对几何才重要；可以接受 GCJ-02 的整体偏移，但**绝不允许**底图与叠加层分属两套坐标。
- IR 记录 `meta.crs` 与 `meta.basemap`，模板只在页脚打印对应 attribution。

### 4.4 网格与页面 bbox

```python
R = 6378137.0
def merc(lon, lat):  # WGS84 经纬度 → Web Mercator 米
    return R * radians(lon), R * log(tan(pi/4 + radians(lat)/2))

def split_cells(park_bbox, cols, rows):
    x0, y0 = merc(west, south); x1, y1 = merc(east, north)
    dx, dy = (x1 - x0) / len(cols), (y1 - y0) / len(rows)
    # 行优先：row 1 在最上（北），列 A 在最左（西）
    return {f"{c}{r}": inverse_merc(x0 + i*dx, y1 - (j+1)*dy, x0 + (i+1)*dx, y1 - j*dy)
            for j, r in enumerate(rows) for i, c in enumerate(cols)}

def expand_to_aspect(bbox, target_ratio, pad=1.08):
    cx, cy = center(bbox)                 # Mercator 米
    w, h = size(bbox) * pad               # 先留呼吸
    if w / h < target_ratio: w = h * target_ratio
    else:                    h = w / target_ratio
    return box_around(cx, cy, w, h)       # 不裁到公园边界，保证比例与居中
```

- 网格三态按「格与当日范围的关系」判定：格完全落在当日范围内 = 实线；被当日边界切开 = 虚线；完全在外 = 不画。
- **A4 册子**：页面 bbox = 「当前格 × 1.08」按版心比 **0.667**（174×261）扩展；每页一个格。
- **A0 挂图**：页面 bbox = 「公园 bbox × 1.06」按版心比 **1.44**（1139×791 横版）扩展；整张只有一页，不按格分页。
- 版心比由纸张档案算出，不写死；改页边距要同步改 `target_ratio`（见 §4.8 的纸张档案表）。

### 4.5 底图（已实测）

**两个正式 provider + 一个开发 provider**：

| provider | 源 | CRS | 单次请求 | 实测分辨率 | 用途 |
| --- | --- | --- | --- | --- | --- |
| `osm_tiles` | OSM 瓦片（默认 `tile.openstreetmap.de/{z}/{x}/{y}.png`，内嵌 CJK；URL 模板可配） | WGS84 | 任意，拼接 | z18 ≈0.46 m/px；z19 ≈0.23 | 主打印 / 中文版 |
| `amap_tiles` | 高德栅格瓦片（`webrd0x`，`lang=zh_cn` / `lang=en`） | GCJ-02 | 任意，拼接 | z18 ≈0.46 m/px | 中文主版 / 英文版 |
| `osm_hot` | OSM HOT 样式（`a.tile.openstreetmap.fr/hot`，纯中文无转写） | WGS84 | 任意，拼接 | 同 OSM | 可选纯中文版 |
| `osm_full` | OpenFreeMap 底图 + Protomaps z15 标注（MapLibre 渲染） | WGS84 | 本地 MVT | z15 过缩放 | 全细节纯中文 |
| `stub` | 本地生成 | 随配置 | 版心像素 | — | 单测 / 无网 |

**高德实测（2026-11-22）**：

- `size=1024*1536` 仍返回 1024×1024：**接口只给方形，忽略长宽比**，必须自己裁；
- `scale=2` 返回 2048×2048，覆盖范围不变；
- `zoom=17/18` 返回同一张图（`scale=2` 下 z17 与 z16 同图）——有效上限约 **0.92 m/px**；
- 推论：A4 一页（约 520m 宽）≈ **83 dpi**，A0 全园 ≈ **40 dpi**。因此高德版只做中文参考，A0 只出 OSM。

**OSM 实测**：

- `tile.openstreetmap.org` 本机不可达；`a.tile.openstreetmap.fr/osmfr` 可用但样式不含 CJK（中文变方块）；`tile.openstreetmap.de` 可用且内嵌 CJK，**现为默认**；
- 使用要求：自定义 UA、按瓦片主机分目录缓存、串行限速（≤2 req/s）、失败重试、不预取无关区域、保留 attribution；
- `tile.openstreetmap.fr/hot`（HOT 样式）可用：不带走转写、纯中文，但标签密度低于 `.de`。

**DPI 预算**（设计值，M2 用真实数据校准）：

| 输出 | 页面覆盖 | 请求量 | 像素 | 有效 DPI |
| --- | --- | --- | --- | --- |
| A4-OSM | 522×783m | z18，约 35 块瓦片 | 1140×1710 | 166 |
| A0-OSM | 约 1.6×1.11km | z19，约 530 块瓦片 | 约 7000×4880 | 156 |
| A4-高德参考 | 522×783m | 1 次 2048² + 裁剪 | 570×855 | 83 |

**接口与规则**：

```python
class Basemap(NamedTuple):
    path: Path
    bbox: BBox          # = 页面 bbox
    px: tuple[int, int]
    dpi: float
    attribution: str
    provider: str
```

- provider 负责「请求范围 ⊇ 页面 bbox → 裁到精确 bbox」，保证 IR 里图片 bbox 与页面 bbox 一致，叠加层零换算。
- 缓存 key：`sha1(provider|bbox|px|zoom|style|scale|tile_url)`；`cache/basemap/` 下按 provider 分目录，瓦片单独缓存可跨页复用。
- `amap_static`：center + 整数 zoom，请求方形，裁到页面比例；硬上限 2048²；页脚标注「参考版」。
- `osm_tiles`：算瓦片范围，串行下载（失败退避重试 2 次），拼图后裁切；瓦片缓存永久保留。
- `stub`：按 bbox 画经纬度刻度 + 棋盘格 + 粗线河道，确定性输出。
- attribution 必须进 IR 与页脚：OSM「© OpenStreetMap contributors」+ 样式署名；高德「© 高德地图」。
- **已实现**：`osm_tiles` 走 OSM-FR 镜像，637 块瓦片落地缓存；取图后统一做「降饱和 → 轻度对比 → 纸色叠印」（参数在 `config/style_default.yaml`），让第三方瓦片与版面同一气质。

### 4.6 页序与导航（两遍回填）

```python
pages = [cover, blank_verso, global_overview]
for day in days:
    pages.append(day_overview(day))
    for cell in sorted(day.cells, key=lambda c: (c.row, c.col)):
        pages.append(detail(day, cell))
pages += [index_table, manual]

while len(pages) % pad_to_multiple:    # 默认 2：双面打印不落单页
    pages.append(blank)

n = 0
for i, p in enumerate(pages, 1):       # 第一遍：物理页 + 显示页
    p.page_no = i                      # PDF 里的物理页序，1 起
    if p.type in ("cover", "blank"):
        p.display_no = None            # 封面、封二、补白页不编号
    else:
        n += 1
        p.display_no = n               # 读者看到的页码

OFFSET = 2                             # 物理页 = 显示页 + OFFSET（封面 + 封二）

for p in pages:                        # 第二遍：填跨页引用（一律用显示页号）
    p.nav.global_page = page_of("global_overview").display_no
    p.nav.day_overview_page = day_page[p.day].display_no
    p.nav.prev_cell = cell_page.get((p.day, prev_cell(p.cell)))
    p.nav.next_cell = cell_page.get((p.day, next_cell(p.cell)))
    p.nav.prev_day = day_page.get(p.day - 1)
    p.nav.next_day = day_page.get(p.day + 1)
    p.nav.same_area_days = [d for d in days if p.cell in d.cells and d != p.day]
```

- 缺失方向写 `null`，模板据此少画箭头——**缺失本身就是信息**。
- 模板只认显示页号；`postprocess` 一次性加 `OFFSET` 写 TOC，`verify` 反向换算核对；全流程只有这两处知道偏移。
- 补白页放在册子末尾，不计入显示页号，也不进书签；平订不需要 4 的倍数，补到偶数即可。

### 4.7 IR 契约（摘要）

```jsonc
{
  "schema_version": 1,
  "meta": {
    "park": "紫竹院公园", "paper": "A4", "duplex": true, "binding": "left",
    "basemap": "stub", "crs": "wgs84", "route_source": "amap",
    "grid": {"cols": ["A","B","C"], "rows": [1,2,3]},
    "attribution": "stub 占位图 · 非真实数据",
    "generated_at": "2026-11-22T14:00:00+00:00",
    "page_count": 18, "body_page_count": 15, "page_offset": 2
  },
  "pages": [
    {"type": "cover", "page_no": 1, "display_no": null, "title": "紫竹院公园"},
    {"type": "blank", "page_no": 2, "display_no": null},
    {
      "type": "detail", "page_no": 5, "display_no": 3, "day": 1, "cell": "B1",
      "title": "Day 1 · B1",
      "image": {"path": "cache/basemap/stub/3e619e0974a195e0.png",
                "bbox": [116.31044, 39.93998, 116.31656, 39.94702],
                "px": [1028, 1541], "dpi": 150.06,
                "attribution": "stub 占位图 · 非真实数据", "provider": "stub"},
      "cells": [{"label": "B1", "x": 0.037, "y": 0.287, "w": 0.926, "h": 0.426,
                 "state": "partial", "current": true},
                {"label": "B2", "x": 0.037, "y": 0.713, "w": 0.926, "h": 0.287,
                 "state": "partial", "current": false}],
      "pois": [{"id": "P02", "name": "荷花池", "x": 0.549, "y": 0.855, "level": 1, "kind": "sight"}],
      "route": [{"from": "P01", "to": "P02",
                 "points": [[1.0, 0.969], [0.93, 0.94], [0.78, 0.91], [0.549, 0.855]]}],
      "minimap": {"frame": {"x": 0.417, "y": 0.379, "w": 0.527, "h": 0.193},
                  "cell_frame": {"x": 0.343, "y": 0.283, "w": 0.314, "h": 0.145},
                  "clipped": false},
      "subtitle": "东门 — 游客中心",
      "same_area_days": [2],
      "nav": {"prev_cell": null, "next_cell": {"cell": "C1", "page": 4},
              "global_page": 1, "day_overview_page": 2, "same_area_days": [2]}
    }
  ]
}
```

- `page_no` 是物理页（PDF 页序），`display_no` 是印在纸上的页码；**nav 里一律是 display_no**。
- 封面复用全局概览的底图（不单独请求），`cover.image` 指向同一文件；封面只放标题、导读、一级 POI，不画网格。
- A0 复用同一 schema：`paper: "A0"`，`pages` 只有一项 `type: "poster"`，`nav` / `minimap` 为空；比例尺长度由 Python 算好放进 `scale_bar: {"m_per_mm": 0.55, "label": "200 m"}`，Typst 只画。
- 所有 `x / y / w / h` 均为相对图片宽高的**归一化值**（在 Mercator 平面算，不在经纬度上算），Python 算好，Typst 只乘版心尺寸。
- `cells` 按整格给矩形（不是逐条线），`state` 取 full / partial；当前格带 `current: true`，模板据此加填充。
- `route` 是高德步行园路的折线（已逐段裁剪，点一定落在 `[0,1]` 内）；无路径时回落两点直线。
- **微缩图的位置与尺寸由模板写死**（外侧下角、42×63mm、距边 6mm），IR 只给 `frame` / `cell_frame` 两个相对坐标；图片统一用全局概览那张，不再单独给路径。
- `frame` 需裁剪到 `[0,1]`；页面 bbox 可能因比例扩展超出公园范围，越界部分由 Python 截断并在 IR 标注 `clipped: true`（图例里说明）。
- `schema_version` 变更时，Typst 模板与 verify 同步读版本号，拒绝不匹配输入。

### 4.8 Typst 渲染（已验证的要点）

**纸张档案**（同一套组件，只换参数）：

| profile | 纸张 | 页边距 | 版心 | 版心比 | 用途 |
| --- | --- | --- | --- | --- | --- |
| A4 | 210×297 竖 | 内 22 / 外 14 / 上 16 / 下 20 | 174×261 | 0.667 | 册子 |
| A0 | 1189×841 横 | 四边 25 | 1139×791 | 1.44 | 挂图（普通纸 + 胶带） |

- **页面设置**：`paper: (width: 210mm, height: 297mm)` 或 `(width: 1189mm, height: 841mm)`；A4 用 `inside/outside` 镜像，A0 四边等距。
- **版式 token 统一放 `lib.typ`**：字号、线宽、留白以 `type_scale` 缩放（A4 = 1.0，A0 = 2.2），不按纸宽线性放大，避免 A0 上字号离谱。
- **封面**：标题「途册 Wayfolio · 紫竹院公园」+ 副标题「两日手册 · 2026-11-22」+ 缩略全局图 + 3 行导读 + attribution；不做页码、不做页脚导航。
- **A0 挂图**：标题带 + 主图（公园 bbox、3×3 实线网格、天标签、一级 POI）+ 图例 + 比例尺 + 指北针 + attribution；无微缩图、无页脚。普通纸贴胶带防水，靠边 25mm 内不放关键内容（胶带会盖住）。
- **页眉/页脚**（仅 A4）：用 `set page(header: …, footer: …)`，天然位于版心外、不会被底图覆盖，且 `inside/outside` 自动镜像；不要用 `place` 把导航条叠在图片上。
- **读 IR**：`--input ir_path=cache/ir.json` + `#let ir = json(sys.inputs.ir_path)`。注意 `json()` 接受**路径**；`json(read(path))` 会报 `File name too long`（本次实测踩到）。
- **叠加层**：`box(width: <版心宽>, height: <版心高>)` 内用 `place(dx: ratio * <版心宽>, …)`；不要在高度不定的容器里用百分比偏移。
- **微缩图**（仅 A4）：同一张全局概览图缩小，外层 0.8pt 中性框；内部叠两个框——日范围 0.6pt 细框、当前格 1.2pt 粗框；固定在版心**外侧下角**，与页脚留 4mm。
- **字体**：`set text(font: ("Noto Serif CJK SC",), lang: "zh")`；标题/标签显式 `font: "Noto Sans CJK SC", weight: "bold"`。
- **页码**：`here().page()` 只能拿到物理页，显示页号必须从 IR 读；页脚第二行右侧 `第 <display_no> / <body_page_count> 页`。
- 模板分层：`main.typ`（册子页序循环）+ `poster.typ`（A0 单页）+ `lib.typ`（纸张档案、度量、样式变量）+ `components/`（封面、五类页、navfooter、minimap、legend）。

### 4.9 后处理与校验

- `postprocess.py`：把 IR 的显示页号 + `page_offset` 换成物理页，写 `set_toc`（一级：全局概览 / 各天 / 索引 / 说明；二级：当天各网格），同时写 `title/author/subject/keywords`；保存后重开核对页数。
- `verify.py` 检查项：
  1. `len(pdf.pages) == meta.page_count`，A0 必须恰好 1 页；
  2. TOC 条目与 IR 逐条一致（层级、标题、物理页换算）；
  3. 每个 nav 引用的显示页存在，且双向一致（B2→C2 则 C2→B2）；
  4. 每页图片 DPI 达阈值（A4-OSM ≥120、A0-OSM ≥100、A4-高德 ≥60），`px` 比例与 `bbox` 比例一致（无变形）；
  5. 空白页检测（补白页白名单）+ 字体嵌入检查（CJK 子集存在）；
  6. 同一份 YAML 的两个 A4 版本，POI→网格编号映射一致。
- 输出一张人类可读的表格 + 非 0 退出码；CI 只认退出码。

---

### 4.10 视觉参考（cityposter）

`~/NutstoreFiles/projects/cityposter` 是同一作者的城市地图海报生成器，它把「地图」当海报排，正好补上本项目的审美层。可迁移的是方法，不是代码：

| 借用点 | cityposter 做法 | 本项目的落地 |
| --- | --- | --- |
| 主题化配色 | 每个主题一组 `bg/text/water/parks/road_*` + 渐变 | `config/style_default.yaml`：纸、墨、绿、强调色、底图处理参数 |
| 上下渐变 | 地图上下各 25% 用纸色渐隐，给文字让位 | Typst `gradient.linear` 在页眉/页脚区渐隐；封面用实心纸带 + 渐变过渡 |
| 海报式封面 | 满版地图 + 大字城市名 + 细线 + 坐标 + attribution | 封面重排：满版地图、38pt 宋体标题、44mm 强调线、坐标与版本 |
| 底图降饱和 | 主题色直接重绘道路/水系 | 瓦片无法分层重绘，改为「降饱和 + 纸色叠印」，只求统一气质 |
| 字体搭配 | 霞鹜新致宋 + Noto Sans + Roboto/Fraunces | 标题与正文都用 `Noto Serif CJK SC`（嵌入最稳），标签 `Noto Sans CJK SC`；LXGW 可作可选 |

**不能直接搬的**：cityposter 画的是矢量图层，能逐层换色（motorway/primary/residential 各一色）；我们吃的是栅格瓦片，只能整体调色。要做「逐层配色」得在 P2 接矢量瓦片或自建 Mapnik/MapLibre 样式——这正是目前视觉上限所在。

---

### 4.11 路线（园路，不是直线）

早期路线是 POI 之间的直线，观感与真实性都差。现在改为：

- `routing.py` 提供两个实现：`AmapWalkingRouter`（默认）与 `StraightRouter`（兜底）。
- 对每一天的 `route` 相邻点对，调用高德 v5 步行路径，取 `steps[].polyline` 拼成折线；响应当天缓存到 `cache/routes/`。
- 高德路径是 GCJ-02；OSM 版本逐点转 WGS84，几何与 OSM 路网大致重合（同一批园路）。
- 页面渲染前按页面 bbox 裁剪折线（逐段 Liang-Barsky），不会越出版心。
- 拿到不到路径、QPS 超限或没 key 时，该段回落直线；IR 的 `meta.route_source` 记 `amap / straight / mixed`。
- 高德路径是「高德自己的园路数据」，不是 OSM 矢量；要 100% 贴合 OSM 路网，需等 OSM Overpass 可用后做路网最短路（P1）。

---

## 5. 工程结构与命令

```
wayfolio/
├─ pyproject.toml            uv 管理；requires-python = ">=3.12"　（建议 3.12；3.14 需验证轮子）
├─ .env.example              AMAP_API_KEY_S=
├─ docs/plan.md  docs/config-spec.md  docs/archive/
├─ config/                   park_zizhuyuan.yaml  trip_day1_2.yaml  style_default.yaml
├─ src/wayfolio/
│  ├─ cli.py models.py grid.py planner.py ir.py crs.py style.py routing.py
│  ├─ postprocess.py verify.py
│  └─ basemap/               provider.py osm_tiles.py amap_static.py stub.py
├─ typst/                    main.typ lib.typ（poster.typ 待建）
├─ assets/                   icons/ fonts/(gitignored，脚本下载)
├─ cache/                    basemap/{osm,amap}/  ir_*.json   （gitignored）
├─ out/                      zizhuyuan_a4_osm.pdf 等         （gitignored）
└─ tests/                    test_grid.py test_planner.py test_nav.py test_crs.py
```

```bash
wayfolio build --all -p config/park_zizhuyuan.yaml -t config/trip_day1_2.yaml
# 等价于三条：
wayfolio build --paper a4 --basemap osm   -p … -t …   # out/Beijing/Haidian/Zizhuyuan/a4/osm.pdf
wayfolio build --paper a4 --basemap amap  -p … -t …   # out/Beijing/Haidian/Zizhuyuan/a4/amap-ref.pdf
wayfolio build --paper a0 --basemap osm   -p … -t …   # out/Beijing/Haidian/Zizhuyuan/a0/osm.pdf

wayfolio plan   --paper a4 --basemap osm --route amap -p … -t … --out cache/ir_a4_osm.json
wayfolio verify out/Beijing/Haidian/Zizhuyuan/a4/osm.pdf --ir cache/ir_a4_osm.json
wayfolio doctor                                       # 字体 / typst / key / 目录自检
```

`--paper a0 --basemap amap` 默认拒绝执行（约 40 dpi），除非显式 `--allow-low-dpi`。

**依赖**（MVP）：`pydantic`、`pyyaml`、`httpx`、`pillow`、`pymupdf`、`typer`；运行时外部依赖 `typst >= 0.13`（本机 0.15.1）。不引入 shapely / pyproj。

**字体策略**：MVP 用系统 Noto CJK，`doctor` 负责检测并给出安装提示；发布构建用 `assets/fonts/` + `--font-path`，由脚本下载并校验 SHA-256，字体不进仓库。宋体/方正系仅在个人机器上可用，**不得**随包分发。

**密钥**：`AMAP_API_KEY_S` 从环境变量读取（本机在 `~/.config/bashrc/custom/.secrets.env`，`source` 后可用）；`.env` 只放占位，真 key 不入库。`doctor` 只检查存在性并做一次 64×64 探测，日志与报错都不打印 key。

**License**：代码 MIT，文档 CC BY 4.0；底图数据版权归各 provider，打印件保留 attribution。

---

## 6. 里程碑

| 里程碑 | 内容 | DoD | 估时 | 依赖 |
| --- | --- | --- | --- | --- |
| M0 ✅ | 骨架 + CLI + 字体 + doctor | `wayfolio --help` 可用；Typst 能编译中文样张 | 0.5d（已完成） | — |
| M1 ✅ | grid + 三态 + 页面 bbox + CRS 转换 | 30 条单测全绿；A4/A0 比例扩展无变形；GCJ-02 往返 < 1e-8° | 1d（已完成） | — |
| M2a ✅ | `stub` provider + planner + IR | 紫竹院 A4 IR 18 页（正文 15）；导航/索引校验通过；43 条单测全绿 | 1d（已完成） | — |
| M2b ✅ | `osm_tiles` 真实底图（OSM-FR 镜像）+ 降饱和纸色处理 | 637 块瓦片缓存；18 页 PDF；DPI 达标 | 1d（已完成） | — |
| M2c ✅ | `amap_tiles` 中文瓦片版（GCJ-02） | A4 20 页 + A0 1 页；中文注记正常；verify 通过 | 0.5d（完成） | — |
| M3 ✅ | A4 五类页面 + 封面 + 导航条 + 微缩图 | 20 页 A4 PDF（含餐厅 POI）；封面、全局、日概览、详图、索引、说明均排通 | 2d（完成） | — |
| M3b ✅ | A0 挂图版式 | 单页 1189×841；标题、3×3 网格、天标签、一级 POI、图例齐备；verify 通过 | 1d（完成） | — |
| M4 ✅ | 后处理 + verify + build | `wayfolio build` 一条命令出 PDF；书签、页数、DPI、空白页、字体全部通过 | 1d（完成） | — |
| M5 | 打印 + 30 秒测试 | ≥ 8/10 通过；A0 外印一张；失败项有记录与归因 | 0.5d + 打印 | M4 |

合计约 8 人日，含缓冲按 **10 个工作日** 排。M1 与 M2 的 stub 部分可并行；M3 的 A4 版式可在 M1 后立即用 stub 底图开工（本次已预验证一页）。

---

## 7. 风险与待定事项

### 7.1 风险

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 高德 key 配额 / 失效 | 参考版无法生成 | `doctor` 先探测；底图缓存；失败时跳过该版本，不影响主打印版 |
| 高德分辨率上限 0.92 m/px | 参考版 A4 ≈83 dpi，A0 不可用 | 已定位为「参考版」；A0 只出 OSM；页脚标注 |
| OSM 瓦片源限流 / 不可达 | 主打印版阻塞 | 瓦片永久缓存 + ≤2 req/s + URL 模板可换；配色/版式可先用 stub 推进 |
| 瓦片使用政策 | 被拒绝服务 | 自定义 UA、不预取无关区域、保留 attribution、个人低量使用 |
| 底图版权与商用授权 | 产品化受阻 | 个人打印可控；IR 与页脚强制 attribution；商用前取得授权或换自建样式 |
| 双版本几何漂移 | 两版网格/POI 对不上 | 同一算法只换 CRS；`verify` 断言 POI→格编号一致 |
| 平订位置与页数奇偶 | 双面落单页 / 订书压字 | 页数补偶数；内侧 22mm；订书位置在折缝外 5mm |
| A0 外印成本与色彩 | 预算超支 / 偏色 | 出 RGB PDF 由印店转 CMYK；先打 A3 校样再上 A0 |
| Typst 版本漂移 | 模板编译失败 | 文档锁定 0.15.x；`doctor` 检查版本；CI 固定版本 |
| 路径是折线不是步行路线 | 读者误用 | 使用说明显式免责；路线用虚线 + 节点编号表明示意属性；P2 再接 OSRM |
| 中文字体缺失 | 版面塌陷 | `doctor` 前置检查；发布构建自带字体子集 |

### 7.2 已定与待定

已定：O1 封面（加）、O2 打印（A4 普通打印机 + A0 外印）、O2b 装订（A4 平订、左侧订书）、O3 底图（OSM 主 + 高德参考）、O4 许可证（MIT + CC BY 4.0）、O5 立即开工（M0 已完成）、O6 30 秒测试（本人）、O7 A0 纸张（普通纸 + 胶带防水）、O8 高德参考版（仅屏幕对照）。

暂无阻塞项。M5 实测后再决定是否调整：

- 平订内侧 22mm 是否够（订书机位置）；
- A0 胶带覆盖后的边距是否仍够；
- 高德参考版屏幕对照是否够用。

---

## 8. 本次环境核查（2026-11-22 实测）

| 项 | 结果 | 对方案的影响 |
| --- | --- | --- |
| Typst | 0.15.1 | 满足；`inside/outside` 边距**实测可用**（4 页样张，内侧 22mm / 外侧 14mm 正确镜像） |
| Typst 读 JSON | `json(path)` 可用；`json(read(path))` 报 `File name too long` | 模板写法已按此固化 |
| 中文渲染 | Noto Serif/Sans CJK SC 均在 Typst 字体列表内 | D14 成立，无需先打包字体 |
| 一页 A4 详图样张 | 网格三态、POI、微缩图、双面页脚均排通（合成底图） | 版式风险前置关闭；微缩图越界问题已暴露 → §4.8 固定位置与尺寸 |
| Python | 3.15.2（mise）/ 3.14.8 / 3.12.15 | bootstrap 默认选 3.12.15，pydantic 2.14 / typer 0.29 / PyMuPDF 2.1 全部装上 |
| uv | 0.12.22 在 `~/.local/bin/uv`；mise shim 因只读文件系统不可用 | 命令用绝对路径 |
| PyPI 直连 | 超时；清华 / 阿里云镜像 200 | 装依赖走镜像 |
| 高德 key | `AMAP_API_KEY_S`（32 位）可读 | M2 可用，不入库 |
| 高德静态图 | ≤1024²，`scale=2` 为 2048²；只给方形；有效上限 ≈0.92 m/px（z17+ 封顶） | A4 ≈83 dpi → 只做中文参考版；A0 不出 |
| OSM 瓦片 | `tile.openstreetmap.org` 不可达；`a.tile.openstreetmap.fr/osmfr` z17–z20 可用，256px | 主打印版走瓦片；已缓存 637 块 |
| POI 坐标 | 高德 POI 检索（GCJ-02）→ WGS84 | 替换早期占位坐标；与 OSM 底图对齐 |
| 底图风格 | OSM-FR 瓦片降饱和 + 纸色叠印 | 与纸墨主题统一，见 §4.10 |
| Python 依赖 | 已验证可装：pydantic 2.14 / pyyaml / httpx / pillow 13 / typer 0.29 / pymupdf 2.1（`.venv` 不入库） | 用 `import pymupdf`（`fitz` 已弃用）；装包走清华镜像 |

---

## 9. 下一步

**已定**：O1 封面、O2 打印、O2b 平订、O3 双底图、O4 许可证、O6 测试人、O7 A0 纸型、O8 参考版用途。

**进度**：M0–M4 已完成（2026-11-22）；A0 挂图、矢量底图、300dpi、中英双语均已落地（2026-11-23）——`wayfolio build` 一条命令出 20 页 A4 册子 / A0 挂图，自动写书签并跑 verify；文案随 IR 快照切换中英文，OSM 底图改用内嵌 CJK 的 `.de` 样式后中文地名不再有方块。

**接下来**：

1. M5：打印 + 30 秒任务测试。
2. 公交站图层（`transport_point` + 索引分组）。
3. 英文矢量底图、B2 MBTiles、SVG 导出。

暂无待定项；M5 实测后再校准平订位置与 A0 胶带覆盖的边距。

> 原文档最后一句仍然成立：**版式先于自动化。** 本次预验证已经把"一页 A4 详图"跑通，下一步应把它扩成册子 + 挂图，而不是先写 Overpass。

---

## 附录 A · 文档归档

| 归档文件 | 原文件名 | 原始时间 | SHA-256（前 12 位） |
| --- | --- | --- | --- |
| `docs/archive/2026-11-22-mvp-spec.txt` | `26-11-22-21-42-23.txt` | 2026-11-22 21:42 | `27f9c08df245` |
| `docs/archive/2026-11-22-naming.txt` | `26-11-22-21-42-40.txt` | 2026-11-22 21:42 | `08873b3483c8` |

两份文件均已原样移入归档目录（未改一字），完整哈希见 `docs/archive/README.md`。归档后，项目内以本方案为准；原始文档仅作历史依据。

## 附录 B · 术语

| 术语 | 含义 |
| --- | --- |
| 版心 | 页面去掉页边距后的可用区域：A4 为 174×261mm，A0 为 1139×791mm |
| 纸张档案 | 纸型 + 页边距 + 版心比 + 缩放系数的一组参数（A4 / A0） |
| 网格三态 | 实线 = 完整覆盖；虚线 = 部分覆盖；不画 = 不在当日范围 |
| 页面 bbox | 该页底图覆盖的地理范围，按当前纸张档案的版心比扩展 |
| 显示页 / 物理页 | 印在纸上的页码 / PDF 里的页序；相差 `page_offset`（2） |
| IR | 中间表示，Python 产出的 JSON，Typst 的唯一输入 |
| 微缩图 | 页内小尺寸全局图，细框 = 当日范围，粗框 = 当前网格 |
| 两遍回填 | 先定页序，再填跨页页码引用 |
| GCJ-02 | 高德等国内地图使用的加密坐标系，与 WGS84 有数百米偏移 |

---

### 变更记录

| 版本 | 日期 | 变更 |
| --- | --- | --- |
| v0.1 | 2026-11-22 | 首版：合并两份原始文档，冻结决策，补齐坐标系、底图 DPI、微缩图契约、字体与依赖策略 |
| v0.2 | 2026-11-22 | 按决策更新：加封面与显示/物理页偏移；增加 A0 单张挂图；底图改为 OSM 主 + 高德参考；补 AMap 实测上限与 OSM 瓦片源；许可证定 MIT + CC BY 4.0 |
| v0.3 | 2026-11-22 | M0 落地：pyproject、`wayfolio` CLI、`doctor`（含网络探测）、中文样张；记录 3.12/3.14 依赖实测 |
| v0.4 | 2026-11-22 | 装订定为 A4 平订（补偶数页，取消 4 的倍数）；A0 改 25mm 边距、普通纸 + 胶带；高德参考版仅屏幕对照 |
| v0.5 | 2026-11-22 | M1 落地：`grid.py`（等分/三态/A4/A0 页面 bbox）、`crs.py`（Mercator/GCJ-02 正逆变换）、30 条单测全绿 |
| v0.6 | 2026-11-22 | M2a 落地：`models`（YAML 校验）、`planner`（两遍回填/索引）、`ir`、`stub` provider；A4 18 页 IR，43 条单测全绿 |
| v0.7 | 2026-11-22 | M2b + M3 首版：OSM 真实底图与纸墨风格（降饱和/渐变/封面重排）；POI 改为高德实采坐标（GCJ-02→WGS84），bbox 收紧到公园实际范围 |
| v0.8 | 2026-11-22 | 路线改为高德步行园路折线（带缓存与直线兜底），逐页裁剪；M3 首版 PDF 可看 |
| v0.9 | 2026-11-22 | 加天福号紫竹餐厅（food/level 2）；`wayfolio build` 一条命令出图并写书签；`verify` 通过；边缘 POI 标签右对齐 |
| v1.0 | 2026-11-22 | A0 单张挂图完成（1139×791、2pt 网格、22pt 格号、18pt POI）；标题字体改用 Noto Serif，避免部分阅读器对 CID TrueType 子集显示豆腐块 |
| v1.1 | 2026-11-22 | 底图增加 `amap_tiles`（中文注记、GCJ-02）；A4/A0 各出中英文两版，解决 OSM-FR 瓦片汉字显示为方块的问题 |
| v1.2 | 2026-11-23 | 写定 `docs/config-spec.md`（声明式图层、纸张档案、字体 A/B 方案、矢量底图）；SinoGDB + MapLibre 样张验证通过 |
| v1.3 | 2026-11-23 | 配置层落地：`config.py` pydantic 模型、`wayfolio config validate/show`、A4/A0 与 A/B 字体样例；52 条单测全绿；tippecanoe v2.82 确认可用 |
| v1.4 | 2026-11-23 | config 快照进 IR；A4/A0 模板改用 paper 尺寸/边距、palette、字体角色；B 字体带回退；tippecanoe 切出 814 块 z12–19 瓦片 |
| v1.5 | 2026-11-23 | 图层 `enabled` 开关接入 Typst（grid/route/poi/设施点/minimap）；A4、A0 重出图并 verify 通过 |
| v1.6 | 2026-11-23 | Typst 按 `layers.order` 循环渲染（grid→route→fade→poi→minimap），新增 fade 图层；52 条单测通过 |
| v1.7 | 2026-11-23 | `vector` provider B1 跑通：SinoGDB GPKG→GeoJSON→MapLibre→PNG，中文路名用本机文楷，无方块；公交站半径参数化 |
| v1.8 | 2026-11-23 | 补写交接文档 `docs/handover.md`、`tools/vector/README.md`；把 geopandas/pyogrio/shapely 写入 pyproject |
| v1.9 | 2026-11-23 | 矢量底图全本 20 页验证通过；amap/vector/osm 共 5 个 PDF 全部重出，verify 全绿 |
| v2.0 | 2026-11-23 | 300dpi 全链路贯通（A4 2055×3084，300ppi）；A0 矢量中文挂图出图；`--dpi` 贯通 provider |
| v2.1 | 2026-11-23 | 中英双语：`i18n.py` 生成文案快照进 IR `meta.i18n`，封面/页眉页脚/图例/索引/说明/挂图全部随语言；`--lang auto\|zh\|en`；书签与 PDF 元数据同步；高德瓦片按语言分缓存，新增英文注记版 |
| v2.2 | 2026-11-23 | OSM 底图从 `osmfr` 换到 `tile.openstreetmap.de`（内嵌 CJK），修复中文册子底图方块字；缓存按主机分目录；补 8 条双语单测（共 60 条） |
| v2.3 | 2026-11-23 | 新增 `osm-hot` 可选底图：HOT 样式、纯中文无拼音；OSM 缓存与 attribution 参数化；补 1 条 provider 单测（共 61 条） |
| v2.4 | 2026-11-23 | 新增 `osm-full` 全细节矢量底图：Protomaps z15 瓦片 + OpenFreeMap 底图 + MapLibre，中文 `name` 标注无拼音；A4/A0 出图并 verify；补瓦片抽取脚本 |
| v2.5 | 2026-11-23 | 新增 `--labels default|all`：all 时 A0/A4 收全部 1–3 级 POI；出 A0 全标签测试版；补 1 条单测（共 62 条） |
| v2.6 | 2026-11-23 | 新增 `--basemap-only`：满版干净底图模板，无网格/POI/路线/图例，仅角落 attribution；amap/osm/osm-full/vector 各出一张 |
| v2.7 | 2026-11-23 | A4 地图册 + 详解图例合订：15 个地图页保留网格/POI/路线/微缩图、只去图例；两页图例（符号 + 定位），含尺寸/页索引；补 `build_basemap_book.py` |
| v2.8 | 2026-11-23 | A0 底图按 1:1 切成 4×4 共 16 页 A4 横版分幅，无导航、无叠加，仅每页角落 attribution；补 `split_a0_basemap.py` |
| v2.9 | 2026-11-23 | POI 标注改为“圆点 + 编号”，去掉纸色标签框，文字用纸色 halo；A4/A0 重出，vector 因数据盘未挂载未重出 |
| v3.0 | 2026-11-24 | A0 挂图加入两日园路（Day 1 实线 / Day 2 虚线）与对应图例；`--labels all` 上全部 12 个 POI；A0 各底图重出，vector 恢复 |
| v3.1 | 2026-11-24 | A0 vector 干净底图叠加全部 12 个 POI 与两日路线（无网格/标题/图例），输出 `zizhuyuan_a0_vector_basemap.pdf` |
| v3.2 | 2026-11-24 | 公园数据迁入 `data/Beijing/Haidian/Zizhuyuan/`，新增 `data/places.yaml` 与 `--place`；旧 config/data 路径保留软链；vector 主题支持 `--theme` / `--all-themes`；高德分类 POI 图层接入 |
| v3.3 | 2026-11-24 | POI 改为白圆底 FA6 徽章（assets/amap-icons，manifest + README）；MapLibre `icon-image` 与 A0 图例复用同一批 PNG |
| v3.4 | 2026-11-24 | out 按地点/纸型整理为 `out/Beijing/Haidian/Zizhuyuan/{a4,a0}`；新增 `config/outputs.yaml` + `out/manifest.yaml`；`--place` 默认写入新目录 |
| v3.5 | 2026-11-24 | vector 新增分块渲染：超过 3500px 画布按 tile 300dpi 渲染再带 overlap 拼接；A0 300dpi / A4 300dpi 样张 |
| v3.6 | 2026-11-24 | 网格减重（A4 0.35pt/55%，A0 0.9pt/50%）；POI 新增 `is_visible`，P09 只留索引不画图 |
| v3.7 | 2026-11-24 | A4 移除 `fade` 图层，去掉地图上下 26/34mm 纸色蒙皮；A4 全量重出 |
| v3.8 | 2026-11-24 | A0 标题卡改 compact（340mm/70% 不透明），说明移到独立页脚；新增 `--poster-title full/compact/none` 与 `--poster-title-opacity`；A0 全量重出 |
| v3.9 | 2026-11-24 | POI 可见性统一为 `is_visible`；从高德 A0 提取 32 个景点，补为 P13–P44，全部 is_visible:false，仅作数据目录 |
| v4.0 | 2026-11-24 | POI 合并为单文件 `place.yaml`；新增 `aliases / parent / source / source_id`；澄鲜湖/大湖、紫竹禅院诸殿、四君山/四君亭用父子关系合并，候选文件删除 |
| v4.1 | 2026-11-24 | POI 恢复 `raw_name`；新增 `show_icon / show_label`，可分别控制图标与编号；`is_visible` 保留为主开关 |
| v4.2 | 2026-11-24 | `is_visible` 改为派生属性（`show_icon or show_label`），YAML 删除该字段，只保留两个显示开关 |
| v4.3 | 2026-11-24 | 删除 `is_visible` 派生属性，运行时与测试统一直接用 `show_icon / show_label` |
| v4.4 | 2026-11-24 | `place.yaml` 补回 `gcj` 原始坐标：高德来源直接取原值，手工条目由 WGS84 反算 |
| v4.5 | 2026-11-24 | 所有 POI 的 `show_icon / show_label` 改为 true，44 个点全部上图 |
| v4.6 | 2026-11-24 | 新增 place 级 `display.yaml`：A4/A0 分开控制 P 编号、高德 POI、路线、边界；A0 边界线接入 Typst |
| v4.7 | 2026-11-24 | 右上标题卡内容迁移到 place 级 `poster.yaml`：标题/副标题/坐标/分类图例/页脚可编辑 |
| v4.8 | 2026-11-24 | `poster.yaml` 合并进 `display.yaml`：`display:` 段管开关，`poster:` 段管标题卡；删除 poster.yaml |
| v4.9 | 2026-11-24 | 恢复独立 `poster.yaml`；`display.yaml` 增加 `poster` 总开关；`poster.yaml` 增加 title/subtitle/coordinates/brand/notes/legend/footer 分项 show 与单分类 show |
| v5.0 | 2026-11-24 | `pois_amap.yaml` 增加 `feature_type: poi|label`；接入水系注记层（北小湖/南小湖）；新增 `tools/amap_labels.py` 瓦片清单/CSV/merge 工具 |
| v5.1 | 2026-11-25 | 图例拆 `legend.yaml`；新增 `layout.yaml` 版式 token；标题/图例改 `anchor + x_mm/y_mm`；地铁标签独立 `transit_label.yaml` |
| v5.2 | 2026-11-26 | 标题卡配置拆为 `card.yaml` + `footer.yaml`；`display.<paper>.card` 统一替代 `poster`；card 新增 `width_mm / padding_mm / gap`，外定位继续 `anchor + x_mm/y_mm` |
| v5.3 | 2026-11-28 | 挂图默认纸型 A0 → A3（`run.sh` / `scripts/build_one.sh`，A4 册子不变，A0 仍可显式出）；挂图品牌文案中性化为“途册 WAYFOLIO · 挂图”；`config/outputs.yaml` 补 `a3` 产物集 |
| v5.4 | 2026-11-29 | 新增 `config/editions.yaml` + `wayfolio build-set`：`./run.sh` 默认 A3 四件套（vector/osm/amap 150 + vector 300），A0/A4/print 按 edition；每 edition 写 `build-report-<edition>.yaml` |
| v5.5 | 2026-12-08 | 新增调查档案层 `surveys/`：一次调查一个文件，`place.yaml` 为金标准；`load_park()` 运行时合并候选（同 id place 覆盖、25m 同名去重、候选默认 lv2/3、编号导入时冻结）；`board_import.py` / `legend_map.py` 改读 survey；紫竹院 26 条牌面补录（P50–P75）移出 place.yaml，单测 156 条 |
| v5.6 | 2026-12-08 | `out/manifest.yaml` 改为多地点索引 v2，每地点写 `out/<Place>/manifest.yaml`；edition 报告优先、历史产物按文件名推断；新增 `wayfolio.manifest` 与 8 条单测；实跑 A0/A4 三版并核对报告（6 个 PDF，verify 全过） |
| v5.7 | 2026-12-08 | SinoGDB 升到 2026.11.02（新盘 `Data/SinoGDB/current`）；config/run.sh/transit/export 路径与图层名同步；两区源包重建；紫竹院 A3/A0/A4 与其余四园 A3/A0/A4 全部重出；修 A4 P28 标签贴脸与 A3/A0 公交站残留 |
| v5.8 | 2026-12-08 | 英文作品集：`wayfolio.localize`（标题/图例/地铁/索引）、`VectorProvider` 读 `name_en`、`portfolio-en-a3/a4` edition；A3 paper_ink 完整标题卡 + A4 16 页，verify 通过 |
