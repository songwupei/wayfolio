# 编辑器 UI 重做（2026-11-27）

参考原则（未安装 skill，只取规则）：

- **UI Design Brain**：侧栏按“会话 → 当前对象 → 图例/配色 → 页脚”分组；表单保持 2 列网格、单位随标签、避免每行一个字段；卡片层级而不是一整片平铺。
- **UI Skills**：可见焦点环、对比度、响应式、`prefers-reduced-motion`、状态区 `aria-live`、抽屉关闭后焦点回到触发按钮。
- **Frontend Design**：拒绝通用紫白/Inter 套路，沿用项目的纸色、墨绿、金色；标题用 LXGW WenKai，正文用 LXGW Neo XiHei；只保留 150–320ms 的进入/抽屉过渡，不做营销页弹簧/滚动动画。

## 改动

- 新 token：纸色背景、raised 面板、ink/muted/line、accent/gold/danger、两级阴影、8/12px 圆角。
- 顶栏 64px：品牌双行、等宽 meta、操作按钮分组；图标按钮补 `aria-label`。
- 画布：点阵底、纸张阴影、进入动画；拖拽/缩放/吸附逻辑未改。
- 侧栏：320px（≤1200px 为 300px），Inspector 标题吸顶，section 变成独立卡片，标题小字距；输入框 34px 高、focus 3px 软环；details 变成浅色折叠卡。
- 图例编辑：分组标题用等宽小字，checkbox 行更紧凑；色板变成两列色卡。
- ≤980px：侧栏变成 320px 右侧抽屉 + 半透明遮罩，`☰` 打开，`Esc`/关闭/点遮罩关闭，`aria-expanded`/`aria-label` 同步；打开时焦点进入抽屉并 Tab 循环，关闭后回到 `☰`。
- ≤820px：顶栏按钮缩成“保存/标签/导出/重载”，隐藏吸附；≤720px 再收紧高度/间距，避免横向溢出。
- 状态栏改为深色等宽条，保留 `role=status`。
- 移除旧 CSS 里的重复 `.legend-editor` 规则和 `.box..legend-editor` 拼写错误。

## 验证

- Playwright：1500×950、900×900、430×860、390×844、720/721/768/820/821 断点无横向溢出；
- 抽屉开/关、Esc、焦点进入/循环/返回正常；遮罩 `aria-hidden`；
- 标签模式仍有 41 个标签、41 个列表项，无 pageerror；
- 91 条单测全绿。
