# 主题 profiles（v3）

> A1：数据结构 + 迁移 + 切主题原子写；图层面板与图例掩码在 A2/A3 接入。

## 文件

`data/<place>/theme_override.yaml`：

```yaml
version: 3
active: midnight_blue
profiles:
  mediterranean_summer_plus:
    palette: {}
    display:
      a3: {完整快照}
      a0: {完整快照}
    legend_hidden: []
  midnight_blue:
    palette:
      water: "#2F6F8F"
    display:
      a3: {完整快照}
      a0: {完整快照}
    legend_hidden:
      - category:food
```

- `palette` 只存覆盖色，未改的继承主题 JSON；
- `display` 每个纸型完整快照；
- `legend_hidden` 只存隐藏 key，不复制图例内容；
- `active` 是默认构建/导出主题；命令行显式传 `--theme` 时以显式主题为准。

## 读取

- 旧版 `{version:1, theme, palette}` 自动迁移为内存 v3；
- 缺文件 → active 用 CLI 主题，profiles 为空；
- 编辑器加载时如果 active 缺失，会以当前主题创建 profile，并补齐 a3/a0 的 display 快照（先不写盘，保存/切主题时落盘）。

## 切换主题

```text
1. 从 docs 读 profiles
2. 当前 profile 写入当前生效的 a3/a0 display
3. 目标 profile 不存在 → 创建；palette 用主题基础色；display 复制当前生效
4. 用目标 profile 临时文件构建 IR
5. 构建成功后原子写 theme_override.yaml
6. 更新 active/docs，重建预览
7. 保存状态：theme 部分立即落盘，layout/labels 仍按原 pending
```

A1 目前写盘发生在“构建成功后、session.rebuild 前”；构建失败时的回滚细节留到 A4 加固。

## 构建

`make_ir` 读取选中主题的 profile：

- 主题 = 显式 `--theme`，否则 active；
- palette = profile.palette；
- display = 基础 display + profile.display[paper]；
- 旧 v1 仍可构建。

## 编辑器 API/UI

- 色板补丁写到 `/theme/profiles/<active>/palette/<key>`；
- `/api/theme` 切换 profile；
- `state.options.theme` 与 `docs.theme.active` 一致；
- `legend_hidden` 字段已保留，A2 接入自动隐藏。

## 测试

- `tests/test_theme_profiles.py`：v1 迁移、v3 读取、写回；
- 隔离端口实测：
  - 无文件启动 → active 默认主题，a3/a0 display 快照生成；
  - 切 Midnight → 写 v3；
  - 改午夜水色 → 切回默认 → 再切午夜，水色恢复 `#2F6F8F`；
  - pending 只剩 layout 等改动，不再包含 theme。

## A2：legend_hidden 自动隐藏

### 图层 key

图例项通过 `layer` 映射到地图图层：

```yaml
categories.items:
  - {label: 景点, category: sight, layer: poi.category.sight}
  - {label: 地铁站, layer: transit.stations}
levels.items:
  - {label: 一级 POI, levels: [1], layer: poi.level.1}
  - {label: 二级 / 三级 POI, levels: [2,3], layer: poi.level.2-3}
transit.items:
  - {label: 4号线, line: M4, layer: transit.line.M4}
grid.layer: grid
boundary.layer: boundary
```

`legend_hidden` 存这些 key，不改共享 `legend.yaml` 的 show。

### 构建/预览

- `make_ir` 读取选中主题的 profile，`apply_hidden()` 后写 `legend_content`；
- `PreviewSession.update` 同样应用当前 profile mask；
- 图例内容保持共享，只是渲染时覆盖 show。

### 切主题自动隐藏

- 目标 profile 的 display（a3/a0 任一）不可见的基础图例项，写入 `target.legend_hidden`；
- 写入后构建/预览，图例不会再显示图上没有的项；
- 状态接口返回 `legend_hidden` / `legend_conflicts`；
- 图例编辑器顶部显示“当前主题自动隐藏：…”。

### 验证

- 单元：key 映射、apply、conflicts、mask 后 conflicts 为空；
- 隔离实测：目标主题只显示 sight → 自动隐藏 bus/food/parking/shop/toilet/boundary；
- A3 构建 + verify 通过；渲染图例只剩“景点/地铁站”。

## A3：图层页签与地图过滤

### 四页签

```text
版式 / 标签 / 图层 / 主题
```

- 版式：标题卡、图例、页脚/出处；
- 标签：标签列表、道路标签、地铁标签；
- 图层：POI、分类、等级、水系/区域名、地铁/线路/站点、网格/边界/路线、P POI；
- 主题：主题选择、色板、应用配色。
- 会话（地点/纸型）始终可见。

### 图层数据

```yaml
display:
  a3:
    amap_pois: true
    amap_poi_categories: [sight, food, parking, bus, toilet, shop]
    amap_poi_levels: [1, 2, 3]
    amap_labels: true
    transit: true
    transit_lines: [M4, M9, M16]
    transit_stations: true
    grid: false
    boundary: false
    trip: false
    pois: false
```

- 图层面板写 **当前主题 profile** 的 `display`，不写全局 `display.yaml`；
- 分类/线路过滤在 `VectorProvider` 完成，需要重建底图（约 5–20s）；
- 网格/边界走 Typst，预览约 0.3–0.6s；
- 关图层时把对应 `layer` key 写入 `legend_hidden`，避免图例超过图层。

### 图例反向保护

- 图例里打开一个地图未显示的项时，确认后同时打开对应图层；
- 取消则恢复 checkbox，不创建不一致状态。

### 验证

- 四页签切换、卡片隐藏、图层显示均通过 Playwright；
- `amap_poi_categories=[sight]` 时缓存只含 34 个 sight POI；
- `transit_lines=[M4]` 时 transit.geojson 只剩 M4 线/站点；
- 网格图层切换约 0.3s，分类过滤重建约 10s；
- A3 build + verify 通过，98 条单测全绿。

### 未完成

- 铁路 rail 数据/过滤；
- 图例反向保护的自动化测试；
- ~~草稿导出（A4）~~：已支持 `wayfolio build --draft` / `DRAFT=1 build_one.sh`，输出 `*_draft.pdf` 并加 DRAFT 水印；强制切换会先把未保存文档备份到 `cache/editor/<place>/<paper>/pending_backup.yaml`。
