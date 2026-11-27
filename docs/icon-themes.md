# 主题化 POI 图标

POI 图标不再固定白底。主题 JSON 的 `icons` 块决定圆底/描边/glyph 颜色和风格（badge / ring），构建时生成到：

```text
assets/amap-icons/themes/<theme>/badge/badges/*.png
assets/amap-icons/themes/<theme>/ring/badges/*.png
```

## 当前三套

| 主题 | 风格 | 圆底 | 描边 | glyph |
| --- | --- | --- | --- | --- |
| Mediterranean | badge | `paper` | `muted` 60% | 分类色 |
| Paper & Ink | badge | `paper` | `ink` 55% | 分类色 |
| Midnight Blue | badge | `building` 92% | `ink` 55% | 金色单色；餐饮 `accent` |

`Midnight Blue` 的 `icons`：

```json
"icons": {
  "style": "badge",
  "fill": "building",
  "stroke": "ink",
  "stroke_alpha": 0.55,
  "stroke_width": 1.5,
  "opacity": 0.92,
  "glyph": "mono",
  "glyph_color": "#E8C766",
  "category_overrides": {"food": "accent"}
}
```

`fill` / `stroke` / `glyph_color` 可以写主题角色名（`paper`、`ink`、`accent`…）或 `#RRGGBB`。

## 生成

```bash
python tools/build_amap_icons.py --all-themes          # badge + ring
python tools/build_amap_icons.py --theme midnight_blue --style ring
python tools/build_amap_icons.py                        # 旧版全局白底，保留兜底
```

`ring` 是透明底 + 主题描边圆，适合深色主题；`badge` 是实心圆底，A3 小尺寸更稳。

## 使用

```bash
# 临时用 ring
wayfolio build --paper a3 --basemap vector --place beijing/haidian/zizhuyuan \
  --theme midnight_blue --icon-style ring --out cache/midnight_ring.pdf

# 编辑器：主题面板 → 图标风格 → 跟随主题 / 圆形徽章 / Ring
```

`--icon-style auto`（默认）跟随主题 JSON 的 `icons.style`；编辑器里的选择写进 `theme_override.yaml` 的 profile：

```yaml
profiles:
  midnight_blue:
    icon_style: ring
```

## 渲染与图例

- `VectorProvider` 按 `theme + style` 选 `iconDir`，`fallbackIconDir` 兜底线路/站徽/未生成的类别；
- `render-one.cjs` 先查主题目录，缺文件再回退 `assets/amap-icons/badges/`；
- `build.py` 把 `legend.yaml` 里的 `assets/amap-icons/badges/*` 重写成主题目录，图例和地图不会一深一浅；
- 站徽（`station-*`）和线路标签底（`line-label-pill`）也会按主题重着色：白底→主题底，浅灰边→主题描边，深蓝列车 glyph→主题 glyph；官方线路色 pill（4/9/16）保持不动；
- 编辑器预览的图例路径也会按 `IR.meta.config.icon_theme` 重写，不再只在正式 build 里生效；
- 缓存 key 的 `icon_tag` 包含主题 id、风格和图标文件内容，换主题/换风格会自动重绘。

## 新增主题

1. 在主题 JSON 加 `icons`（可参考 Midnight）；
2. `python tools/build_amap_icons.py --theme <id> --style both`；
3. 重出 A3/A0 对比；
4. 没有 `icons` 的主题会退回 badge + 分类色 + 全局图标目录。

## 测试

`tests/test_icons.py` 覆盖 preset、badge/ring 目录、图例路径改写和 theme profile 的 `icon_style` 往返。
