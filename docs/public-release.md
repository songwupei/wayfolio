# 公开包路线（Phase 1）

## 决策

- `wayfolio` 公开；真实地点数据、SinoGDB GPKG、高德 POI 放独立的 `wayfolio-data`，不随包发布。
- 首版保证 OSM 底图；`stub` 用于离线 demo。
- 编辑器作为 `[editor]` extra 首版一起发；编辑器支持 `--basemap vector|osm|stub`。
- 先 Linux；Windows/macOS 后续。
- Codeberg 主仓，GitHub 镜像负责 CI / PyPI Trusted Publishing。
- Codeberg/GitHub 仓库已重新公开；公开历史已移除真实 `data/Beijing`，真实数据在私有 `wayfolio-data`。
- 公开 HEAD 只注册 `demo/park`；本地/私有数据通过 `data/places.private.yaml` 合并。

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

## 已发布

- PyPI：`wayfolio 0.1.0a4`（预发布，`pip install --pre wayfolio`）。
- Git tag：`v0.1.0a2`；`v0.1.0a1` 为首次发布。
- GitHub 镜像：<https://github.com/songwupei/wayfolio>（main + tag 已推）。
- PyPI 安装冒烟：从 PyPI 下载 wheel → `init` → `build --basemap stub`，verify 通过。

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

- [x] `0.1.0a1` / `0.1.0a2` 发布 PyPI（预发布）
- [x] GitHub 镜像 main + tag
- [ ] PyPI Trusted Publisher（GitHub 仓库 + `pypi` environment；本次用 token 发布）
- [x] `wayfolio-data` 私有仓 + 从公开历史移除真实 `data/Beijing`
- [x] Codeberg 重新公开 + 数据历史清理
- [ ] Linux CI 跑 wheel 安装冒烟（workflow 已写）
- [ ] README 安装段补 TestPyPI 真实链接
- [ ] 字体说明：包不打包字体，依赖系统 CJK 字体
- [ ] `wayfolio-data` 独立仓库/工作区约定
- [ ] 真实 OSM 示例位置选一个更像公园的 bbox
- [x] 0.1.0a2：PyPI README 安装段改为 `--pre`
