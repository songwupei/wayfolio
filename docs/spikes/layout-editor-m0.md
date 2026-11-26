# M0 Spike 报告：版式编辑器预览与写回

> 日期：2026-11-26
> 分支：`feat/layout-editor`
> 结论：**GO**。预览引擎改用原生 `typst watch`，不采用 `typst.ts`；写回用 `ruamel.yaml`；盒模型用 PyMuPDF 提取。

## 1. 结论摘要

| 问题 | 结果 | 决定 |
| --- | --- | --- |
| 浏览器 `typst.ts` 能否编译现有模板 | 能；Node 端 0.54s，输出与 native 逐像素一致 | **不采用**：原生 watch 更快且无版本差 |
| 原生 Typst 能否做增量预览 | `typst watch` 重编 **108ms**，含 110dpi 栅格化端到端 **259–297ms** | **采用** |
| YAML 写回能否保留注释 | `ruamel.yaml` 改 3 个标量，diff 仅 3 行，注释 51→51 | **采用** |
| PDF 盒模型能否提取 | card/legend/attribution/footer 均可，误差 < 0.1mm | MVP 采用；后续换 Typst metadata |

## 2. Spike A：typst.ts 兼容性

环境：`@myriaddreamin/typst-ts-node-compiler@0.7.0`（内置 Typst **0.14.2**），本机 Typst **0.15.1**。

命令（脚本在 `cache/spikes/typst-ts/compile.js`，未入库）：

```bash
node compile.js
# create_ms 625.9
# pdf_ms 544.3
# pdf_bytes 1131554
```

对比 native 0.15.1 出图（同一 IR、同一模板）：

| 指标 | native 0.15.1 | typst.ts 0.14.2 |
| --- | --- | --- |
| 页面 | 420.0 × 297.0 mm | 420.0 × 297.0 mm |
| card | 40.0, 16.0, 116.3 × 34.19 mm | 完全相同 |
| 黄线 | 43.4, 36.5 | 完全相同 |
| 标题字体 | LXGWWenKai-Regular | 相同 |
| 150dpi 像素差 | — | MAE 0.0，max diff 0 |

结论：

- 模板用到的语法/字体在 0.14.2 下没有问题；当前版本差没有造成可见差异。
- Node 原生编译 0.54s，但浏览器 WASM 还要加 wasm 加载（约 7.6MB）和 CJK 字体（约 4.4MB）成本，复杂度高。
- 原生 watch 已经能做到 0.1s 重编，`typst.ts` 失去必要性；保留为后备方案，不在 M1 接入。

## 3. Spike B：原生 `typst watch` 增量预览

做法：

```text
cache/editor/preview.typ
  #let _rev = read("/cache/editor/rev.txt")
  #include "/typst/poster_a3.typ"

typst watch cache/editor/preview.typ /tmp/watch.pdf \
  --input ir_path=cache/editor/ir_preview.json --root .
```

编辑器只改 IR 的 `meta.config`（layout/card/footer/legend），写 IR 后更新 `rev.txt`，watch 重编。

实测（A3，150dpi 出图，110dpi 栅格）：

| 步骤 | 耗时 |
| --- | --- |
| watch 重编（改 `card.x_mm`） | **108ms** |
| 写 IR + rev + 轮询 | 包含在上项 |
| PyMuPDF 栅格 110dpi（1819×1287） | 约 150ms |
| **端到端（松手到新 PNG）** | **259–297ms** |

关键收益：

- 与最终 PDF 同一 Typst 0.15.1，无版本差、无字体子集差异。
- 不需要浏览器 WASM/字体加载。
- M1 的 `< 1.5s` 预览目标有大量余量。

注意事项：

- `typst watch` 不跟踪 `json()` 读的 IR 文件；必须靠 `read(rev.txt)` 这类被 watch 的文件触发。
- 每个编辑会话一个 watch 进程；要管理生命周期、错误输出、崩溃重启。
- 只改 `meta.config` 可跳过 planner；涉及 POI/路线/网格的改动仍需完整 IR。

## 4. Spike C：ruamel.yaml 注释保留

环境：`ruamel.yaml 0.19.1`。

测试：对 `layout.yaml` 改 3 个标量（`card.x_mm`、`card.width_mm`、`gap.title_rule_pt`）。

结果：

| 指标 | 值 |
| --- | --- |
| 写盘耗时 | 72ms |
| diff | 仅 3 行（目标行） |
| 行数 | 204 → 204 |
| 注释行 | 51 → 51 |
| 空行/缩进 | 保留 |

结论：采用 round-trip 模式即可，不需要自己写行级补丁器；保存前仍展示 diff 并做原子写。

## 5. Spike D：PDF 盒模型提取

用 PyMuPDF 从 A3 PDF 提取（mm）：

| 元素 | x | y | w | h |
| --- | --- | --- | --- | --- |
| card | 40.00 | 16.00 | 116.30 | 34.19 |
| legend | 47.00 | 202.27 | 47.64 | 61.73 |
| attribution | 331.96 | 273.64 | 69.62 | 2.50 |

页脚默认关闭；临时打开后：

| 元素 | x | y | w | h |
| --- | --- | --- | --- | --- |
| footer | 177.27 | 273.50 | 66.98 | 7.16 |

结论：MVP 可用 PyMuPDF 提取；长期建议在 Typst 里给覆盖层打 `metadata`，用 `typst query` 拿精确盒子，避免启发式。

## 6. 对 M1 的影响

1. **预览**：M1 直接用 watch 方案，不做浏览器 typst.ts；M1.5 改为“watch 硬化”（进程管理、错误恢复、防抖、并发 rev）。
2. **IR**：编辑器加载一次基础 IR，layout/card/footer/legend/字体改动直接 patch `meta.config`；几何/POI 改动走完整构建。
3. **写回**：ruamel round-trip + 最小 diff + 原子写；预览用临时副本，保存才落盘。
4. **盒模型**：MVP 用 PyMuPDF；M2 再评估 Typst metadata。
5. **风险**：watch 进程生命周期是新增运维点；崩溃/卡死要自动重启并提示。

## 7. 复现命令

```bash
# typst.ts 兼容性（需先装 node 包）
cd cache/spikes/typst-ts && node compile.js

# ruamel 注释保留
.venv/bin/python cache/spikes/layout_patch/patch_test.py

# 盒模型
.venv/bin/python cache/spikes/boxes/extract.py \
  out/Beijing/Haidian/Zizhuyuan/a3/vector_mediterranean_summer_plus.pdf

# 原生 watch 预览（手动）
echo rev-0 > cache/editor/rev.txt
typst watch cache/editor/preview.typ /tmp/watch.pdf \
  --input ir_path=cache/editor/ir_preview.json --root .
```

> 注：`cache/` 下的 spike 脚本和 node_modules 不入库，仅本机复现用；数据已记录在本报告。
