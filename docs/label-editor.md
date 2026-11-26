# 标签编辑器（Label Editor）方案

> 状态：L0–L4 主体已实现（2026-11-26）；批量多选/视觉回归待做。上一阶段是 card/图例/页脚等版式覆盖层。

## 0. 已确认决策

| # | 决定 |
| --- | --- |
| 1 | 范围与顺序：水系/区域 → POI 名称 → 道路名 → 其他标签 |
| 2 | **混合渲染**：未改的自动标签继续由 MapLibre 烘进底图；改过的标签隐藏自动版本，改由 Typst 覆盖层渲染 |
| 3 | 位置统一存**经纬度**（同一份覆盖在 A3/A0 复用） |
| 4 | 道路名支持**沿线排字**（manual path + spacing），不只是单点旋转 |

## 1. 现状

- 地图标签由 MapLibre 在 `basemap.png` 里烘焙：
  - `pois_amap.yaml` 的 `feature_type: label`（水系/区域/道路点标签）；
  - `feature_type: poi` 的 POI 名称；
  - `roads.geojson` 的道路名（沿线自动避让）；
  - 地铁线路名（auto/segment）。
- Typst 目前只画 card、图例、页脚、出处、P 编号 POI；改这些是 0.3–1.5s 预览。
- 地图标签改一次要重绘底图（10–30s），不能直接拖。

## 2. 混合渲染

```text
MapLibre basemap
  ├─ 未改的标签：保持自动避让 / 沿线排字
  └─ 有 manual override 的标签：隐藏（feature property + layer filter）
Typst overlay
  └─ manual labels：经纬度 → 当前纸型 mm，按 angle/size 渲染
```

好处：

- 大部分标签保留自动碰撞和沿线排字；
- 用户改过的标签进 Typst，预览 0.3–1.5s，最终 PDF 是矢量文字；
- 覆盖按经纬度存，A3/A0 共用。

代价：

- manual 标签失去自动避让，需要手动排；
- 需要 label manifest 才能给未改标签画手柄；
- 高德/OSM 数据更新后要处理失效 id。

## 3. 数据模型

`data/<place>/labels_override.yaml`：

```yaml
version: 1
labels:
  L-WATER-001:
    text: 北小湖
    lonlat: [116.31234, 39.94123]
    angle: -12
    size_pt: 9
    halo: true
    show: true
    manual: true

poi_labels:
  P-012:
    text: 紫竹院行宫
    offset_em: [0.6, -0.9]   # 相对图标；字号变化时跟随
    size_pt: 8
    show: true

roads:
  - id: R-紫竹院路-1
    name: 紫竹院路
    text: 紫竹院路
    points: [[116.30, 39.94], [116.31, 39.941], ...]
    spacing_mm: 45
    angle_offset: 0
    size_pt: 10
    show: true
```

- `labels`：点标签（水系/区域/道路点注记），`lonlat` 是拖动后的锚点；
- `poi_labels`：只移动/改 POI 名称，图标仍由 MapLibre 按真实坐标放；
- `roads`：manual 沿线标签；`points` 是路径，Typst 按弧长取样并旋转。
- 所有 `id` 对应 `pois_amap.yaml` / `roads.geojson` / `place.yaml` 的稳定 id；没有 id 的道路先用 `name+序号`，后续补。

## 4. Label manifest

编辑器需要知道自动标签当前画在哪，才能显示可拖框：

- 在 MapLibre 渲染完成后，对 symbol 图层执行 `queryRenderedFeatures`；
- 导出 `cache/vector/<hash>/labels.json`：
  ```json
  [{"id":"L-WATER-001","kind":"water","text":"北小湖",
    "lonlat":[116.31,39.94],"page_mm":[120.5,80.2],
    "angle":0,"size_px":14,"layer":"amap-label-water"}]
  ```
- 编辑器用 `page_mm` 画框；拖动后反算经纬度（Web Mercator 逆变换）。
- 对自动沿线道路标签，manifest 记录取样点和角度；一旦拖动就转 manual。

## 5. 编辑器交互

- 顶部模式：**版式** / **标签**。
- 标签模式：显示所有 label manifest 框；点选后：
  - 拖动：改 `lonlat`；
  - 旋转手柄：改 `angle`；
  - 面板：text / size / halo / show；
  - “恢复自动”：删除 override，重新显示 MapLibre 版本；
  - 道路：显示路径控制点，支持整体平移、加点/删点、调 spacing。
- 有 manual 覆盖时，服务端隐藏对应自动标签；预览仍走 Typst watch（manual 标签在 IR config 里）。
- 保存写 `labels_override.yaml`；导出正式 PDF 时底图按 override 重新渲染一次。

## 6. 实现阶段

### L0：数据与 manifest（先做）

- `labels_override.yaml` schema/loader/tests；
- MapLibre 导出 `labels.json`；
- 编辑器只读显示标签框。

### L1：水系/区域点标签

- 拖动/改字/字号/角度/隐藏；
- 隐藏自动版本，Typst 渲染 manual；
- 保存与重载。

### L2：POI 名称

- 图标保持地理锚点；名称用 `offset_em` 拖动；
- 分类样式继承 `poi_layers.yaml`。

### L3：道路沿线标签

- 从自动道路标签“转为手动”；
- 路径存经纬度，Typst 按弧长取样、旋转；
- spacing/angle offset/字号可调。

### L4：其他与批量

- 地铁线路标签、边界文字、多选/对齐/批量恢复自动；
- 视觉回归基线。

## 7. 关键风险

- MapLibre `queryRenderedFeatures` 只能拿到当前缩放级别实际显示的标签；缩放/碰撞会影响 manifest，需要固定渲染参数。
- manual 标签不再自动避让，密集区域要提供“恢复自动”。
- 道路路径控制点编辑比拖文字复杂，先做整体平移 + spacing，再做增删点。
- 经纬度逆变换必须和 `crs.py` 的 Web Mercator 实现一致，否则 A3/A0 会偏。
- 数据重抓后 id 变化：override 里保留 `name` 作为回退匹配，并在编辑器提示失效项。

## 8. 验收

- 拖动一个水系标签后，A3 预览 < 2s 更新，导出 PDF 中旧自动标签消失、新位置正确；
- A0 使用同一份经纬度，位置按纸型正确缩放；
- 道路 manual 标签在曲线上按 spacing 重复，角度贴合路径；
- 保存后 `labels_override.yaml` 只包含改动项。

## 9. 进度（2026-11-26）

- **L0 完成**：`labels_override.yaml` schema/loader；`make_ir` 自动加载；`VectorProvider` 应用 lonlat/text/angle/size/show；缓存 key 含覆盖 hash；单测覆盖。
- **L1 完成**：水系/区域标签在编辑器“标签模式”里显示、拖动、改字/字号/角度/显示；`/api/apply_labels` 重建 IR+底图（实测约 20s）；保存写 `labels_override.yaml`。
- **L2 完成**：POI 名称偏移（`offset` em）、文字/字号/角度/显隐；图标保持真实经纬度；矢量层用 `label_offset/label_size/label_angle/label_hide` 属性。
- **L3 完成**：道路名 manual 沿线标签；隐藏自动道路名，按原道路几何生成 manual 线，per-road spacing/size。
- **L4 主体完成**：地铁线路 manual 沿线、单标签“恢复自动”、标签类型筛选；多选批量/视觉回归待做。

L1 已知限制：

- 标签模式会把所有水系/区域标签用 HTML 覆盖在原图上；未应用的拖动会暂时出现“旧烘焙标签 + 新覆盖标签”两份。
- 应用标签 = 重建底图，约 10–30s；后续可把 manual 标签移到 Typst 覆盖层做到秒级。
- 目前只列 `feature_type: label` 的 water/area；POI/道路尚未进入列表。

### L2 补充（2026-11-26）

- `labels_override.yaml` 的 `poi_labels.<id>.offset: [x_em, y_em]`；
- MapLibre POI 图层读取 `label_offset/label_size/label_angle/label_hide`，图标仍按真实坐标；
- 编辑器标签列表包含 4 个水系/区域 + 37 个带名称的 POI；拖 POI 只改 offset，不改图标经纬度；
- 实测偏移 `[1.0,1.6]em` 后 x/y 正确变化，应用底图约 10s（缓存热）。

### L3 补充（2026-11-26）

- `labels_override.yaml` 的 `roads` 支持 `name/text/spacing/size/show/points`；
- 未给 `points` 时用 `roads.geojson` 中同名道路几何；
- Python 生成 `manual_roads.geojson`，render.html 为每条道路加独立 symbol 层（固定 spacing/size，避免数据驱动 layout 限制）；
- 自动 `road-label` 层按 `road_labels_hidden` 过滤，避免重名；
- 编辑器“道路标签”面板：选道路、勾选手动、改文字/间距/字号，更新后点“应用标签”重建底图。
- 实测 manual 紫竹院路 spacing 160/size 14，应用约 5s（缓存热）。

### L4 补充（2026-11-26）

- `labels_override.yaml` 增加 `transit` 列表，字段同 roads（name/text/spacing/size/show）；
- 自动 `transit-line-name` 层按名隐藏，manual 地铁线每条独立 symbol 层；
- 编辑器“地铁标签”面板：4/9/16 号线，勾选手动、改文字/间距/字号；
- 点标签面板新增“恢复自动”：把当前标签的 text/size/angle/offset/lonlat/show 写回基础值；
- 标签列表增加类型筛选（water/area/sight/food…），避免 41 条混在一起。
- 实测 16 号线 spacing 200 应用约 7s。
