# AMap-style POI icons

白圆底 + Font Awesome 6 Free glyph，用于 vector 底图 POI 图层和 A0 图例。

## 目录

```text
manifest.yaml          # 类别 → glyph / 颜色 / 文件
badges/*.png           # 旧版全局白底徽章（兜底）
themes/<theme>/
  badge/badges/*.png   # 主题化实心圆徽章
  ring/badges/*.png    # 主题化透明底 ring
source/fa6-*.svg       # Font Awesome 原始 SVG
```

当前十类：`sight / food / parking / bus / toilet / shop / entrance / service / bridge`；
另有 `lines/m2.png`、`m4.png`、`m8.png`、`m9.png`、`m10.png`、`m16.png` 地铁线路图例色条。

## 授权

- Icons: Font Awesome Free 6.7.2, **CC BY 4.0**
- Fonts: **SIL OFL 1.1**
- Code: **MIT**
- Copyright Fonticons, Inc. — https://fontawesome.com/license/free

发布时在 README 或图末保留一行：

```text
POI icons: Font Awesome Free (CC BY 4.0)
```

## 增加一个新类别

1. 从 https://fontawesome.com/icons 下载对应 **Free / Solid SVG**，放到 `source/fa6-<key>.svg`。
2. 在 `manifest.yaml` 的 `badges:` 下追加：

```yaml
  museum:
    file: badges/museum.png
    source: source/fa6-museum.svg
    glyph: building-columns
    color: "#7A4A2A"
```

3. 生成全局兜底和主题徽章：

```bash
python tools/build_amap_icons.py
python tools/build_amap_icons.py --all-themes
```

4. 在 `config/poi_layers.yaml` 中给对应类别加：

```yaml
  museum:
    icon: badges/museum.png
```

5. 重出 vector：

```bash
wayfolio build --paper a0 --basemap vector --route amap \
  --place beijing/haidian/zizhuyuan
```

## 地铁颜色

北京地铁官方近似色保存在：

```text
assets/beijing-subway-colors.json
```

`lines/*.png` 和 `transit.yaml` 的线路色都从这里取。

## 样式约定

- 128×128 PNG，白圆 `r=56`，1.5px 淡灰描边；
- glyph 约 64×64，居中，单色；
- 地图上通过 MapLibre `icon-size` 缩放，不直接改 PNG 尺寸；
- 主题化图标由 `themes/<theme>/{badge,ring}/badges` 提供，深色主题不再用白圆底；
- 生成：
  ```bash
  python tools/build_amap_icons.py --all-themes
  ```
  主题配置见 `themes/vector/<theme>.json` 的 `icons` 块和 `docs/icon-themes.md`。

## 与高德原图的关系

高德地图瓦片里的 glyph 是高德自绘 sprite，本目录是 **AMap 风格重绘**，不是高德原图；这样清晰度、主题适配和授权都更干净。
