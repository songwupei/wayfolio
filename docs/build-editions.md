# Edition 批量构建

`wayfolio build-set` 按 `config/editions.yaml` 一次生成多底图 / 多 DPI。默认 `./run.sh` 跑 A3 四件套：

```text
vector 150dpi + osm 150dpi + amap 150dpi + vector 300dpi
```

## 命令

```bash
./run.sh                                      # edition a3（四件套）
./run.sh a0                                   # A0：vector/osm/amap 三版
./run.sh a4                                   # A4：vector/osm/amap 三版
./run.sh print                                # 只出 A3 vector 300dpi
./run.sh portfolio-en-a3                      # 英文作品集 A3（paper_ink，完整标题卡）
./run.sh portfolio-en-a4                      # 英文作品集 A4 册子

PLACE=beijing/haidian/yuyuantan ./run.sh      # 换地点
ONLY=osm,vector ./run.sh                      # 只跑指定底图
STRICT=1 ./run.sh                             # 任一版本失败即非零
./run.sh single a3 mediterranean_summer_plus 150   # 旧单版入口

wayfolio build-set --edition a3 --place beijing/haidian/yuyuantan --dry-run
```

`run.sh` 负责：加载高德密钥、刷一次 `transit.yaml`（外部盘缺失时跳过）、调用 `build-set`。
直接调用 `wayfolio build-set` 时不会自动刷 transit，也不会读取 secrets 文件；需要先在 shell 里 `source`。

## 配置

`config/editions.yaml`：

```yaml
version: 1
default: a3
editions:
  a3:
    paper: a3
    items:
      - {basemap: vector, dpi: 150, theme: mediterranean_summer_plus, required: true}
      - {basemap: osm, dpi: 150}
      - {basemap: amap, dpi: 150}
      - {basemap: vector, dpi: 300, theme: mediterranean_summer_plus, required: true}
```

- `theme` 只能用于 `vector`；
- `dpi=150` 不加后缀，其他 DPI 自动加 `_<dpi>dpi`；
- `required: true` 的项失败 → 退出码 1；可选项失败只警告；
- `labels: all`、`lang: en`、`poster_title` 可按项覆盖。

英文作品集是单独的 edition，不改默认 A3：

```yaml
  portfolio-en-a3:
    paper: a3
    items:
      - {basemap: vector, dpi: 300, theme: paper_ink, lang: en, poster_title: full, required: true}
  portfolio-en-a4:
    paper: a4
    items:
      - {basemap: vector, dpi: 150, theme: paper_ink, lang: en, required: true}
```

产物名会把语言插在主题前：`vector_en_paper_ink.pdf`、
`vector_en_paper_ink_300dpi.pdf`。

## 产物

```text
out/<Place>/<paper>/vector_<theme>.pdf
out/<Place>/<paper>/osm.pdf
out/<Place>/<paper>/amap.pdf
out/<Place>/<paper>/vector_<theme>_300dpi.pdf
out/<Place>/<paper>/build-report-<edition>[-<only>].yaml
```

报告记录每项的命令、耗时、页数、大小、verify、错误；可选项失败不会中断后续项。

## DPI 与瓦片上限

- `vector`：300dpi 有真实细节，A3 印刷版用 300。
- `amap`：瓦片 z18 封顶，A3 150dpi 已接近真实细节上限；300dpi 只是放大。
- `osm`：z19，A3 300dpi 可以多抓一层瓦片；默认先不排，避免文件和时间翻倍。

## 失败与退出码

| 情况 | 行为 | 退出码 |
| --- | --- | --- |
| required（vector）失败 | 继续跑其余项，报告标记 | 1 |
| 仅 optional（osm/amap）失败 | 继续，报告标记 | 0 |
| `STRICT=1` / `--strict` | 任一失败 | 1 |
| `--dry-run` | 只打印命令，不写报告 | 0 |

## 实测（玉渊潭 A3）

| 场景 | 总耗时 | 说明 |
| --- | ---: | --- |
| 冷缓存 | 135.5s | OSM 89.8s、AMap 30.9s、vector 8.4s + 6.0s |
| 热缓存 | 28.6s | vector 4.4s、OSM 7.8s、AMap 10.5s、vector 300 5.7s |

## 已知限制

- `out/manifest.yaml` 现在只做多地点索引；每个地点的完整清单在 `out/<Place>/manifest.yaml`，优先读 `build-report-<edition>.yaml` 的 verify/耗时，历史产物按文件名推断；`--only` 会写带底图后缀的单独报告。
- `build-set` 用子进程调用 `wayfolio build`，每次重新解析 place；路线缓存和瓦片缓存会复用，开销主要在首次抓瓦片。
- 报告不记录 AMap/OSM 瓦片的抓取时间或缺失瓦片数；视觉异常仍需目视检查。
