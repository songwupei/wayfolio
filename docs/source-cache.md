# 矢量源数据缓存（区域包）

外部 SinoGDB GPKG 在 `/mnt/...`，接不接盘会直接影响 `--basemap vector` 的构建。
源包把“项目要用的那一小块”提前切成 FlatGeobuf，放到 `cache/sources/`，之后分类、等级、主题、纸型切换都不再读外部盘。

## 为什么不是 0.02° GeoJSON 瓦片

实测北京西 60km²：

| 数据集 | 要素数 | FGB 体积 |
| --- | ---: | ---: |
| roads | 6,173 | 1.55 MB |
| landuse | 1,556 | 0.52 MB |
| water | 45 | 0.06 MB |
| building | 6,156 | 1.85 MB |
| 合计 | 13,930 | ~4.0 MB |

- 一次切包约 28 秒（页缓存热时更快）；
- FGB 按 bbox 查询带空间索引，紫竹院 bbox 读 roads 约 6–82ms，GPKG 约 2.8s；
- FGB 返回完整几何，最后只在页面 bbox 裁一次；按 0.02° 瓦片裁会把跨页道路、多边形切断，道路名 `label_ok` 也会从全局排序退化成每片各排各的；
- 60km² 只要 4 个文件，瓦片则是几十到几百个小文件，原子更新和清理都更麻烦。

区域继续放大也可控：210km² 的包约 15.6MB、70 秒。等以后地点分散到多城市，再把存储单元换成 0.1° cell 即可，`SourcePack` 读取接口不变。

## 目录

```text
cache/sources/beijing-west/
  current -> gen-20261127-121600-7a81001b/
  gen-20261127-121600-7a81001b/
    manifest.json
    roads.fgb
    landuse.fgb
    water.fgb
    building.fgb
```

- 构建先写 `cache/sources/.tmp/`，完成后整目录 rename，再原子切换 `current`；
- 读端先解析 `current`，永远看不到半代包；
- 默认保留最近 2 代，`current` 永不删；
- `cache/sources` 在 `.gitignore` 的 `cache/*` 下，不进 Git。

## 区域配置

`config/source_regions.yaml`：

```yaml
version: 1
regions:
  beijing-west:
    bbox: [116.27, 39.88, 116.35, 39.96]
    note: 紫竹院 / 玲珑塔 / 莲花池一带
  beijing-central:
    bbox: [116.385, 39.947, 116.407, 39.961]
    note: 青年湖 / 安定门一带
```

区域 bbox 必须完整包含地点的**页面 bbox**（planner 会按纸型比例微调，通常比公园 bbox 稍大）。
新地点超出时，先加区域或扩 bbox，再 `source pack --refresh`。

`config/vector.yaml`：

```yaml
source:
  regions: config/source_regions.yaml
  cache_dir: cache/sources
  mode: auto     # auto | pack | gpkg
```

- `auto`：有包用包，没有回退外部 GPKG 并警告；
- `pack`：必须有包，没有就报错并给出构建命令；
- `gpkg`：调试用，总是读外部盘。

## 命令

```bash
# 构建/复用（源指纹没变就 no-op）
wayfolio source pack --region beijing-west

# 强制重建
wayfolio source pack --region beijing-west --refresh

# 看包代、体积、源状态
wayfolio source status

# 检查源包是否落后于外部 GPKG；stale/missing 退出码 1
wayfolio source check
wayfolio source check --strict   # 源不可用也算失败
```

## manifest 与刷新

`manifest.json` 记录：

- `schema` / `region` / `bbox` / `generation` / `created_at` / `tag`；
- 每个数据集的源文件 `path`、`size`、`mtime_ns`、GPKG `gpkg_contents.last_change`；
- 每个 FGB 的 `file`、`features`、`bytes`、`sha256`、`columns`。

`last_change` 比文件 mtime 可靠，`source check` 不用读 3.5GB 几何就能判断源是否变化。
刷新策略是手动的：构建时发现源变化会重建；`source check` 只报告，不自动改图，避免视觉基线无声漂移。
构建期间会前后各取一次源指纹，源文件在构建中被改写会直接失败，不会写出半新半旧的包。

## 与渲染缓存的关系

- **源包**：区域级共用，4 个地点/纸型/主题都读同一份；
- **底图 PNG**：`cache/vector/<hash>` 仍按 bbox + 主题 + display 内容寻址。不同 bbox/主题各一张，这是渲染缓存，不是源数据重复。

`VectorProvider` 的缓存 key 现在包含：

```text
src<source_tag>    # 区域包 generation + 各 FGB sha256；或 GPKG 指纹
ds<datasets_tag>   # vector.yaml 的 datasets 配置 hash
```

源包刷新后旧 `basemap.png` 会自动失效，不会拿旧图复用。

## 要素顺序

FlatGeobuf 带 Hilbert R-tree，读出来是空间索引顺序；MapLibre 的标注碰撞和同几何多边形的叠色都依赖要素顺序。
构建时写入 `__wayfolio_order`（GPKG 区域读取顺序），读取时按它排序并删除该列。这样源包和直接读 GPKG 的渲染结果逐像素一致（已用紫竹院 A3 对照验证）。

## 许可

SinoGDB 派生数据默认只放 `cache/sources`，不提交、不再分发。若要把包归档进 Git，需要先确认 SinoGDB 许可和仓库可见性；当前实现没有提供自动 `--export`。

## 限制

- 区域 bbox 必须覆盖页面 bbox，否则回退 GPKG；`source pack` 不会自动扩区域。
- 源包是机器本地缓存，换机器要重新接盘切一次。
- `source check` 只能比较源文件指纹，不能判断上游数据内容是否“更好”；是否刷新由人决定。
- `cache/vector` 的渲染缓存已补 per-render manifest 与 `cache prune`，见 [docs/cache-prune.md](cache-prune.md)。

## 已核对的北京西三地点

`beijing-west` 区域按三个公园 bbox 对比源包与直接读 GPKG，要素数全部一致：

| 地点 | roads | landuse | water | building | 结论 |
| --- | ---: | ---: | ---: | ---: | --- |
| 紫竹院 | 292 | 47 | 5 | 109 | A3/A0 `plan` + A3 PDF `verify` 通过 |
| 玲珑塔 | 24 | 5 | 1 | 0 | A3 `plan` 通过，`source.json` = pack |
| 莲花池 | 377 | 58 | 1 | 117 | A3/A0/A4 整版 + 断盘 A3 通过 |

莲花池已用公园 landuse 面建 `boundary.geojson`、高德 POI、一日 trip 接入 `data/places.yaml`；A3/A0/A4 均整版出图并 `verify` 通过，A3 在 GPKG 路径改成 `/nonexistent` 时仍能构建，验证源包离线可用。数据为初版，边界需目视复核。

## 2026-11-28：玉渊潭 / 青年湖

- `beijing-west` 原有 bbox 覆盖玉渊潭；A3/A0/A4 均直接读源包。
- 青年湖在东城，新增 `beijing-central`（0.31 MB，4 个数据集），A3 重出时 `source.json` = pack，不再回退 GPKG。
- 两园 A3/A0/A4 均已整版出图并 `verify` 通过；青年湖 A4 有 10 页、玉渊潭 A4 有 12 页。

## 2026-12-08：SinoGDB 2026.11.02 + 新盘布局

- 数据盘重做为 ext4，布局改为 `/mnt/xinjiajuan/Data/SinoGDB/{releases,work,current}`；
  `current -> work/2026.11.02`。旧的 `SinoGDB-PackSet_gpkg_20260208/` 路径已失效。
- `config/vector.yaml`、`tools/build_transit.py`、`run.sh`、`tools/vector/export.py`
  全部改读 `current/`；图层名同步：`roads` / `landuse_polygon` / `water_polygon` / `building`。
- `wayfolio source pack --refresh` 重建 `beijing-west`（3.82 MB）与 `beijing-central`（0.30 MB）；
  `source check` 两区 ok。
- 紫竹院 A3/A0/A4 三套 edition 在新源包上重出，10 个产物 `verify` 全过；
  其余四园（玲珑塔/玉渊潭/莲花池/青年湖）A3/A0/A4 也全部重出，五园共 16 份 edition 报告全部 ok/verify。
- 新盘多出 `SinoGDB-Transport-latest.gpkg`（`transport_point`），为公交站图层留了数据基础。
