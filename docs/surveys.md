# 调查档案（surveys/）

> 一次实地调查 = 一个文件；`place.yaml` 是金标准；渲染层自动合并，构建过程不分配编号。

## 1. 为什么拆

以前牌面数据（labels / anchors / sources / legend / candidates）散在
`reference/<board>/` 的 4 个 YAML/CSV 里，再由 `board_import.py` 一次性追加进
`place.yaml`。问题是：

- 第二次调查没有地方放，只能继续往 `place.yaml` 里堆；
- 调查证据（原件 EXIF、牌面百分比）和生效数据（坐标、等级、显示开关）混在一起；
- 构建时 `place.yaml` 里既有金标准，也有自动导入的候选，人工修改和机器生成分不清。

现在分三层：

```text
Zizhuyuan/
  place.yaml                    # 金标准：人工策展、改等级/名字/显示开关
  surveys/
    2026-12-06_xiaodongmen.yaml # 一次调查一个文件（照片信息 + 抄录 + 标定 + 候选）
    2027-xx-xx_xxx.yaml         # 以后调查一次多一个
  reference/
    2026-12-06_xiaodongmen/     # 牌面缩略图、notes、图例映射表（证据，不参与渲染）
```

## 2. 合并规则

渲染时 `load_park()` 读 `place.yaml`，再按文件名顺序合并 `surveys/*.yaml`
的 `candidates`，规则固定：

| 情况 | 处理 |
| --- | --- |
| `place.yaml` 与 survey 同 id | **place 整条覆盖**（等级、名字、显示开关以金标准为准） |
| survey 新点 | 自动补入；id 必须是导入时冻结的 P 编号 |
| 候选缺 id | 构建报错，提示先跑 `board_import.py --apply`；构建期不再分配编号 |
| 候选 level 1 | 降为 level 2 并告警；要上挂图必须在 `place.yaml` 显式写 level 1 |
| 同名且 ≤ 25 m | 视为同一点：只补 `name_en` / `aliases`，记 warning，不新增 |
| 同名但 > 25 m | 两个点都保留（可能是同名不同物） |
| 两个 survey 用同一个 id | 报错 |
| 非法 schema / 非 mapping | 报错，并指出文件名 |

合并后的 POI 列表仍走原来的 `ParkFile` 校验：id 唯一、在公园 bbox 内、
`parent` 存在；然后才交给 planner / Typst。

## 3. 编号（P 编号）生命周期

1. **导入时分配**：`board_import.py --apply` 从 `place.yaml` + 所有 survey 的
   现有编号里取最大值，往后分配；
2. **写回 survey 并冻结**：候选条目和对应 `labels[].poi` 一起写回，YAML 注释保留；
3. **构建时只读**：`survey.py` 发现候选缺 id 直接报错，不会静默补号；
4. **永不回收**：删除一个 POI 后编号留空，不把 P50 再发给新点，避免旧索引串页。

## 4. 调查档案字段

```yaml
schema: wayfolio/survey@1       # 必填
id: 2026-12-06_xiaodongmen      # 必填，建议日期_地点
place: beijing/haidian/zizhuyuan
kind: guide-board               # guide-board / sign / gps-track / ...
captured_at: "2026-12-06T10:42:22+08:00"
collector: songwp

source:    {path, sha256, bytes, format, width, height, exif}   # 原件证据
artifacts: [{file: 2026-12-06_xiaodongmen/board-thumb.jpg}]     # 派生缩略图
board:     {title_zh, title_en, location_guess, north, phones}
panel:     {origin_px, size_px, area_share, csv_x_pct, csv_y_pct}
quality:   {zh_label_height_px, verdict, issues}
legend:    [{seq, zh, en, board_icon, kind, decision, legend_label, note, done}]
labels:    [{seq, zh, en, category, x_pct, y_pct, poi, match, note}]
anchors:   [{zh, x_pct, y_pct, lonlat, source}]                 # 仿射标定
sources:   {名称: {lonlat, source, source_id}}                  # 有现成坐标的点
kind_fallback: {dock: service, ...}
kind_override: {科普小屋: shop, ...}
candidates: [POI 结构]                                          # 待合并的 POI
publish:   {can_publish: false}
notes: |
  ...
```

- `labels[].poi` 是牌面标签与 POI 的唯一连接键；导入后回填；
- `candidates` 的字段与 `place.yaml` 的 POI 同构（`name` 也接受 `zh`），
  `gcj` 缺省时由 `lonlat` 自动换算；
- `publish.can_publish: false` 时，`redact_for_public()` 会裁掉
  `source.path`、`source.exif`、`artifacts`，公开包只带派生数据；
  牌面设计版权归公园，原图永不入库。

## 5. 工具

```bash
# 试算：只打印新增候选，不写文件
.venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan

# 冻结编号并写回 survey（同时回填 labels[].poi / match）
.venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan --apply

# 校验：候选 vs 牌面反算 / 坐标源，坐标差 > 2m 报错
.venv/bin/python tools/board_import.py --place beijing/haidian/zizhuyuan --check

# 牌面 15 类图例 → kind / legend.yaml 映射表
.venv/bin/python tools/legend_map.py --place beijing/haidian/zizhuyuan --check
.venv/bin/python tools/legend_map.py --place beijing/haidian/zizhuyuan   # 写 reference/<survey-id>/
```

`board_import.py` 的两档规则：

- **A 档**：`sources` 里有现成坐标（OSM / 高德）→ level 2，直接可见；
- **B 档**：只有牌面百分比 → 用 5 个 anchor 拟合仿射，level 3 +
  `show_icon: false`，默认不上图，`--labels all` 时作校对池。

出入口是人工确认的骨架，不自动导入（`GATES` 跳过）；需要时直接写进
`place.yaml`。

## 6. 新增一次调查

1. 在 `surveys/` 新建 `<日期>_<地点>.yaml`，填 `schema` / `id` / `source` /
   `board` / `panel` / `quality` / `legend` / `labels` / `anchors`；
2. 有现成坐标的点写进 `sources`，其余靠 anchors 反算；
3. 跑 `board_import.py` 试算，确认 A/B 档数量与残差；
4. `--apply` 冻结编号，检查 `labels[].poi` 是否回填；
5. 在 `place.yaml` 里给要上挂图的点显式写 `level: 1`（可选）；
6. `board_import.py --check`、`legend_map.py --check`、单测、一次 stub 构建；
7. 牌面缩略图/notes 放 `reference/<survey-id>/`，不要放回 `surveys/`。

## 7. 手工校正坐标怎么办

`--check` 用 `labels` + `sources` 反算，容差 2 m。**手工挪过点**就会报错，
这是故意的：调查档案是证据，不能悄悄改。正确做法二选一：

- 改 `sources` 里的坐标（有更准的来源），或修正 `labels` 的牌面百分比；
- 承认牌面是示意：在 `notes` 写清偏移原因，并接受 `--check` 的报警，
  或把该点从 `candidates` 移到 `place.yaml`（金标准只受人工维护）。

## 8. 变更记录

- **2026-12-08**：`reference/2026-12-06_xiaodongmen.survey.yaml` →
  `surveys/2026-12-06_xiaodongmen.yaml`；`place.yaml` 的 26 条牌面补录
  （P50–P75）移出，由运行时合并；`board_import.py` / `legend_map.py`
  改为直接读 survey；删除 `reference/2026-12-06_xiaodongmen_board/` 下的
  labels.csv / import_sources.yaml / legend_map.yaml / candidates.yaml / meta.yaml。
  合并逻辑见 `src/wayfolio/survey.py`，单测 `tests/test_survey.py`。
