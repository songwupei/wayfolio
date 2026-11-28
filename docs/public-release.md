# 公开包路线（Phase 1）

## 决策

- `wayfolio` 公开；真实地点数据、SinoGDB GPKG、高德 POI 放独立的 `wayfolio-data`，不随包发布。
- 首版保证 OSM 底图；`stub` 用于离线 demo。
- 编辑器作为 `[editor]` extra 首版一起发；编辑器支持 `--basemap vector|osm|stub`。
- 先 Linux；Windows/macOS 后续。
- Codeberg 主仓，GitHub 镜像负责 CI / PyPI Trusted Publishing。
- 当前 `https://codeberg.org/songwupei/wayfolio` 和 GitHub 镜像地址都返回 404，
  发布前必须先把 Codeberg 仓库设为公开并创建 GitHub 镜像；之后再把 `project.urls` 补回。

## 安装形态

```bash
pip install "wayfolio[editor] @ git+https://codeberg.org/songwupei/wayfolio.git"
wayfolio init my-map
wayfolio --root my-map demo --basemap osm
```

wheel 内包含 `wayfolio/resources/workspace`：默认 Typst 模板、主题、图标、通用 config、合成 demo 数据。

## 代码边界

```text
src/wayfolio/paths.py       ROOT / WAYFOLIO_ROOT / resources / template
src/wayfolio/workspace.py   init_workspace / demo_workspace
src/wayfolio/launcher.py    --root 解析，先设 env 再导入 cli
examples/workspace/         公开模板（demo 数据 + 通用 config）
```

`ROOT` 优先级：`WAYFOLIO_ROOT` → 当前目录含 `data/places.yaml` → 仓库 → 当前目录。

## 已验证

```text
[OK] python -m build --wheel                    550KB，含 resources/workspace
[OK] wheel 安装到干净 target + wayfolio --help
[OK] wheel init + build --basemap stub          verify 通过
[OK] wheel demo --basemap osm                   verify 通过
[OK] wheel editor --basemap stub                API boxes 正常
[OK] 源码 editor --basemap osm                   API boxes 正常
[OK] 直接源码 init + demo OSM                   verify 通过
```

## 发布前剩余

- [ ] 版本 `0.1.0a1` 发 TestPyPI，按反馈修
- [ ] GitHub 镜像 + Trusted Publisher（TestPyPI/PyPI environment）
- [ ] Linux CI 跑 wheel 安装冒烟（workflow 已写）
- [ ] README 安装段补 TestPyPI 真实链接
- [ ] 字体说明：包不打包字体，依赖系统 CJK 字体
- [ ] `wayfolio-data` 独立仓库/工作区约定
- [ ] 真实 OSM 示例位置选一个更像公园的 bbox
