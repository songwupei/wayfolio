# 主题 profiles（v3）

> A1：数据结构 + 迁移 + 切主题原子写；图层面板与图例掩码在 A2/A3 接入。

## 文件

`data/<place>/theme_override.yaml`：

```yaml
version: 3
active: midnight_blue
profiles:
  mediterranean_summer_plus:
    palette: {}
    display:
      a3: {完整快照}
      a0: {完整快照}
    legend_hidden: []
  midnight_blue:
    palette:
      water: "#2F6F8F"
    display:
      a3: {完整快照}
      a0: {完整快照}
    legend_hidden:
      - category:food
```

- `palette` 只存覆盖色，未改的继承主题 JSON；
- `display` 每个纸型完整快照；
- `legend_hidden` 只存隐藏 key，不复制图例内容；
- `active` 是构建/导出使用的主题。

## 读取

- 旧版 `{version:1, theme, palette}` 自动迁移为内存 v3；
- 缺文件 → active 用 CLI 主题，profiles 为空；
- 编辑器加载时如果 active 缺失，会以当前主题创建 profile，并补齐 a3/a0 的 display 快照（先不写盘，保存/切主题时落盘）。

## 切换主题

```text
1. 从 docs 读 profiles
2. 当前 profile 写入当前生效的 a3/a0 display
3. 目标 profile 不存在 → 创建；palette 用主题基础色；display 复制当前生效
4. 用目标 profile 临时文件构建 IR
5. 构建成功后原子写 theme_override.yaml
6. 更新 active/docs，重建预览
7. 保存状态：theme 部分立即落盘，layout/labels 仍按原 pending
```

A1 目前写盘发生在“构建成功后、session.rebuild 前”；构建失败时的回滚细节留到 A4 加固。

## 构建

`make_ir` 读取 active profile：

- 主题 = active；
- palette = profile.palette；
- display = 基础 display + profile.display[paper]；
- 旧 v1 仍可构建。

## 编辑器 API/UI

- 色板补丁写到 `/theme/profiles/<active>/palette/<key>`；
- `/api/theme` 切换 profile；
- `state.options.theme` 与 `docs.theme.active` 一致；
- `legend_hidden` 字段已保留，A2 接入自动隐藏。

## 测试

- `tests/test_theme_profiles.py`：v1 迁移、v3 读取、写回；
- 隔离端口实测：
  - 无文件启动 → active 默认主题，a3/a0 display 快照生成；
  - 切 Midnight → 写 v3；
  - 改午夜水色 → 切回默认 → 再切午夜，水色恢复 `#2F6F8F`；
  - pending 只剩 layout 等改动，不再包含 theme。
