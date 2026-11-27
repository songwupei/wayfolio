# 图例逐项显隐

图例可见性是**全局**的，写在 `legend.yaml`；主题级的自动隐藏仍走 `theme_override.yaml` 的 `legend_hidden`。
图例开关**不联动地图图层**（图例只是图例），地图显隐继续由“图层”页签控制。

## 三层结构

```yaml
legend:
  show: true
  title: 图例
  title_show: true          # 新增：总标题显隐

  grid:
    show: false
    label: 网格格线         # 编辑器可改文字

  levels:
    show: true
    items:
    - label: 一级 POI
      show: false           # 新增：逐项
      levels: [1]

  categories:
    show: true
    title: POI 分类 / Categories
    title_show: true        # 新增：分组标题显隐
    items:
    - label: 景点
      show: true

  transit:
    show: true
    title: 地铁 / Metro
    title_show: true        # 新增：分组标题显隐
    items:
    - label: 4号线
      show: true

  boundary:
    show: false
    label: 公园边界
```

- `show: false` 的分组不渲染；分组内所有条目都隐藏时，该组自动收起。
- 所有分组都收起、总标题也隐藏时，图例底板自动隐藏。
- `title_show: false` 时跳过标题和标题后的 `title_gap`；不会留下空洞。
- 分类/地铁/边界只看**图例自己的** `show`，不再依赖地图的 `amap_pois` / `transit` / `boundary`。

## 编辑器

“图例”面板：

- 显示图例 / 显示总标题 / 总标题文字；
- 全部显示 / 全部隐藏；
- 通用：网格格线（含文字）、POI 等级（逐项）、公园边界（含文字）；
- POI 分类：分组开关、标题开关、标题文字、每个分类；
- 地铁：分组开关、标题开关、标题文字、每条线路。

## 间距联动

- `line_spacing` 仍是图例总倍率；
- `title_gap_mm` 只在总标题可见时生效；
- `group_gap_mm` 在每个分组前生效；标题隐藏时不再额外加 `1.2mm`；
- 空组收起后，后续分组自动上移，图例底板高度由 Typst 自动测量。

## 不做

- 不把图例隐藏联动到地图图层；
- 条目拖拽排序、逐项字号/图标覆盖留到下一阶段；
- 按主题分别控制图例结构暂不做，主题级只保留自动 `legend_hidden` 掩码。
