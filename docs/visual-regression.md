# 视觉回归基线

`tools/visual_check.py` 对比两份 PDF 的栅格差异（默认 100dpi，平均通道差容差 1.5）。

## 基线位置

基线 PDF 放 `out/regression/baseline/`（`out/` 被 gitignore，不入库）：

```text
out/regression/baseline/
  zizhuyuan_a3.pdf
  zizhuyuan_a0.pdf
  lianhuachi_a3.pdf
```

基线是“上一次人工确认过”的正式 PDF，不是每次构建自动更新。

## 对比

```bash
# 当前 A3 vs 基线
python tools/visual_check.py \
  out/regression/baseline/zizhuyuan_a3.pdf \
  out/Beijing/Haidian/Zizhuyuan/a3/vector_mediterranean_summer_plus.pdf \
  --dpi 96 --tol 1.5
```

- 退出码 0：在容差内；1：超差或页数不同。
- 改版式/底图后先看 `mean_diff`，确认是预期变化再更新基线。

## 更新基线

人工确认新 PDF 后：

```bash
cp out/Beijing/Haidian/Zizhuyuan/a3/vector_mediterranean_summer_plus.pdf \
   out/regression/baseline/zizhuyuan_a3.pdf
```

已用 2026-11-27 的紫竹院 A3/A0 和莲花池 A3 建立基线；自比对 `mean_diff=0.000`。
