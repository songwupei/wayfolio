#!/usr/bin/env bash
# 默认：A3 四件套（vector 150 + osm 150 + amap 150 + vector 300）。
#
# 用法：
#   ./run.sh                 # edition a3
#   ./run.sh a0              # edition a0：vector/osm/amap 三版
#   ./run.sh a4              # edition a4：vector/osm/amap 三版
#   ./run.sh print           # edition print-a3：只出 vector 300dpi
#   ./run.sh portfolio-en-a3 # 英文作品集 A3（paper_ink，完整标题卡）
#   ./run.sh portfolio-en-a4 # 英文作品集 A4 册子
#   ./run.sh single a3 mediterranean_summer_plus 150   # 单版构建（build_one.sh）
#   ./run.sh a3 midnight_blue 150                      # 兼容旧写法：单版 vector
#
# 环境变量：
#   PLACE=beijing/haidian/yuyuantan   换地点
#   ONLY=osm,vector                   只跑指定底图
#   STRICT=1                          任一版本失败即非零
#   REPORT=out/.../report.yaml        自定义报告路径
#   ROUTE=amap|auto|straight          路线来源
#   REFRESH_TRANSIT=0                 跳过地铁数据刷新
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

usage() {
  sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ ! -x .venv/bin/python ]]; then
  echo "找不到 .venv，请先运行：bash scripts/bootstrap.sh" >&2
  exit 1
fi

# 高德路线/瓦片密钥；build-set 的子进程会继承。
if [[ -f "$HOME/.config/bashrc/custom/.secrets.env" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$HOME/.config/bashrc/custom/.secrets.env"
  set +a
fi

# 显式单版入口
if [[ "${1:-}" == "single" ]]; then
  shift
  exec bash scripts/build_one.sh "$@"
fi

# 兼容旧写法：./run.sh a3 <theme> <dpi>
if [[ $# -ge 2 && "${1:-}" =~ ^(a3|a0|a4)$ ]]; then
  echo "提示：检测到单版写法，等价于 ./run.sh single $*" >&2
  exec bash scripts/build_one.sh "$@"
fi

case "${1:-a3}" in
  a3) EDITION="a3" ;;
  a0) EDITION="a0" ;;
  a4) EDITION="a4" ;;
  print) EDITION="print-a3" ;;
  portfolio-en-a3) EDITION="portfolio-en-a3" ;;
  portfolio-en-a4) EDITION="portfolio-en-a4" ;;
  *)
    echo "未知模式：$1（可选 a3 / a0 / a4 / print / portfolio-en-a3 / portfolio-en-a4）" >&2
    usage >&2
    exit 2
    ;;
esac

PLACE="${PLACE:-beijing/haidian/zizhuyuan}"
ROUTE="${ROUTE:-amap}"

# 地铁线随 place.bbox 自动重生成（500m 外扩，保留完整线路）
# 外部 SinoGDB 盘未挂载时跳过，沿用现有 transit.yaml。
TRANSIT_GPKG="${TRANSIT_GPKG:-/mnt/xinjiajuan/Data/SinoGDB/current/SinoGDB-RailwaySeries-latest.gpkg}"
if [[ "${REFRESH_TRANSIT:-1}" == "1" ]]; then
  if [[ -f "$TRANSIT_GPKG" ]]; then
    .venv/bin/python tools/build_transit.py --place "$PLACE" >/dev/null
  else
    echo "跳过地铁数据刷新：$TRANSIT_GPKG 不可用，沿用现有 transit.yaml" >&2
  fi
fi

args=(--edition "$EDITION" --place "$PLACE" --route "$ROUTE")
[[ -n "${ONLY:-}" ]] && args+=(--only "$ONLY")
[[ "${STRICT:-0}" == "1" ]] && args+=(--strict)
[[ -n "${REPORT:-}" ]] && args+=(--report "$REPORT")

.venv/bin/python -m wayfolio build-set "${args[@]}"
