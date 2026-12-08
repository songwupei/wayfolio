# 公开包与发布（Phase 1）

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
pip install --pre wayfolio
pip install --pre "wayfolio[editor]"
pip install --pre "wayfolio[editor,vector]"
wayfolio init my-map
wayfolio --root my-map demo --basemap osm
```

源码安装：

```bash
git clone https://codeberg.org/songwupei/wayfolio.git
cd wayfolio
bash scripts/bootstrap.sh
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

## 当前发布状态（2026-12-08）

| 项 | 状态 |
| --- | --- |
| PyPI 最新 | `0.1.0a4`（公开 alpha） |
| 本次目标 | `0.2.0a1`（文档与构建准备中，尚未上传） |
| 上一个 tag | `v0.1.0a4` |
| 发布通道 | `.github/workflows/publish.yml`，Trusted Publishing |
| GitHub 镜像 | <https://github.com/songwupei/wayfolio> |
| Codeberg 主仓 | <https://codeberg.org/songwupei/wayfolio> |
| CI | `.github/workflows/ci.yml`：173 条单测 + wheel 安装冒烟 |

> **发布前必须确认**：PyPI 项目 `wayfolio` 的 Trusted Publisher 已配置为
> owner `songwupei`、repo `wayfolio`、workflow `publish.yml`、environment `pypi`。
> 当前 GitHub 仓库还没有 `pypi` environment（`gh api repos/songwupei/wayfolio/environments`
> 返回空），首次走 Trusted Publishing 前需要先在 PyPI 项目设置里添加。
> 如果暂时不配，改用 `PYPI_API_TOKEN` secret + `password:`，或本地 `twine upload`。

## 0.2.0a1 发布清单

### 0. 前置

- [x] 工作区干净；`pyproject.toml` 与 `src/wayfolio/__init__.py` 都是 `0.2.0a1`
- [x] `CHANGELOG.md` 有 `0.2.0a1` 段落，README 安装/状态/产物说明已刷新
- [x] 173 条单测通过
- [ ] PyPI Trusted Publisher 已配置，或准备好 token 兜底

### 1. 构建与检查

```bash
rm -rf dist build
.venv/bin/python -m build
.venv/bin/python -m twine check dist/*
ls -lh dist/
```

预期产物：`wayfolio-0.2.0a1-py3-none-any.whl` 与 `wayfolio-0.2.0a1.tar.gz`。
构建后确认 wheel 里 `wayfolio/resources/workspace` 完整；sdist 不含
`data/Beijing`、真实 `.env` 与探索性大文件（`cache/`、`out/` 只留 `.gitkeep`）。

### 2. 干净环境冒烟

```bash
.venv/bin/python -m venv /tmp/wf-0.2
/tmp/wf-0.2/bin/pip install dist/wayfolio-0.2.0a1-py3-none-any.whl
/tmp/wf-0.2/bin/wayfolio --version        # 0.2.0a1
/tmp/wf-0.2/bin/wayfolio init /tmp/wf-ws
/tmp/wf-0.2/bin/wayfolio --root /tmp/wf-ws build \
  --place demo/park --paper a3 --basemap stub --route straight
# 可选联网
/tmp/wf-0.2/bin/wayfolio --root /tmp/wf-ws build \
  --place demo/park --paper a3 --basemap osm --route straight
```

### 3. TestPyPI 干跑（建议）

GitHub Actions → `testpypi` → Run workflow；或本地：

```bash
.venv/bin/python -m twine upload --repository testpypi dist/*
```

从 TestPyPI 安装验证：

```bash
.venv/bin/python -m venv /tmp/wf-test
/tmp/wf-test/bin/pip install --pre \
  --index-url https://test.pypi.org/simple/ \
  --extra-index-url https://pypi.org/simple \
  wayfolio==0.2.0a1
/tmp/wf-test/bin/wayfolio --version
```

### 4. 正式发布

先推代码，再打 tag，最后由 GitHub Release 触发 `publish.yml`：

```bash
git push github main
git push origin main

git tag -a v0.2.0a1 -m "wayfolio 0.2.0a1 — public alpha"
git push github v0.2.0a1
git push origin v0.2.0a1

gh release create v0.2.0a1 -R songwupei/wayfolio \
  --title "wayfolio 0.2.0a1" \
  --notes-file docs/release-notes/0.2.0a1.md
```

`gh release create` 发布 Release 后，`.github/workflows/publish.yml` 会构建并上传 PyPI。
到 Actions 看 `publish` run 是否成功，再查：

```bash
curl -s https://pypi.org/pypi/wayfolio/json | \
  python3 -c "import sys,json; d=json.load(sys.stdin); print(d['info']['version'])"
```

### 5. 发布后

```bash
.venv/bin/python -m venv /tmp/wf-pypi
/tmp/wf-pypi/bin/pip install --pre wayfolio==0.2.0a1
/tmp/wf-pypi/bin/wayfolio --version
/tmp/wf-pypi/bin/wayfolio init /tmp/wf-pypi-ws
/tmp/wf-pypi/bin/wayfolio --root /tmp/wf-pypi-ws build \
  --place demo/park --paper a3 --basemap stub --route straight
```

回写本文件的“当前发布状态”和“已验证”，并在 `TODO.md` 勾掉发布项。

## 已验证

历史版本（0.1.0a1–0.1.0a4）：

```text
[OK] python -m build --wheel                    约 550KB，含 resources/workspace
[OK] wheel 安装到干净 target + wayfolio --help
[OK] wheel init + build --basemap stub          verify 通过
[OK] wheel demo --basemap osm                   verify 通过
[OK] wheel editor --basemap stub                API boxes 正常
[OK] 源码 editor --basemap osm                   API boxes 正常
[OK] 直接源码 init + demo OSM                   verify 通过
```

0.2.0a1（2026-12-08，本地构建）：

```text
[OK] wheel 570KB / sdist 1.7MB，twine check PASSED
[OK] 干净 venv 安装 wheel + wayfolio --version        0.2.0a1
[OK] wheel init + build --basemap stub                verify 通过
[OK] wheel demo --basemap osm                         verify 通过
[OK] sdist 排除 data/Beijing 与 tools/vector/spike；cache/out 仅剩 .gitkeep
```

## 已知边界

- 包不打包 Typst 二进制与 CJK 字体；需要系统安装 `typst >= 0.13` 和 Noto CJK。
- 公开包只带合成 demo；紫竹院/莲花池等真实数据不发布。
- 先 Linux；Windows/macOS 未验证。
- `amap` 底图和 `vector` 底图需要外部数据/密钥；`stub` 与 OSM 可独立跑。
- 英文作品集保留中文路名作视觉层，不是全英文印刷分发版。
- `wayfolio-data` 私有工作区约定尚未写成独立文档；当前靠 `data/places.private.yaml` 合并。
