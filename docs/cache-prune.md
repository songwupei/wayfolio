# 渲染缓存清理（cache/vector）

`cache/vector/<key>/` 是矢量底图的渲染缓存：每个 bbox + 像素尺寸 + 主题 + POI/标签/源包组合一张 `basemap.png`。
它和 `cache/sources` 的源数据包是两回事：源包只切一次、全区域共用；渲染缓存会随主题/纸型/显示组合增长。

## manifest

每次 `VectorProvider.fetch` 都会写 `<key>/manifest.json`：

```json
{
  "kind": "vector-basemap",
  "key": "…",
  "bbox": [116.303, 39.936, 116.320, 39.945],
  "px": [2303, 1577],
  "dpi": 150.0,
  "theme": "mediterranean_summer_plus",
  "source": {"mode": "pack", "region": "beijing-west", "generation": "gen-…"},
  "created_at": "…",
  "last_used": "…"
}
```

缓存命中也会刷新 `last_used`，所以 prune 能识别“最近还在用”的目录。
旧目录没有 manifest：无法判断同组，扫描时各自成组，只受 `--max-gb` 的总量 LRU 约束，不会因为“同 bbox 超过 3 份”被误删。

## 命令

```bash
# 看目录数、体积、最大目录
wayfolio cache status

# 默认 dry-run：每组保留最近 3 份；不传 --max-gb 就只按组保留
wayfolio cache prune

# 再加总大小上限；从最旧开始删，最近 10 分钟内的目录不删
wayfolio cache prune --max-gb 1.5 --keep 3 --protect-minutes 10

# 确认后执行
wayfolio cache prune --max-gb 1.5 --yes
```

策略：

1. 同一 `(bbox, px)` 组保留最近 `--keep` 份；缓存命中会更新 `last_used`，所以常用的主题不会被误删。
2. 如果设了 `--max-gb`，按总大小继续从旧到新删非保护目录；`--keep` 是目标，不是硬下限。
3. `--protect-minutes` 内的目录不删，避免删掉正在渲染/刚生成的图。
4. 只处理 `cache/vector` 的直接子目录且必须含 `basemap.png`；**绝不碰 `cache/sources`、`cache/editor` 或其他缓存**。

## 实测

当前仓库：

```text
渲染目录 384 个，合计 647.8 MB
cache prune --max-gb 0.5（dry-run）：计划删 118 个目录，释放 135.6 MB，剩余 511.8 MB
```

真正执行前建议先跑 dry-run 看列表。

## 渲染 key 版本

`src/wayfolio/basemap/vector.py` 里有 `RENDER_VERSION`。只有会改变底图像素的改动才 bump；不再 hash `vector.py` 本身，避免无关代码改动把整份渲染缓存作废。
`render.html` / `render-one.cjs` 仍然按内容 hash 自动失效。
