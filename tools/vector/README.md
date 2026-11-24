# 矢量底图工具（B1）

GPKG → GeoJSON → MapLibre(Chromium) → PNG。输出给 `wayfolio` 的 `vector` provider。

## 依赖

```bash
# Python（在仓库根目录）
uv pip install --python .venv/bin/python geopandas pyogrio shapely

# Node（本目录）
npm --cache "$PWD/.npmcache" i maplibre-gl playwright-core
```

`node_modules/` 与 `.npmcache/` 已 gitignore，换机器需重装。

## 文件

| 文件 | 作用 |
| --- | --- |
| `export.py` | 按 IR 的 global bbox 导出 land/water/building/road 四层 GeoJSON |
| `render-one.cjs` | 参数化渲染：bbox、像素、dataDir、输出路径 |
| `render.html` | MapLibre 样式（公园/水面/建筑/道路/路名） |
| `gen-glyphs.mjs` | 用 fontnik 生成 IBM Plex Sans 的 0–255 / 256–511 PBF |
| `server.mjs` | 本地静态/字形服务（调试用） |
| `out-spike.png` | 第一版样张 |

## 复现

```bash
cd tools/vector
node gen-glyphs.mjs
python ../../.venv/bin/python export.py
node render-one.cjs '{"bbox":[116.3072,39.9339,116.3203,39.9488],"width":1028,"height":1541,"dataDir":"data","out":"out-spike.png"}'
```

注意：

- 数据是 WGS84，**不要**传高德 GCJ-02 的 bbox，否则整体偏移约 500m；
- 中文由 `localIdeographFontFamily: "LXGW WenKai"` 走本机字体；拉丁由 IBM Plex Sans 的 PBF；
- 301/302 细节参考 `docs/config-spec.md` 的 `vector.yaml`。
